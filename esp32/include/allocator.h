#pragma once
#include <ArduinoJson.h>
#include "../../allocation_algorithm/native/core.h"

class ElevatorAllocator {
    Core core;

public:
    bool handle(const char* op, JsonVariantConst data, JsonDocument& reply);
};
