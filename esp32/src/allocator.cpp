#include "allocator.h"
#include <WiFi.h>

static void writeJobs(JsonArray array, const std::vector<Job>& jobs) {
    for (const auto& job : jobs) {
        auto object = array.add<JsonObject>();
        object["request_id"] = job.id;
        object["time_s"] = job.time;
        object["src"] = job.src;
        object["dst"] = job.dst;
    }
}

bool ElevatorAllocator::handle(const char* op, JsonVariantConst data, JsonDocument& reply) {
    auto fail = [&](const char* message) {
        reply.clear();
        reply["error"] = message;
        return false;
    };
    if (!op) return fail("Missing operation");

    const std::string operation = op;
    reply["result"] = nullptr;
    if (operation == "ping") {
        reply["result"] = "pong";
        return true;
    }
    if (operation == "profile_start") {
        if (profile.is_active()) return fail("Profile already active");
        profile.start();
        reply["result"] = true;
        return true;
    }
    if (operation == "profile_finish") {
        if (!profile.is_active()) return fail("No active profile");
        auto result = reply["result"].to<JsonObject>();
        profile.finish(result);
        result["algorithm"] = core.name();
        result["firmware_build"] = __DATE__ " " __TIME__;
        result["wifi_rssi_dbm"] = WiFi.RSSI();
        return true;
    }
    if (operation == "select") {
        if (profile.is_active()) return fail("Finish profile before changing algorithms");
        const char* name = data.as<const char*>();
        if (!name || !core.select(name)) return fail("Unknown algorithm");
        return true;
    }
    if (operation == "algorithm") {
        reply["result"] = core.name();
        return true;
    }
    if (operation == "config") {
        if (profile.is_active()) return fail("Finish profile before reconfiguring");
        core.reset();
        for (auto value : data["building"]["elevators"].as<JsonArrayConst>()) {
            Elevator car;
            const char* id = value["id"];
            if (!id) return fail("Missing ID");
            car.id = id;
            car.floor = value["initial_floor"].as<int>();
            car.speed = value["max_speed_floors_per_s"].as<double>();
            car.accel = value["acceleration_floors_per_s2"].as<double>();
            car.door_open = value["door_open_s"].as<double>();
            car.doors = car.door_open + value["door_close_s"].as<double>();
            car.handling = value["boarding_time_s"]["mean"].as<double>();
            car.cap = std::min(value["max_persons"].as<int>(),
                               std::max(1, int(value["max_weight_kg"].as<double>() / 75)));

            auto floors = value["floors"];
            if (floors.is<JsonObjectConst>()) {
                int lo = floors["min"], hi = floors["max"];
                for (int floor = lo; floor <= hi; ++floor) car.served.push_back(floor);
            } else {
                for (auto floor : floors.as<JsonArrayConst>())
                    car.served.push_back(floor.as<int>());
            }
            if (!core.add(car)) return fail("Invalid elevator");
        }
        return true;
    }
    if (operation == "dynamic_boarding") {
        reply["result"] = core.dynamic();
        return true;
    }
    if (operation == "policy_stats") {
        auto result = reply["result"].to<JsonObject>();
        for (const auto& car : core.elevators()) {
            auto counts = result[car.id.c_str()].to<JsonObject>();
            counts["insertion"] = car.insertion_decisions;
            counts["look"] = car.look_decisions;
            if (core.name() == "alg_nn_traffic")
                counts["overrides"] = car.override_decisions;
            if (core.name() == "alg_age_adaptive" || core.name() == "alg_age_look")
                counts["priority"] = car.priority_decisions;
            if (core.name() == "alg_soft_age_adaptive" || core.name() == "alg_soft_age_look") {
                counts["soft_age_comparisons"] = car.soft_age_comparisons;
                counts["soft_age_switches"] = car.soft_age_switches;
            }
        }
        return true;
    }
    if (operation == "request") {
        const char* id = data["request_id"];
        if (!id) return fail("Missing request ID");
        Job job{id, data["time_s"].as<double>(), data["src"].as<int>(), data["dst"].as<int>()};
        const auto car = profile.measure(CoreOperation::Assign, [&] {
            return core.assign(job);
        });
        profile.assigned(car != nullptr);
        if (!car) return fail("No compatible elevator");
        reply["result"]["request_id"] = job.id;
        reply["result"]["elevator_id"] = car->id;
        return true;
    }

    const char* id = operation == "plan" ? data.as<const char*>() :
                                           data["elevator_id"].as<const char*>();
    auto car = id ? core.find(id) : nullptr;
    if (!car) return fail("Unknown elevator");

    if (operation == "state") {
        const int floor = data["floor"].as<int>();
        const size_t remaining = data["queue"].as<JsonArrayConst>().size();
        profile.measure(CoreOperation::State, [&] {
            core.state(*car, floor, remaining);
        });
    } else if (operation == "complete") {
        for (const auto& job : data["requests"].as<JsonArrayConst>()) {
            const char* requestId = job["request_id"];
            if (requestId) {
                // Construct the ID before timing the core operation.
                const std::string id = requestId;
                profile.measure(CoreOperation::Complete, [&] {
                    core.complete(*car, id);
                });
            }
        }
    } else if (operation == "plan") {
        const auto stops = profile.measure_plan([&] {
            return core.plan(*car);
        });
        auto result = reply["result"].to<JsonArray>();
        for (const auto& stop : stops) {
            auto entry = result.add<JsonArray>();
            entry.add(stop.floor);
            writeJobs(entry.add<JsonArray>(), stop.drop);
            writeJobs(entry.add<JsonArray>(), stop.pick);
        }
    } else if (operation == "boarding") {
        const int floor = data["floor"].as<int>();
        const double time = data["time_s"].as<double>();
        auto stop = profile.measure(CoreOperation::Boarding, [&] {
            return core.boarding(*car, floor, time);
        });
        auto result = reply["result"].to<JsonArray>();
        writeJobs(result.add<JsonArray>(), stop.drop);
        writeJobs(result.add<JsonArray>(), stop.pick);
    } else {
        return fail("Unknown operation");
    }
    return true;
}
