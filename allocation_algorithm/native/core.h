#pragma once

#include <algorithm>
#include <cmath>
#include <string>
#include <vector>
#include <utility>

#include "elevator_types.h"
#include "hybrid.h"
#include "learned_model.h"
#include "traffic_model.h"
#include "age_sensitive.h"
#include "soft_age.h"

class Core {
    std::vector<Elevator> cars;
    size_t next = 0;
    std::vector<Job> history;
    double now = 0;
    std::string mode = "alg_1";

    bool age_mode() const {
        return mode == "alg_age_adaptive" || mode == "alg_age_look";
    }

    bool soft_age_mode() const {
        return mode == "alg_soft_age_adaptive" || mode == "alg_soft_age_look";
    }

    bool hybrid_mode() const {
        return mode == "alg_adaptive" || mode == "alg_nn_adaptive" ||
               mode == "alg_nn_traffic" ||
               mode == "alg_hybrid_insertion" || mode == "alg_hybrid_look" ||
               age_mode() || soft_age_mode();
    }

    bool standby() const { return mode.find("alg_standby_") == 0; }
    bool look_standby() const { return mode == "alg_standby_look"; }

    bool advanced() const {
        return mode == "alg_eta" || mode == "alg_insertion" ||
               (standby() && !look_standby());
    }

    double duration(const Elevator& car, const std::vector<Stop>& route, int floor) const {
        double time = 0;
        for (const auto& stop : route) {
            time += hybrid::travel_time(car, floor, stop.floor) + car.doors +
                    car.handling * (stop.pick.size() + stop.drop.size());
            floor = stop.floor;
        }
        return time;
    }

    int endpoint(const Elevator& car) const {
        return car.committed.empty() ? car.floor : car.committed.back().floor;
    }

    std::vector<Stop> insert(const std::vector<Stop>& route, const Job& job,
                             size_t pickup, size_t dropoff) const {
        auto candidate = route;
        candidate.insert(candidate.begin() + pickup, Stop{job.src, {}, {job}});
        candidate.insert(candidate.begin() + dropoff, Stop{job.dst, {job}, {}});
        return candidate;
    }

    bool feasible(const Elevator& car, const std::vector<Stop>& route) const {
        int load = 0;
        for (const auto& stop : route) {
            load -= int(stop.drop.size());
            if (load < 0) return false;
            load += int(stop.pick.size());
            if (load > car.cap) return false;
        }
        return load == 0;
    }

    double journey(const Elevator& car, const std::vector<Stop>& route, int floor) const {
        double time = 0, cost = 0;
        for (const auto& stop : route) {
            time += hybrid::travel_time(car, floor, stop.floor) + car.doors / 2;
            cost += time * stop.drop.size();
            time += car.doors / 2 + car.handling * (stop.pick.size() + stop.drop.size());
            floor = stop.floor;
        }
        return cost;
    }

    int standby_floor(const Elevator& car) const {
        double window = std::max(60.0, 14400.0 / (1 + history.size()));
        std::vector<double> weights(car.served.size(), 0);
        for (const auto& job : history) {
            auto it = std::lower_bound(car.served.begin(), car.served.end(), job.src);
            if (it == car.served.end() || *it != job.src) continue;
            double age = std::max(0.0, now - job.time) / window;
            double weight;
            if (mode == "alg_standby_exp") weight = std::exp(-age);
            else if (mode == "alg_standby_linear") weight = std::max(0.0, 1 - age);
            else weight = std::max(0.0, 1 - age * age);
            weights[it - car.served.begin()] += weight;
        }

        for (size_t i = 0; i < weights.size(); ++i) {
            weights[i] = .7 * weights[i] +
                         .3 * std::exp(-std::pow(double(car.served[i]) - car.floor, 2) / 2);
        }
        double best = 0;
        int target = car.floor;
        bool first = true;
        for (size_t i = 0; i < weights.size(); ++i) {
            int floor = car.served[i];
            double score = 0;
            if (mode == "alg_standby_greedy") {
                score = -weights[i];
            } else {
                for (size_t k = 0; k < weights.size(); ++k)
                    score += weights[k] * std::abs(double(car.served[k]) - floor);
            }
            if (first || score < best ||
                (score == best && std::abs(double(floor) - car.floor) <
                                  std::abs(double(target) - car.floor))) {
                first = false;
                best = score;
                target = floor;
            }
        }
        return target;
    }

    // Historic ETA and insertion modes commit an entire route at dispatch.
    Elevator* assign_advanced(const Job& job) {
        Elevator* best = nullptr;
        double best_cost = 0;
        std::vector<Stop> chosen;
        for (auto& car : cars) {
            if (!car.serves(job.src) || !car.serves(job.dst)) continue;
            int start = endpoint(car);
            double cost = 0;
            std::vector<Stop> candidate;
            if (mode == "alg_insertion") {
                bool found = false;
                double base = journey(car, car.pending, start);
                for (size_t a = 0; a <= car.pending.size(); ++a) {
                    for (size_t b = a + 1; b <= car.pending.size() + 1; ++b) {
                        auto route = insert(car.pending, job, a, b);
                        if (!feasible(car, route)) continue;
                        double value = journey(car, route, start) - base;
                        if (!found || value < cost) {
                            found = true;
                            cost = value;
                            candidate = std::move(route);
                        }
                    }
                }
                cost += duration(car, car.committed, car.floor);
            } else {
                candidate = insert(car.pending, job, car.pending.size(), car.pending.size() + 1);
                int end = car.pending.empty() ? start : car.pending.back().floor;
                cost = duration(car, car.committed, car.floor) +
                       duration(car, car.pending, start) +
                       hybrid::travel_time(car, end, job.src);
            }
            if (!best || cost < best_cost || (cost == best_cost && car.id < best->id)) {
                best = &car;
                best_cost = cost;
                chosen = std::move(candidate);
            }
        }
        if (best) best->pending = std::move(chosen);
        return best;
    }

    Elevator* assign_hybrid(const Job& job) {
        Elevator* best = nullptr;
        double best_cost = 0;
        for (auto& car : cars) {
            if (!car.serves(job.src) || !car.serves(job.dst)) continue;
            double cost = hybrid::assignment_cost(car, job);
            if (!best || cost < best_cost || (cost == best_cost && car.id < best->id)) {
                best = &car;
                best_cost = cost;
            }
        }
        if (best) {
            best->jobs.push_back(job);
            traffic::observe_assignment(*best, job.time);
        }
        return best;
    }

    std::vector<Stop> plan_hybrid(Elevator& car) {
        if (car.jobs.empty() && car.on.empty()) return {};
        bool insertion = mode == "alg_hybrid_insertion" ||
            ((mode == "alg_adaptive" || mode == "alg_age_adaptive" ||
              mode == "alg_soft_age_adaptive") &&
             hybrid::heuristic_insertion(car)) ||
            (mode == "alg_nn_adaptive" &&
             learned_model::insertion_probability(hybrid::features(car, now)) >= 0.5f);

        if (mode == "alg_nn_traffic") {
            bool heuristic = hybrid::heuristic_insertion(car);
            bool override = traffic_model::override_heuristic(traffic::features(car, now));
            insertion = heuristic != override;
            if (override) ++car.override_decisions;
        }
        const bool priority = age_mode() &&
            age_sensitive::priority_stop(car, now, car.active_stop);
        if (priority) {
            // The existing explicit-pickup boarding path also handles priority
            // stops. Count these separately from ordinary insertion decisions.
            insertion = true;
            ++car.priority_decisions;
        } else {
            if (soft_age_mode() && !insertion)
                car.active_stop = soft_age::look_stop(car, now);
            else
                car.active_stop = hybrid::choose_stop(car, insertion);
            if (insertion) ++car.insertion_decisions;
            else ++car.look_decisions;
        }
        if (insertion && car.active_stop.floor != car.floor)
            car.dir = car.active_stop.floor > car.floor ? 1 : -1;
        car.has_active_stop = true;
        car.active_insertion = insertion;
        return {{car.active_stop.floor, {}, {}}};
    }

    // Historic SCAN/LOOK scheduling is kept separate for reproducible benchmarks.
    std::vector<Stop> plan_directional(Elevator& car) {
        if (car.jobs.empty() && car.on.empty()) {
            if (look_standby() && !history.empty()) {
                int floor = standby_floor(car);
                if (floor != car.floor) return {{floor, {}, {}}};
            }
            return {};
        }
        int floor = car.floor, dir = car.dir;
        auto candidates = [&](int direction) {
            std::vector<int> result;
            for (const auto& job : car.on)
                if ((job.dst - floor) * direction >= 0) result.push_back(job.dst);
            if (car.on.size() < size_t(car.cap)) {
                for (const auto& job : car.jobs)
                    if ((job.src - floor) * direction >= 0 &&
                        (job.dst - job.src) * direction > 0) result.push_back(job.src);
            }
            return result;
        };
        auto stops = candidates(dir);
        if (stops.empty()) {
            int end = dir > 0 ? car.served.back() : car.served.front();
            if (mode == "alg_scan" && floor != end) return {{end, {}, {}}};
            int target = floor;
            for (const auto& job : car.jobs)
                if ((job.src - floor) * dir > (target - floor) * dir) target = job.src;
            if (target != floor && car.on.size() < size_t(car.cap)) {
                car.dir = -dir;
                return {{target, {}, {}}};
            }
            dir = -dir;
            car.dir = dir;
            stops = candidates(dir);
        }
        if (stops.empty()) {
            for (const auto& job : car.on) stops.push_back(job.dst);
            if (stops.empty())
                for (const auto& job : car.jobs) stops.push_back(job.src);
            int target = *std::min_element(stops.begin(), stops.end(), [&](int a, int b) {
                return std::make_pair(std::abs(double(a) - floor), a) <
                       std::make_pair(std::abs(double(b) - floor), b);
            });
            if (car.on.empty()) {
                for (const auto& job : car.jobs) {
                    if (job.src == target) {
                        car.dir = job.dst > target ? 1 : -1;
                        break;
                    }
                }
            }
            return {{target, {}, {}}};
        }
        int target = *std::min_element(stops.begin(), stops.end(), [&](int a, int b) {
            return (a - floor) * dir < (b - floor) * dir;
        });
        return {{target, {}, {}}};
    }

public:
    bool select(const std::string& name) {
        static const char* const modes[] = {
            "alg_1", "alg_linear", "alg_nearest", "alg_scan", "alg_look",
            "alg_eta", "alg_insertion", "alg_standby_greedy", "alg_standby_linear",
            "alg_standby_exp", "alg_standby_quadratic", "alg_standby_clean",
            "alg_standby_look", "alg_adaptive", "alg_nn_adaptive",
            "alg_hybrid_insertion", "alg_hybrid_look", "alg_nn_traffic",
            "alg_age_adaptive", "alg_age_look",
            "alg_soft_age_adaptive", "alg_soft_age_look"
        };
        for (const char* candidate : modes) {
            if (name == candidate) {
                mode = name;
                return true;
            }
        }
        return false;
    }

    std::string name() const { return mode; }
    const std::vector<Elevator>& elevators() const { return cars; }
    double clock() const { return now; }

    bool dynamic() const {
        return hybrid_mode() || mode == "alg_linear" || mode == "alg_scan" ||
               mode == "alg_look" || look_standby();
    }

    void reset() {
        cars.clear();
        history.clear();
        now = 0;
        next = 0;
    }

    bool add(Elevator car) {
        std::sort(car.served.begin(), car.served.end());
        if (car.cap <= 0 || car.speed <= 0 || car.accel <= 0 || !car.serves(car.floor))
            return false;
        car.index = int(std::lower_bound(car.served.begin(), car.served.end(), car.floor) -
                        car.served.begin());
        car.dir = mode == "alg_linear" && car.index == int(car.served.size()) - 1 ? -1 : 1;
        cars.push_back(std::move(car));
        return true;
    }

    void state(Elevator& car, int floor, size_t remaining) {
        car.floor = floor;
        if (advanced() && remaining < car.committed.size()) {
            car.committed.erase(car.committed.begin(),
                                car.committed.end() - remaining);
        }
    }

    Elevator* find(const std::string& id) {
        for (auto& car : cars)
            if (car.id == id) return &car;
        return nullptr;
    }

    Elevator* assign(Job job) {
        now = hybrid_mode() ? std::max(now, job.time) : job.time;
        if (hybrid_mode()) return assign_hybrid(job);
        if (standby()) {
            history.push_back(job);
            while (history.size() > 256) history.erase(history.begin());
        }
        if (advanced()) return assign_advanced(job);

        Elevator* best = nullptr;
        double best_cost = 0;
        for (size_t i = 0; i < cars.size(); ++i) {
            auto& car = cars[mode == "alg_linear" ? next : i];
            if (mode == "alg_linear") next = (next + 1) % cars.size();
            if (!car.serves(job.src) || !car.serves(job.dst)) continue;
            double cost = std::abs(double(car.floor) - job.src);
            if (mode == "alg_1") {
                double floor = car.floor;
                cost = 0;
                for (const auto& queued : car.jobs) {
                    cost += std::abs(floor - queued.src) +
                            std::abs(double(queued.src) - queued.dst) + 2;
                    floor = queued.dst;
                }
                cost = (cost + std::abs(floor - job.src)) / car.speed;
            }
            if (!best || cost < best_cost || (cost == best_cost && car.id < best->id)) {
                best = &car;
                best_cost = cost;
            }
            if (mode == "alg_linear") break;
        }
        if (best) best->jobs.push_back(job);
        return best;
    }

    std::vector<Stop> plan(Elevator& car) {
        if (hybrid_mode()) return plan_hybrid(car);
        if (advanced()) {
            car.committed.clear();
            if (!car.pending.empty()) {
                car.committed.swap(car.pending);
                return car.committed;
            }
            if (standby() && !history.empty()) {
                int floor = standby_floor(car);
                if (floor != car.floor) {
                    car.committed = {{floor, {}, {}}};
                    return car.committed;
                }
            }
            return {};
        }
        if (mode == "alg_linear") {
            if (car.first) car.first = false;
            else if (car.served.size() > 1) car.index += car.dir;
            if (car.index == int(car.served.size()) - 1) car.dir = -1;
            else if (car.index == 0) car.dir = 1;
            return {{car.served[car.index], {}, {}}};
        }
        if (dynamic()) return plan_directional(car);
        if (car.jobs.empty()) return {};

        int src = car.jobs.front().src;
        std::vector<Job> batch;
        std::vector<int> destinations;
        for (const auto& job : car.jobs) {
            if (job.src != src || batch.size() >= size_t(car.cap)) break;
            batch.push_back(job);
            if (std::find(destinations.begin(), destinations.end(), job.dst) == destinations.end())
                destinations.push_back(job.dst);
        }
        std::sort(destinations.begin(), destinations.end(), [&](int a, int b) {
            return std::make_pair(std::abs(double(a) - src), a) <
                   std::make_pair(std::abs(double(b) - src), b);
        });
        std::vector<Stop> result = {{src, {}, batch}};
        for (int floor : destinations) {
            Stop stop{floor, {}, {}};
            for (const auto& job : batch)
                if (job.dst == floor) stop.drop.push_back(job);
            result.push_back(stop);
        }
        return result;
    }

    Stop boarding(Elevator& car, int floor, double time) {
        if (hybrid_mode()) {
            now = std::max(now, time);
            if (!car.has_active_stop || car.active_stop.floor != floor)
                return Stop{floor, {}, {}};
            Stop result = hybrid::board(car, car.active_stop, car.active_insertion, time);
            car.has_active_stop = false;
            return result;
        }
        Stop stop{floor, {}, {}};
        for (const auto& job : car.on)
            if (job.dst == floor) stop.drop.push_back(job);
        car.on.erase(std::remove_if(car.on.begin(), car.on.end(),
                                   [&](const Job& job) { return job.dst == floor; }),
                     car.on.end());
        if (mode != "alg_linear") {
            if (floor == car.served.back()) car.dir = -1;
            else if (floor == car.served.front()) car.dir = 1;
        }
        for (auto it = car.jobs.begin(); it != car.jobs.end();) {
            if (car.on.size() < size_t(car.cap) && it->src == floor &&
                it->time <= time + 1e-9 && (it->dst - floor) * car.dir > 0) {
                stop.pick.push_back(*it);
                car.on.push_back(*it);
                it = car.jobs.erase(it);
            } else {
                ++it;
            }
        }
        return stop;
    }

    void complete(Elevator& car, const std::string& id) {
        if (!dynamic())
            car.jobs.erase(std::remove_if(car.jobs.begin(), car.jobs.end(),
                                         [&](const Job& job) { return job.id == id; }),
                           car.jobs.end());
    }
};
