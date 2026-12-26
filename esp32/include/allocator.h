#pragma once
#include <ArduinoJson.h>
#include "performance_profile.h"
#include "../../allocation_algorithm/native/core.h"

class ElevatorAllocator {
    Core core;
    PerformanceProfile profile;

public:
    bool handle(const char* op, JsonVariantConst data, JsonDocument& reply);
    void observeHeap() { profile.observe_heap(); }
};
