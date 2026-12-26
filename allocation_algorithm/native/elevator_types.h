#pragma once

#include <algorithm>
#include <string>
#include <vector>

struct Job {
    std::string id;
    double time;
    int src, dst;
};

struct Stop {
    int floor;
    std::vector<Job> drop, pick;
};

// Both the old and new algorithms share this state.
struct Elevator {
    std::string id;
    int floor = 0, cap = 0;
    double speed = 0, accel = 1, doors = 0, handling = 0;
    double door_open = 0;
    std::vector<Stop> committed, pending;
    std::vector<int> served;
    std::vector<Job> jobs, on;
    int index = 0, dir = 1;
    bool first = true;

    // Hybrid policies commit just one stop, until its doors open.
    Stop active_stop{0, {}, {}};
    bool has_active_stop = false;
    bool active_insertion = false;
    size_t insertion_decisions = 0, look_decisions = 0;
    size_t override_decisions = 0;
    size_t priority_decisions = 0; // hard age-sensitive interventions
    size_t soft_age_comparisons = 0; // empty-car decisions with two viable choices
    size_t soft_age_switches = 0;    // alternatives selected by the age bonus

    // Traffic model: exponentially decayed arrivals assigned to this car.
    double recent_assignments = 0, last_assignment = 0;

    bool serves(int f) const {
        return std::binary_search(served.begin(), served.end(), f);
    }
};
