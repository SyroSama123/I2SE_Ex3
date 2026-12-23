// Offline only. Generate random valid passenger snapshots and evaluate both
// fixed routing policies on each snapshot using the shared C++ scheduler.
#include "../allocation_algorithm/native/hybrid.h"
#include <iostream>
#include <iomanip>
#include <random>
#include <stdexcept>

class Scenarios {
    std::mt19937 random;
public:
    explicit Scenarios(unsigned seed) : random(seed) {}

    int integer(int lo, int hi) {
        return std::uniform_int_distribution<int>(lo, hi)(random);
    }

    double real(double lo, double hi) {
        return std::uniform_real_distribution<double>(lo, hi)(random);
    }

    Elevator snapshot(double now) {
        Elevator car;
        car.id = "training";
        const int count = integer(2, 30);
        const int bottom = integer(-6, 4);
        const int gap = integer(1, 3);
        for (int i = 0; i < count; ++i)
            car.served.push_back(bottom + i * gap);
        car.floor = car.served[integer(0, count - 1)];
        car.cap = integer(1, 20);
        car.speed = real(0.5, 2.5);
        car.accel = real(0.2, 1.2);
        car.doors = real(1, 8);
        car.handling = real(0.5, 2);
        car.dir = integer(0, 1) ? 1 : -1;

        const int lobby = car.served[integer(0, count - 1)];
        const int pattern = integer(0, 2);
        const int waiting = integer(0, 14);
        const int onboard = integer(0, std::min(6, car.cap));
        const double max_age = real(5, 300);

        for (int i = 0; i < waiting + onboard; ++i) {
            int src = car.served[integer(0, count - 1)];
            int dst = car.served[integer(0, count - 1)];
            if (pattern == 1 && integer(0, 2) != 0) src = lobby;
            if (pattern == 2 && integer(0, 2) != 0) dst = lobby;
            while (src == dst) dst = car.served[integer(0, count - 1)];
            const Job job{std::to_string(i), now - real(0, max_age), src, dst};
            if (i < waiting) car.jobs.push_back(job);
            else car.on.push_back(job);
        }
        std::stable_sort(car.jobs.begin(), car.jobs.end(),
                         [](const Job& a, const Job& b) { return a.time < b.time; });
        return car;
    }
};

// No future arrivals. Use the same movement and boarding logic as runtime,
// but deterministic mean handling and half of total door time for opening.
double drain(Elevator car, bool insertion, double now) {
    double cost = 0, elapsed = 0;
    const size_t limit = 4 * (car.jobs.size() + car.on.size()) + 20;
    for (size_t i = 0; i < limit; ++i) {
        if (car.jobs.empty() && car.on.empty()) return cost;
        const Stop stop = hybrid::choose_stop(car, insertion);
        if (!car.serves(stop.floor)) throw std::runtime_error("Invalid floor");
        elapsed += hybrid::travel_time(car, car.floor, stop.floor) + car.doors / 2;
        const auto events = hybrid::board(car, stop, insertion, now + elapsed);
        cost += elapsed * events.drop.size();
        elapsed += car.doors / 2 + car.handling * (events.pick.size() + events.drop.size());
        car.floor = stop.floor;
        if (car.on.size() > size_t(car.cap)) throw std::runtime_error("Capacity exceeded");
    }
    throw std::runtime_error("Routing policy did not drain");
}

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "Usage: generate_training_data SEED SAMPLES\n";
        return 1;
    }
    Scenarios scenarios(unsigned(std::stoul(argv[1])));
    const int samples = std::stoi(argv[2]);
    constexpr double now = 300;
    std::cout << std::setprecision(10);
    for (int i = 0; i < samples; ++i) {
        Elevator car = scenarios.snapshot(now);
        if (car.jobs.empty() && car.on.empty()) { --i; continue; }
        const auto inputs = hybrid::features(car, now);
        for (float value : inputs) std::cout << value << ',';
        std::cout << drain(car, true, now) << ',' << drain(car, false, now) << '\n';
    }
}
