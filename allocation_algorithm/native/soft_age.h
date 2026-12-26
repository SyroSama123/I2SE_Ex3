#pragma once

#include "hybrid.h"

namespace soft_age {

// A small, bounded reward for serving old waiting requests. Both constants
// are fixed before the experiment and scaled by each elevator's cycle time.
constexpr double max_bonus_cycles = 0.5;
constexpr double direction_change_cost_cycles = 0.1;

struct Candidate {
    Stop stop;
    int direction;
    size_t passengers = 0;
    double oldest_age = 0;
    double service_cost = 0;
    double age_bonus = 0;
};

// Inspect the pickup group that ordinary LOOK would admit at this stop.
// A full queue does not increase the estimated benefit beyond capacity.
inline Candidate evaluate(Elevator& car, int direction, double now,
                          double cycle) {
    car.dir = direction;
    Stop stop = hybrid::look_stop(car);
    Candidate candidate{std::move(stop), car.dir};

    for (const Job& job : car.jobs) {
        if (job.src != candidate.stop.floor ||
            (double(job.dst) - job.src) * candidate.direction <= 0 ||
            job.time > now) {
            continue;
        }
        ++candidate.passengers;
        candidate.oldest_age = std::max(candidate.oldest_age, now - job.time);
        if (candidate.passengers >= size_t(car.cap)) break;
    }

    if (candidate.passengers > 0) {
        // Approximate travel and door overhead per boardable passenger.
        // Handling time is charged per passenger, not per floor.
        const double overhead = hybrid::travel_time(
            car, car.floor, candidate.stop.floor) + car.doors;
        candidate.service_cost = overhead / candidate.passengers + car.handling;

        // Increasing but saturating in age. No request can force a
        // reversal just by crossing a fixed time threshold.
        candidate.age_bonus = max_bonus_cycles * cycle *
            (candidate.oldest_age / (candidate.oldest_age + cycle));
    }

    return candidate;
}

// Preserve ordinary LOOK while carrying passengers. An empty elevator
// may choose the other direction, but only if its older pickup group
// justifies the additional service cost and direction-change penalty.
inline Stop look_stop(Elevator& car, double now) {
    if (!car.on.empty()) return hybrid::look_stop(car);

    const int original_direction = car.dir;
    const double cycle = hybrid::cycle_time(car);
    const Candidate baseline = evaluate(car, original_direction, now, cycle);
    const Candidate alternative = evaluate(car, -original_direction, now, cycle);

    car.dir = baseline.direction;
    const bool distinct = baseline.stop.floor != alternative.stop.floor ||
                          baseline.direction != alternative.direction;
    if (!distinct || baseline.passengers == 0 || alternative.passengers == 0)
        return baseline.stop;

    ++car.soft_age_comparisons;

    const double extra_cost = std::max(
        0.0, alternative.service_cost - baseline.service_cost);
    const double penalty = direction_change_cost_cycles * cycle;
    const double bonus_gain = alternative.age_bonus - baseline.age_bonus;

    // An alternative with no age advantage must not change the original
    // policy, even if its immediate pickup happens to be cheaper.
    if (bonus_gain > extra_cost + penalty) {
        ++car.soft_age_switches;
        car.dir = alternative.direction;
        return alternative.stop;
    }

    return baseline.stop;
}

} // namespace soft_age
