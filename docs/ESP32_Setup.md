# ESP32 setup and operation

This project supports the **ESP32-S3-Zero** (4 MB flash) as an alternative
to the PC allocation process. The ESP32 runs the same C++ allocation core
as the native executable, while the computer hosts the request generator,
building simulator, display and session files. The two communicate using
the project's TCP/JSON protocol over Wi-Fi.

The firmware includes all supported allocation algorithms. In normal
operation the simulator selects the requested algorithm before sending the
building configuration. The final selected controller is
[Soft Age Adaptive](algorithms/soft_age.md).

## Contents

- [Prerequisites](#prerequisites)
- [Install PlatformIO Core](#install-platformio-core)
- [Configure Wi-Fi](#configure-wi-fi)
- [Identify the USB serial port](#identify-the-usb-serial-port)
- [Build and upload](#build-and-upload)
- [Find the ESP32 IP address](#find-the-esp32-ip-address)
- [Verify network connectivity](#verify-network-connectivity)
- [Run a simulation](#run-a-simulation)
- [Profiling and PC comparison](#profiling-and-pc-comparison)
- [Troubleshooting](#troubleshooting)

## Prerequisites

- ESP32-S3-Zero and a USB-C data cable (not a charging-only cable).
- Python 3.10+ and virtual-environment support, as described in the
  [PC installation instructions](../README.md#installation).
- Internet access for downloading PlatformIO and firmware build dependencies.
- A trusted local Wi-Fi network with 2.4 GHz service. The ESP32-S3 uses
  2.4 GHz Wi-Fi; the computer may use Ethernet or 5 GHz Wi-Fi to the same
  reachable local network.

No Arduino IDE or VS Code installation is needed for the terminal-based
process below. Keep the `esp32/` and `allocation_algorithm/` directories
together in the repository: the firmware imports the shared native C++ headers.

All commands below are executed from the **repository root**, the directory
that contains `main.py`. Windows commands use CMD. On Linux, activate the
project's main Python environment before running the simulator.

## Install PlatformIO Core

You can use an existing PlatformIO installation (for example, the PlatformIO
terminal in VS Code). If `pio --version` already runs successfully, you may
use `pio` in place of the full executable paths shown below.

Otherwise install PlatformIO into a dedicated virtual environment under
`esp32/.venv/`, separate from the simulator environment.

**Windows (CMD):**

```cmd
py -3 -m venv esp32\.venv
esp32\.venv\Scripts\python.exe -m pip install platformio
esp32\.venv\Scripts\pio.exe --version
```

**Linux:**

```bash
python3 -m venv esp32/.venv
esp32/.venv/bin/python -m pip install platformio
esp32/.venv/bin/pio --version
```

Using the full executable path avoids the need to add PlatformIO to the
system PATH. The first firmware build downloads the Espressif toolchain,
Arduino framework and ArduinoJson specified in
[`platformio.ini`](../esp32/platformio.ini). It can take a few minutes.

## Configure Wi-Fi

Copy the example header into the local credentials header (the commands
below preserve an existing file).

**Windows (CMD):**

```cmd
if not exist esp32\include\wifi_credentials.h copy esp32\include\wifi_credentials.example.h esp32\include\wifi_credentials.h
notepad esp32\include\wifi_credentials.h
```

**Linux:**

```bash
[ -f esp32/include/wifi_credentials.h ] || cp esp32/include/wifi_credentials.example.h esp32/include/wifi_credentials.h
nano esp32/include/wifi_credentials.h
```

Use any text editor if Nano is unavailable. Set your own network name
and password:

```cpp
#pragma once
#define WIFI_SSID "YourNetworkName"
#define WIFI_PASSWORD "YourNetworkPassword"
```

The names are case-sensitive. Escape any double quote or backslash inside
the value as required by a C++ string literal. Save the file using the exact
name `wifi_credentials.h`, not `wifi_credentials.h.txt`.

Credentials are compiled into the firmware. Do not commit the credentials
file or distribute a binary containing your private Wi-Fi credentials.
The file is ignored by Git. Changing the Wi-Fi settings requires building
and uploading the firmware again.

## Identify the USB serial port

Connect the ESP32 to the computer using the USB data cable.

**Windows (CMD):**

```cmd
esp32\.venv\Scripts\pio.exe device list
```

**Linux:**

```bash
esp32/.venv/bin/pio device list
```

The board normally appears as a COM port (e.g. `COM3`) on Windows or
`/dev/ttyACM0` / `/dev/ttyUSB0` on Linux. Compare the port list before and
after connecting the board if you are unsure which device it is.

If the board is not detected or the uploader cannot enter download mode:

- Hold the board's **BOOT** button and briefly press **RESET** while
  BOOT is held, then release BOOT.
- Alternatively, hold BOOT while connecting the USB-C cable, releasing
  BOOT once the cable is connected.
- List the ports again and note the board's current port.

On Linux, make sure the user has permission to access USB serial devices.
Follow the [official PlatformIO Linux udev rules instructions](https://docs.platformio.org/en/latest/core/installation/udev-rules.html)
and reconnect the board. If the serial device belongs to the `dialout`
group (use `ls -l /dev/ttyACM0` with its actual path to check), you may also
need to add your user to that group:

```bash
sudo usermod -aG dialout "$USER"
```

Log out and back in after changing group membership. Do not run PlatformIO
as root or make all serial devices globally writable.

## Build and upload

The `esp32-s3-zero` environment in [`platformio.ini`](../esp32/platformio.ini)
specifies the ESP32-S3 dev-board definition, Arduino framework, 4 MB
flash setting, native USB CDC flags, 115200-baud monitor and ArduinoJson
dependency. Leave these settings unchanged for the tested board.

Compile the firmware and upload it using the identified port.

**Windows (CMD):**

```cmd
esp32\.venv\Scripts\pio.exe run -d esp32 -e esp32-s3-zero
esp32\.venv\Scripts\pio.exe run -d esp32 -e esp32-s3-zero -t upload --upload-port COM3
```

**Linux:**

```bash
esp32/.venv/bin/pio run -d esp32 -e esp32-s3-zero
esp32/.venv/bin/pio run -d esp32 -e esp32-s3-zero -t upload --upload-port /dev/ttyACM0
```

Replace `COM3` or `/dev/ttyACM0` with the port you found. You can omit
`--upload-port` to use PlatformIO's automatic detection if only the intended
board is connected.

The first command compiles the firmware. The second uploads it (building
again only if required). Close any open serial monitor or IDE holding the
port before uploading. Wait for the success message. If needed, briefly
press RESET after uploading to boot the application.

## Find the ESP32 IP address

The serial port can change after flashing. Run `device list` again if
needed, then open the monitor at 115200 baud using the current port.

**Windows (CMD):**

```cmd
esp32\.venv\Scripts\pio.exe device monitor --port COM3 --baud 115200
```

**Linux:**

```bash
esp32/.venv/bin/pio device monitor --port /dev/ttyACM0 --baud 115200
```

If you see nothing, reset the board and wait a few seconds. The firmware
reports the Wi-Fi connection status, IP address, heap status and TCP server
readiness. A successful startup looks similar to this:

```text
[WiFi] Connected successfully!
[WiFi] IP address: 192.168.1.100
[WiFi] Signal strength: -55 dBm
[TCP] Server started successfully.
[TCP] Listening on port 8765
[Allocator] Runtime algorithm selection enabled
[System] Ready for simulator connection.
```

Here `192.168.1.100` is just an example; use the actual IP printed by
your ESP32. The IP may change on a later Wi-Fi connection.

You can close the monitor with Ctrl+C; keep the ESP32 powered and connected
to Wi-Fi. The monitor is not required during a simulation.

## Verify network connectivity

Before starting a simulation, verify reachability from the computer if
needed. The firmware listens on TCP port **8765**. There is no need to
configure router port forwarding. Use a local network where the computer
and the board are permitted to communicate; guest-network isolation can
prevent connections. The prototype uses plain TCP/JSON without authentication
or encryption at the application layer; keep port 8765 off public networks.

**Windows (CMD):**

```cmd
powershell -Command "Test-NetConnection 192.168.1.100 -Port 8765"
```

Expect `TcpTestSucceeded : True`.

**Linux:**

```bash
python3 -c "import socket; s=socket.create_connection(('192.168.1.100',8765),timeout=5); s.close(); print('TCP connection successful')"
```

Replace the example address with the board's current IP. Perform this
check before starting the simulator, because the board handles one active
client connection at a time.

## Run a simulation

After completing the normal [PC setup](../README.md#installation), start
the simulator from the repository root. The native PC executable is needed
for local allocation and PC comparisons, but is not executed in an ESP32-only
session. The simulator still needs its Python dependencies.

**Windows:**

```cmd
py main.py alg_soft_age_adaptive --esp32 192.168.1.100
```

**Linux:**

```bash
python main.py alg_soft_age_adaptive --esp32 192.168.1.100
```

You may instead start `main.py` without arguments, select ESP32 from the
algorithm selector, choose an algorithm and enter the board's IP address
(without a port number).

The computer sends the selected algorithm name and building configuration,
then sends online source/destination requests and elevator state. The
ESP32 returns assignments, stop decisions and boarding results. The
simulator opens a TCP connection to the board and continues visualization
and logging on the PC. The physical board does not control real elevator
hardware.

For a headless run:

```cmd
py main.py alg_soft_age_adaptive --esp32 192.168.1.100 --headless 300 --rate 0.08 --seed 67
```

Replace `py` with the activated Linux Python interpreter if necessary.
The run generates for 300 simulated seconds and then drains all passengers.
Keep the board powered until the simulation completes.

The board does not need to be reflashed between sessions or when selecting
another algorithm already included in its firmware. Rebuild and reflash if the shared C++
source, firmware source or Wi-Fi credentials change.

## Profiling and PC comparison

Add `--profile-esp32` to a headless ESP32 run to capture firmware
operation timings, sampled heap statistics and application-level
round-trip measurements:

```cmd
py main.py alg_soft_age_adaptive --esp32 192.168.1.100 --headless 300 --rate 0.08 --seed 67 --profile-esp32
```

The completed session includes `esp32_profile.json` with the ordinary
CSV and benchmark outputs.

To reproduce a paired PC/ESP32 benchmark using the same generated requests,
first build the local native allocator and upload matching firmware. Then:

```cmd
research\run_esp32_benchmark.bat 192.168.1.100 --algorithms alg_soft_age_adaptive
```

On Linux:

```bash
python -m research.esp32_benchmark 192.168.1.100 --algorithms alg_soft_age_adaptive
```

Use the actual board IP in all commands. The benchmark runner supports
configuration, duration, request rate, seed, traffic pattern and output
directory flags. See [research instructions](../research/README.md#esp32-performance-profiling)
and [final hardware validation](research/Soft_Age_ESP32_Validation.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `pio` is not recognized | Install PlatformIO or use its full executable path under `esp32/.venv/`. |
| Missing `wifi_credentials.h` | Create the local header from the example and verify its extension. |
| Board not detected | Use a USB data cable, reconnect, enter download mode if necessary and check serial permissions on Linux. |
| Access denied or upload connection timeout | Close any serial monitor, choose the actual port, and enter BOOT/download mode if needed. |
| Blank device monitor | Check the current COM/device path and 115200 baud, then reset the board. |
| Wi-Fi connection timeout | Confirm SSID, password, 2.4 GHz availability and signal strength; rebuild after changing credentials. |
| TCP connection fails | Check the current IP, port 8765 and local-network reachability. Avoid guest isolation and ensure another client is not connected. |
| Unknown allocation algorithm | Build/upload the firmware from the same source as the simulator before selecting the new algorithm. |
| ESP32 runs slowly at accelerated simulation speed | Compare the actual speed indicator with target speed, and use the headless profiling mode to distinguish network/RPC overhead from allocation computation. |

## References

- [ESP32-S3-Zero board documentation](https://www.waveshare.com/wiki/ESP32-S3-Zero)
- [PlatformIO Core installation](https://docs.platformio.org/en/latest/core/installation/index.html)
- [PlatformIO build and upload reference](https://docs.platformio.org/en/latest/core/userguide/cmd_run.html)
- [PlatformIO serial monitor reference](https://docs.platformio.org/en/latest/core/userguide/device/cmd_monitor.html)
