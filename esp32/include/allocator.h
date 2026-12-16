#pragma once
#include <ArduinoJson.h>
#include <vector>
#include <string>
#include <algorithm>
#include <cmath>
struct Job {
    std::string id;
    double time;
    int src, dst;
};
struct Elevator {
    std::string id;
    int floor, cap;
    double speed;
    std::vector<int> served;
    int low, high;
    bool range;
    std::vector<Job> jobs;
    bool serves(int f) const {
        return range ? f>=low && f<=high : std::find(served.begin(),served.end(),f)!=served.end();
    }
};
class ElevatorAllocator {
    std::vector<Elevator> cars;
    Elevator* find(const char* id);
    public:
    bool handle(const char* op, JsonVariantConst data, JsonDocument& reply);
};
