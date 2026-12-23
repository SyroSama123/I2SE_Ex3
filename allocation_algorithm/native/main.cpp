#include "core.h"
#include <iostream>
#include <sstream>
#include <iomanip>
#include <stdexcept>

void write_jobs(const std::vector<Job>& jobs) {
    std::cout << jobs.size();
    for (const auto& job : jobs) {
        std::cout << ' ' << std::quoted(job.id) << ' ' << job.time
                  << ' ' << job.src << ' ' << job.dst;
    }
}

int main() {
    Core core;
    std::string line;
    std::cout << std::setprecision(17);

    while (std::getline(std::cin, line)) {
        std::istringstream input(line);
        std::string op, id;
        input >> op;
        try {
            if (op == "select") {
                input >> std::quoted(id);
                if (!core.select(id)) throw std::runtime_error("Unknown algorithm");
            } else if (op == "reset") {
                core.reset();
            } else if (op == "add") {
                Elevator car;
                int count, floor;
                input >> std::quoted(car.id) >> car.floor >> car.cap >> car.speed
                      >> car.accel >> car.doors >> car.handling >> count;
                while (count-- > 0) {
                    input >> floor;
                    car.served.push_back(floor);
                }
                if (!core.add(car)) throw std::runtime_error("Invalid elevator");
            } else if (op == "request") {
                Job job;
                input >> std::quoted(job.id) >> job.time >> job.src >> job.dst;
                const auto car = core.assign(job);
                if (!car) throw std::runtime_error("No compatible elevator");
                std::cout << "ok " << std::quoted(car->id) << std::endl;
                continue;
            } else if (op == "dynamic_boarding") {
                std::cout << "ok " << core.dynamic() << std::endl;
                continue;
            } else if (op == "policy_stats") {
                std::cout << "ok " << core.elevators().size();
                for (const auto& car : core.elevators()) {
                    std::cout << ' ' << std::quoted(car.id)
                              << ' ' << car.insertion_decisions << ' ' << car.look_decisions;
                }
                std::cout << std::endl;
                continue;
            } else {
                input >> std::quoted(id);
                auto car = core.find(id);
                if (!car) throw std::runtime_error("Unknown elevator");

                if (op == "state") {
                    int floor;
                    size_t remaining;
                    input >> floor >> remaining;
                    core.state(*car, floor, remaining);
                } else if (op == "complete") {
                    while (input >> std::quoted(id)) core.complete(*car, id);
                } else if (op == "plan") {
                    auto route = core.plan(*car);
                    std::cout << "ok " << route.size();
                    for (const auto& stop : route) {
                        std::cout << ' ' << stop.floor << ' ';
                        write_jobs(stop.drop);
                        std::cout << ' ';
                        write_jobs(stop.pick);
                    }
                    std::cout << std::endl;
                    continue;
                } else if (op == "boarding") {
                    int floor;
                    double time;
                    input >> floor >> time;
                    auto stop = core.boarding(*car, floor, time);
                    std::cout << "ok ";
                    write_jobs(stop.drop);
                    std::cout << ' ';
                    write_jobs(stop.pick);
                    std::cout << std::endl;
                    continue;
                } else {
                    throw std::runtime_error("Unknown operation");
                }
            }
            std::cout << "ok" << std::endl;
        } catch (const std::exception& error) {
            std::cout << "error " << error.what() << std::endl;
        }
    }
}
