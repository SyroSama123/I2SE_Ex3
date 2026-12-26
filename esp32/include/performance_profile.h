#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include <esp_timer.h>
#include <array>
#include <cstdint>

enum class CoreOperation : size_t {
    Assign,
    Plan,
    NonemptyPlan,
    Boarding,
    State,
    Complete,
    Count
};

// Fixed-size counters: no growing collection of individual timings on the ESP.
struct OperationTiming {
    uint32_t calls = 0;
    uint64_t total_us = 0;
    uint64_t min_us = 0;
    uint64_t max_us = 0;

    void record(uint64_t elapsed_us) {
        if (calls == 0 || elapsed_us < min_us) min_us = elapsed_us;
        if (elapsed_us > max_us) max_us = elapsed_us;
        total_us += elapsed_us;
        ++calls;
    }

    void write(JsonObject result) const {
        result["calls"] = calls;
        result["total_us"] = static_cast<double>(total_us);
        if (calls) {
            result["mean_us"] = static_cast<double>(total_us) / calls;
            result["min_us"] = static_cast<double>(min_us);
            result["max_us"] = static_cast<double>(max_us);
        } else {
            result["mean_us"] = nullptr;
            result["min_us"] = nullptr;
            result["max_us"] = nullptr;
        }
    }
};

class PerformanceProfile {
    static constexpr size_t operation_count = static_cast<size_t>(CoreOperation::Count);
    std::array<OperationTiming, operation_count> timings{};
    bool active = false;
    uint32_t free_at_start = 0;
    uint32_t min_sampled_free = 0;
    uint32_t boot_min_at_start = 0;
    uint32_t heap_samples = 0;
    uint32_t successful_assignments = 0;

    // The scope around a Core method excludes JSON conversion and transport.
    class Timer {
        PerformanceProfile& profile;
        CoreOperation operation;
        bool enabled;
        bool nonempty = false;
        int64_t start_us;

    public:
        Timer(PerformanceProfile& owner, CoreOperation op)
            : profile(owner), operation(op), enabled(owner.active),
              start_us(enabled ? esp_timer_get_time() : 0) {}

        void mark_nonempty() { nonempty = true; }

        ~Timer() {
            if (enabled) {
                const auto elapsed = static_cast<uint64_t>(
                    esp_timer_get_time() - start_us
                );
                profile.timings[static_cast<size_t>(operation)].record(elapsed);
                if (nonempty) {
                    profile.timings[static_cast<size_t>(
                        CoreOperation::NonemptyPlan)].record(elapsed);
                }
            }
        }
    };

public:
    bool is_active() const { return active; }

    void start() {
        timings = {};
        successful_assignments = 0;
        heap_samples = 0;
        free_at_start = ESP.getFreeHeap();
        min_sampled_free = free_at_start;
        boot_min_at_start = ESP.getMinFreeHeap();
        active = true;
        observe_heap();
    }

    template<typename Callable>
    auto measure(CoreOperation operation, Callable&& callable) {
        Timer timer(*this, operation);
        return callable();
    }

    void assigned(bool success) {
        if (active && success) ++successful_assignments;
    }

    template<typename Callable>
    auto measure_plan(Callable&& callable) {
        Timer timer(*this, CoreOperation::Plan);
        auto result = callable();
        if (!result.empty()) timer.mark_nonempty();
        return result;
    }

    void observe_heap() {
        if (!active) return;
        const uint32_t free_bytes = ESP.getFreeHeap();
        if (free_bytes < min_sampled_free) min_sampled_free = free_bytes;
        ++heap_samples;
    }

    void finish(JsonObject result) {
        observe_heap();
        const uint32_t free_at_end = ESP.getFreeHeap();
        const uint32_t boot_min_at_end = ESP.getMinFreeHeap();
        active = false;

        result["cpu_mhz"] = ESP.getCpuFreqMHz();
        result["heap_capacity_bytes"] = ESP.getHeapSize();
        result["successful_assignments"] = successful_assignments;
        result["nonempty_plans"] = timings[
            static_cast<size_t>(CoreOperation::NonemptyPlan)].calls;

        const char* names[] = {
            "assign", "plan", "nonempty_plan", "boarding", "state", "complete"
        };
        auto timing = result["core_timing"].to<JsonObject>();
        for (size_t i = 0; i < operation_count; ++i) {
            timings[i].write(timing[names[i]].to<JsonObject>());
        }

        auto heap = result["heap"].to<JsonObject>();
        heap["samples"] = heap_samples;
        heap["free_start_bytes"] = free_at_start;
        heap["free_end_bytes"] = free_at_end;
        heap["min_sampled_free_bytes"] = min_sampled_free;
        heap["max_sampled_drop_from_start_bytes"] = free_at_start - min_sampled_free;
        // These are lifetime watermarks, not isolated per-session minima.
        heap["boot_min_free_at_start_bytes"] = boot_min_at_start;
        heap["boot_min_free_at_end_bytes"] = boot_min_at_end;
    }
};
