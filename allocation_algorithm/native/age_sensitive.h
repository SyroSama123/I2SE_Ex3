#pragma once

#include "hybrid.h"

namespace age_sensitive {

// A service cycle is estimated from each car's own motion and door times.
// These policy constants are fixed before benchmarking, not fitted to data.
constexpr double minimum_priority_age_s = 120.0;
constexpr double priority_cycles = 3.0;

inline double priority_age(const Elevator& car) {
    return std::max(minimum_priority_age_s,
                    priority_cycles * hybrid::cycle_time(car));
}

inline bool older(const Job& a, const Job& b) {
    if (a.time != b.time) return a.time < b.time;
    return a.id < b.id;
}

// Inclusive segment: a dropoff at the current floor or at the target is
// also useful. Compare in double to avoid integer subtraction overflow.
inline bool on_path(int from, int to, int floor) {
    return floor >= std::min(from, to) && floor <= std::max(from, to);
}

inline double distance(int a, int b) {
    return std::abs(double(a) - b);
}

// Nearest onboard destination, optionally restricted to a direct path.
inline const Job* nearest_drop(const Elevator& car, int target, bool path_only) {
    const Job* best = nullptr;
    for (const auto& job : car.on) {
        if (path_only && !on_path(car.floor, target, job.dst)) continue;
        if (!best || distance(car.floor, job.dst) < distance(car.floor, best->dst) ||
            (distance(car.floor, job.dst) == distance(car.floor, best->dst) &&
             older(job, *best))) {
            best = &job;
        }
    }
    return best;
}

// Returns true when the oldest unresolved request warrants priority.
// The returned service stop uses an explicit pickup list. Normal routing
// remains untouched whenever no request has crossed the priority threshold.
inline bool priority_stop(const Elevator& car, double now, Stop& stop) {
    const Job* oldest = nullptr;
    bool waiting = false;
    for (const auto& job : car.jobs) {
        if (!oldest || older(job, *oldest)) {
            oldest = &job;
            waiting = true;
        }
    }
    for (const auto& job : car.on) {
        if (!oldest || older(job, *oldest)) {
            oldest = &job;
            waiting = false;
        }
    }
    if (!oldest || now - oldest->time < priority_age(car)) return false;

    const int target = waiting ? oldest->src : oldest->dst;
    stop = {target, {}, {}};

    // Deliver anyone along the direct path first. If a full car has no
    // destination on the way to an urgent pickup, free a seat at its
    // nearest onboard destination instead of making an empty pickup stop.
    const Job* drop = nearest_drop(car, target, true);
    if (waiting && car.on.size() >= size_t(car.cap) && !drop)
        drop = nearest_drop(car, target, false);
    if (drop && drop->dst != target) stop.floor = drop->dst;

    // All actual dropoffs are evaluated when the doors open. In a priority
    // delivery/relief stop do not admit newer riders, so free seats stay free.
    if (!waiting || stop.floor != target) return true;

    size_t staying = 0;
    for (const auto& job : car.on)
        if (job.dst != target) ++staying;
    if (staying >= size_t(car.cap)) return true;
    const size_t available = size_t(car.cap) - staying;

    // Reserve one seat for the oldest caller. Fill remaining seats with
    // already waiting riders at the same source travelling in its direction.
    // The explicit list prevents later arrivals from stealing the reservation.
    stop.pick.push_back(*oldest);
    const bool up = oldest->dst > oldest->src;
    for (const auto& job : car.jobs) {
        if (stop.pick.size() >= available) break;
        if (job.id != oldest->id && job.src == target &&
            (job.dst > job.src) == up)
            stop.pick.push_back(job);
    }
    return true;
}

} // namespace age_sensitive
