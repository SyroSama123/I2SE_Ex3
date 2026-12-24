#pragma once

#include "elevator_types.h"
#include <fstream>
#include <iomanip>
#include <stdexcept>

class TraceWriter {
    std::ofstream stream;

    void write_job(const Job& job) {
        stream << ' ' << std::quoted(job.id) << ' ' << job.time
               << ' ' << job.src << ' ' << job.dst;
    }

    void write_jobs(const std::vector<Job>& jobs) {
        stream << ' ' << jobs.size();
        for (const auto& job : jobs) write_job(job);
    }

public:
    explicit TraceWriter(const char* path) {
        if (!path) return;
        stream.open(path);
        if (!stream) throw std::runtime_error("Cannot open training trace");
        stream << std::setprecision(17);
    }

    void assignment(const Elevator& car, const Job& job) {
        if (!stream.is_open()) return;
        stream << "A " << std::quoted(car.id);
        write_job(job);
        stream << '\n';
    }

    void decision(const Elevator& car, double decision_time, double feature_time) {
        if (!stream.is_open() || (car.jobs.empty() && car.on.empty())) return;
        stream << "S " << std::quoted(car.id) << ' ' << decision_time << ' '
               << feature_time << ' ' << car.floor << ' ' << car.cap << ' '
               << car.speed << ' ' << car.accel << ' ' << car.doors << ' '
               << car.door_open << ' ' << car.handling << ' ' << car.dir << ' '
               << car.recent_assignments << ' ' << car.last_assignment << ' '
               << car.served.size();
        for (int floor : car.served) stream << ' ' << floor;
        write_jobs(car.jobs);
        write_jobs(car.on);
        stream << '\n';
    }
};
