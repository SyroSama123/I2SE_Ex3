#include <Arduino.h>
#include <WiFi.h>

#include "allocator.h"
#include "wifi_credentials.h"

constexpr uint16_t SERVER_PORT = 8765;
constexpr size_t MAX_LINE = 65536;

constexpr unsigned long WIFI_TIMEOUT_MS = 30000;
constexpr unsigned long STATUS_INTERVAL_MS = 5000;

WiFiServer server(SERVER_PORT);

unsigned long lastStatusTime = 0;
bool serverStarted = false;

bool connectWiFi() {
    Serial.println("[WiFi] Connecting to network...");
    Serial.print("[WiFi] SSID: ");
    Serial.println(WIFI_SSID);

    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    unsigned long startTime = millis();

    while (WiFi.status() != WL_CONNECTED) {
        if (millis() - startTime >= WIFI_TIMEOUT_MS) {
            Serial.println();
            Serial.println("[ERROR] WiFi connection timed out.");
            Serial.print("[WiFi] Status code: ");
            Serial.println(static_cast<int>(WiFi.status()));
            return false;
        }

        delay(500);
        Serial.print(".");
    }

    Serial.println();
    Serial.println("[WiFi] Connected successfully!");

    Serial.print("[WiFi] IP address: ");
    Serial.println(WiFi.localIP());

    Serial.print("[WiFi] Signal strength: ");
    Serial.print(WiFi.RSSI());
    Serial.println(" dBm");

    return true;
}

void startServer() {
    server.begin();
    serverStarted = true;

    Serial.println("[TCP] Server started successfully.");

    Serial.print("[TCP] Listening on port ");
    Serial.println(SERVER_PORT);

    Serial.println("[Allocator] Runtime algorithm selection enabled");
    Serial.println("[System] Ready for simulator connection.");
}

void printStatus() {
    if (millis() - lastStatusTime < STATUS_INTERVAL_MS) {
        return;
    }

    lastStatusTime = millis();

    Serial.print("[Status] WiFi: ");

    if (WiFi.status() == WL_CONNECTED) {
        Serial.print("Connected | IP: ");
        Serial.print(WiFi.localIP());
    } else {
        Serial.print("Disconnected");
    }

    Serial.print(" | Free heap: ");
    Serial.print(ESP.getFreeHeap());
    Serial.println(" bytes");
}

void handleClient(WiFiClient& client) {
    Serial.print("[TCP] Client connected: ");
    Serial.println(client.remoteIP());

    client.setNoDelay(true);

    ElevatorAllocator allocator;

    String line;
    bool overflow = false;

    while (client.connected() || client.available()) {
        while (client.available()) {
            char c = client.read();

            if (c == '\n') {
                JsonDocument input;
                JsonDocument reply;

                if (overflow) {
                    reply["error"] = "Message too large";
                } else if (deserializeJson(input, line)) {
                    reply["error"] = "Invalid JSON";
                
                } else {
                    allocator.handle(
                        input["op"].as<const char*>(),
                        input["payload"].as<JsonVariantConst>(),
                        reply
                    );
                }

                if (reply.overflowed()) {
                    reply.clear();
                    reply["error"] = "Out of memory";
                }

                // Serialize into memory first to avoid byte-sized TCP writes.
                String response;
                const size_t length = measureJson(reply);
                if (!response.reserve(length + 1) ||
                    serializeJson(reply, response) != length ||
                    !response.concat('\n')) {
                    client.println("{\"error\":\"Out of memory\"}");
                } else {
                    // Sample with JSON input, reply and response buffer live.
                    allocator.observeHeap();
                    size_t sent = 0;
                    while (sent < response.length()) {
                        size_t n = client.write(
                            reinterpret_cast<const uint8_t*>(response.c_str()) + sent,
                            response.length() - sent);
                        if (n == 0) {
                            client.stop();
                            return;
                        }
                        sent += n;
                    }
                }

                line = "";
                overflow = false;

            } else if (!overflow) {
                if (line.length() >= MAX_LINE ||
                    !line.concat(c)) {
                    overflow = true;
                }
            }
        }

        printStatus();
        delay(1);
    }

    client.stop();

    Serial.println("[TCP] Client disconnected.");
}

void setup() {
    Serial.begin(115200);

    // Allow native USB serial to initialize.
    delay(3000);

    Serial.println();
    Serial.println("================================");
    Serial.println("ESP32 Elevator Allocation Server");
    Serial.println("================================");

    Serial.println("[System] Firmware initialized.");

    Serial.print("[System] CPU frequency: ");
    Serial.print(ESP.getCpuFreqMHz());
    Serial.println(" MHz");

    Serial.print("[System] Free heap: ");
    Serial.print(ESP.getFreeHeap());
    Serial.println(" bytes");

    if (connectWiFi()) {
        startServer();
    }
}

void loop() {
    printStatus();

    if (WiFi.status() != WL_CONNECTED) {
        if (serverStarted) {
            server.end();
            serverStarted = false;
        }

        Serial.println("[WiFi] Reconnecting...");

        if (!connectWiFi()) {
            delay(5000);
            return;
        }
    }

    if (!serverStarted) {
        startServer();
    }

    WiFiClient client = server.accept();

    if (client) {
        handleClient(client);
    }

    delay(2);
}