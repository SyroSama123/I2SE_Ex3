#pragma once

#include "elevator_types.h"
#include <array>
#include <cmath>
#include <limits>
#include <utility>

namespace hybrid {

// Limit speculative insertions independently of building size. All passengers
// remain in jobs; the limit only controls how far ahead we search.
constexpr size_t insertion_horizon = 5;
constexpr size_t feature_count = 12;
using Features = std::array<float, feature_count>;

inline double travel_time(const Elevator& car, int from, int to) {
    const double distance = std::abs(double(to) - from);
    const double ramp = car.speed / car.accel;
    if (distance <= car.speed * ramp)
        return 2 * std::sqrt(distance / car.accel);
    return distance / car.speed + ramp;
}

inline double span(const Elevator& car) {
    return std::max(1.0, double(car.served.back()) - car.served.front());
}

inline double cycle_time(const Elevator& car) {
    return std::max(1.0, travel_time(car, car.served.front(), car.served.back()) +
                             2 * car.doors + 2 * car.handling);
}

inline float saturate(double x) {
    return float(std::max(0.0, x) / (1 + std::max(0.0, x)));
}

// Features are local to a car, not tied to the number or IDs of elevators,
// floor numbering, or a particular building. Python uses these exact values.
inline Features features(const Elevator& car, double now) {
    const double count = double(car.jobs.size());
    const double denominator = std::max(1.0, count);
    const double range = span(car);
    double current = 0, aligned = 0, source_distance = 0, trip = 0;
    double oldest = 0, same_source = 0;
    for (const Job& job : car.jobs) {
        current += job.src == car.floor;
        aligned += (double(job.dst) - job.src) * car.dir > 0;
        source_distance += std::abs(double(job.src) - car.floor) / range;
        trip += std::abs(double(job.dst) - job.src) / range;
        oldest = std::max(oldest, now - job.time);
        // Linear-time proxy for clustering, relative to the oldest request.
        same_source += job.src == car.jobs.front().src;
    }
    double drop_distance = 0;
    for (const Job& job : car.on)
        drop_distance += std::abs(double(job.dst) - car.floor) / range;

    return {{
        saturate(count / car.cap),
        float(double(car.on.size()) / car.cap),
        saturate(count / 5),
        float(current / denominator),
        float(aligned / denominator),
        float(source_distance / denominator),
        float(trip / denominator),
        float(same_source / denominator),
        saturate(oldest / cycle_time(car)),
        float(drop_distance / std::max<size_t>(1, car.on.size())),
        saturate(travel_time(car, car.served.front(), car.served.back()) /
                 std::max(0.1, car.doors + car.handling)),
        saturate(double(car.cap) / 8)
    }};
}

inline std::vector<Stop> merge_adjacent(const std::vector<Stop>& route) {
    std::vector<Stop> merged;
    for (const Stop& stop : route) {
        if (merged.empty() || merged.back().floor != stop.floor) {
            merged.push_back(stop);
        } else {
            auto& last = merged.back();
            last.drop.insert(last.drop.end(), stop.drop.begin(), stop.drop.end());
            last.pick.insert(last.pick.end(), stop.pick.begin(), stop.pick.end());
        }
    }
    return merged;
}

inline bool feasible(const Elevator& car, const std::vector<Stop>& route) {
    int load = int(car.on.size());
    for (const Stop& stop : route) {
        load -= int(stop.drop.size());
        if (load < 0) return false;
        load += int(stop.pick.size());
        if (load > car.cap) return false;
    }
    return load == 0;
}

// Remaining passenger journey sum, approximately timed at door opening.
inline double route_cost(const Elevator& car, const std::vector<Stop>& route) {
    double time = 0, cost = 0;
    int floor = car.floor;
    for (const Stop& stop : route) {
        time += travel_time(car, floor, stop.floor) + car.doors / 2;
        cost += time * stop.drop.size();
        time += car.doors / 2 + car.handling * (stop.drop.size() + stop.pick.size());
        floor = stop.floor;
    }
    return cost;
}

inline Stop insertion_stop(const Elevator& car) {
    std::vector<Stop> route;
    // Seed with all onboard destinations, nearest first, grouping identical floors.
    for (const Job& job : car.on) route.push_back({job.dst, {job}, {}});
    std::stable_sort(route.begin(), route.end(), [&](const Stop& a, const Stop& b) {
        return std::make_pair(std::abs(double(a.floor) - car.floor), a.floor) <
               std::make_pair(std::abs(double(b.floor) - car.floor), b.floor);
    });
    route = merge_adjacent(route);

    for (size_t i = 0; i < std::min(insertion_horizon, car.jobs.size()); ++i) {
        const Job& job = car.jobs[i];
        // Prevent an enormous onboard route from making insertion expensive.
        // Deliver onboard riders first in that case.
        if (route.size() >= 16) break;
        std::vector<Stop> best;
        double best_cost = std::numeric_limits<double>::infinity();
        for (size_t a = 0; a <= route.size(); ++a) {
            for (size_t b = a + 1; b <= route.size() + 1; ++b) {
                auto candidate = route;
                candidate.insert(candidate.begin() + a, Stop{job.src, {}, {job}});
                candidate.insert(candidate.begin() + b, Stop{job.dst, {job}, {}});
                candidate = merge_adjacent(candidate);
                if (!feasible(car, candidate)) continue;
                double cost = route_cost(car, candidate);
                if (cost < best_cost) {
                    best_cost = cost;
                    best = std::move(candidate);
                }
            }
        }
        if (!best.empty()) route = std::move(best);
    }
    return route.front(); // called only when there are passengers
}

inline Stop look_stop(Elevator& car) {
    const int floor = car.floor;
    auto ahead = [&](int f, int direction) {
        return (double(f) - floor) * direction >= 0;
    };
    auto nearest = [&](int direction, int& target) {
        bool found = false;
        auto consider = [&](int f) {
            if (ahead(f, direction) &&
                (!found || (double(f) - target) * direction < 0)) {
                target = f;
                found = true;
            }
        };
        for (const Job& job : car.on) consider(job.dst);
        if (car.on.size() < size_t(car.cap)) {
            for (const Job& job : car.jobs)
                if ((double(job.dst) - job.src) * direction > 0) consider(job.src);
        }
        return found;
    };
    int target = floor;
    if (nearest(car.dir, target)) return {target, {}, {}};

    // If only opposite-direction pickups lie ahead, turn at the furthest
    // such calling floor instead of travelling to an unused terminal floor.
    if (car.on.size() < size_t(car.cap)) {
        bool found = false;
        for (const Job& job : car.jobs) {
            if (ahead(job.src, car.dir) &&
                (!found || (double(job.src) - target) * car.dir > 0)) {
                target = job.src;
                found = true;
            }
        }
        if (found) {
            car.dir = -car.dir;
            return {target, {}, {}};
        }
    }
    car.dir = -car.dir;
    if (nearest(car.dir, target)) return {target, {}, {}};

    // Remaining calls lie behind us and want the opposite direction.
    // The nearest such pickup is always reachable when no riders are onboard.
    for (const Job& job : car.jobs)
        if (target == floor ||
            std::abs(double(job.src) - floor) < std::abs(double(target) - floor))
            target = job.src;
    for (const Job& job : car.jobs)
        if (job.src == target) {
            car.dir = job.dst > target ? 1 : -1;
            break;
        }
    return {target, {}, {}};
}

inline Stop choose_stop(Elevator& car, bool use_insertion) {
    return use_insertion ? insertion_stop(car) : look_stop(car);
}

// Exactly one passenger representation is maintained across policy changes.
// Never board outside capacity or before the request becomes available.
inline Stop board(Elevator& car, const Stop& planned, bool insertion, double now) {
    Stop result{planned.floor, {}, {}};
    for (auto it = car.on.begin(); it != car.on.end();) {
        if (it->dst == planned.floor) {
            result.drop.push_back(*it);
            it = car.on.erase(it);
        } else ++it;
    }
    for (auto it = car.jobs.begin(); it != car.jobs.end();) {
        bool eligible = insertion
            ? std::any_of(planned.pick.begin(), planned.pick.end(),
                          [&](const Job& job) { return job.id == it->id; })
            : (double(it->dst) - it->src) * car.dir > 0;
        if (eligible && it->src == planned.floor && it->time <= now + 1e-9 &&
            car.on.size() < size_t(car.cap)) {
            result.pick.push_back(*it);
            car.on.push_back(*it);
            it = car.jobs.erase(it);
        } else ++it;
    }
    return result;
}

// Online conventional baseline. No trained parameters or fixed arrival rate.
inline bool heuristic_insertion(const Elevator& car) {
    const double waiting = double(car.jobs.size());
    return waiting <= 2 || (waiting <= 5 && waiting <= 0.5 * car.cap &&
                            car.on.size() <= size_t(car.cap / 2));
}

// Common assignment rule used by all four experimental policies, so the
// comparison isolates scheduling rather than changing dispatch as well.
inline double assignment_cost(const Elevator& car, const Job& job) {
    int floor = car.has_active_stop ? car.active_stop.floor : car.floor;
    double remaining = car.has_active_stop
        ? travel_time(car, car.floor, floor) + car.doors : 0;
    double work = double(car.jobs.size() + car.on.size()) / car.cap;
    return remaining + travel_time(car, floor, job.src) + work * cycle_time(car);
}

} // namespace hybrid
