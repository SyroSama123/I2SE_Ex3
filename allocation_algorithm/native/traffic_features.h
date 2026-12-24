#pragma once

#include "hybrid.h"

namespace traffic {

// Exponential decay keeps memory usage constant regardless of request volume.
constexpr double arrival_window_s = 120.0;
constexpr size_t feature_count = hybrid::feature_count + 5;
using Features = std::array<float, feature_count>;

inline double arrival_mass(const Elevator& car, double now) {
    double age = std::max(0.0, now - car.last_assignment);
    return car.recent_assignments * std::exp(-age / arrival_window_s);
}

inline void observe_assignment(Elevator& car, double time) {
    car.recent_assignments = arrival_mass(car, time) + 1;
    car.last_assignment = time;
}

inline double wait_limit(const Elevator& car) {
    return std::max(60.0, 2 * hybrid::cycle_time(car));
}

inline Features features(const Elevator& car, double now) {
    Features result{};
    auto original = hybrid::features(car, now);
    std::copy(original.begin(), original.end(), result.begin());

    double lambda = arrival_mass(car, now) / arrival_window_s;
    double mean_age = 0, overdue = 0;
    for (const auto& job : car.jobs) {
        double age = std::max(0.0, now - job.time);
        mean_age += age;
        overdue += age >= wait_limit(car);
    }
    double n = std::max(1.0, double(car.jobs.size()));
    result[12] = hybrid::saturate(lambda * hybrid::cycle_time(car));
    result[13] = hybrid::saturate(lambda * hybrid::cycle_time(car) / car.cap);
    result[14] = hybrid::saturate(mean_age / (n * wait_limit(car)));
    result[15] = float(overdue / n);
    result[16] = hybrid::heuristic_insertion(car) ? 1.0f : 0.0f;
    return result;
}

} // namespace traffic
