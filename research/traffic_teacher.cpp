// Offline counterfactual teacher. Real simulator decision snapshots and
// subsequent assignments are recorded by trace_writer.h. The teacher uses
// the shared routing functions with deterministic travel/handling estimates.
#include "../allocation_algorithm/native/traffic_features.h"
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>

namespace {

struct Snapshot {
    Elevator car;
    double decision_time = 0;
    double feature_time = 0;
};

struct Trace {
    std::vector<Snapshot> snapshots;
    std::map<std::string, std::vector<Job>> arrivals;
};

Job read_job(std::istream& input) {
    Job job{};
    if (!(input >> std::quoted(job.id) >> job.time >> job.src >> job.dst))
        throw std::runtime_error("Invalid trace job");
    return job;
}

std::vector<Job> read_jobs(std::istream& input) {
    size_t count;
    if (!(input >> count)) throw std::runtime_error("Missing job count");
    std::vector<Job> jobs;
    for (size_t i = 0; i < count; ++i) jobs.push_back(read_job(input));
    return jobs;
}

Trace read_trace(const std::string& path) {
    std::ifstream file(path);
    if (!file) throw std::runtime_error("Cannot open trace");
    Trace trace;
    std::string line;
    while (std::getline(file, line)) {
        std::istringstream input(line);
        char kind;
        std::string id;
        if (!(input >> kind >> std::quoted(id))) throw std::runtime_error("Invalid trace row");
        if (kind == 'A') {
            trace.arrivals[id].push_back(read_job(input));
        } else if (kind == 'S') {
            Snapshot snapshot;
            Elevator& car = snapshot.car;
            car.id = id;
            size_t floor_count;
            if (!(input >> snapshot.decision_time >> snapshot.feature_time
                        >> car.floor >> car.cap >> car.speed >> car.accel
                        >> car.doors >> car.door_open >> car.handling >> car.dir
                        >> car.recent_assignments >> car.last_assignment >> floor_count))
                throw std::runtime_error("Invalid trace snapshot");
            for (size_t i = 0; i < floor_count; ++i) {
                int floor;
                if (!(input >> floor)) throw std::runtime_error("Invalid served floor");
                car.served.push_back(floor);
            }
            car.jobs = read_jobs(input);
            car.on = read_jobs(input);
            trace.snapshots.push_back(std::move(snapshot));
        } else {
            throw std::runtime_error("Unknown trace row");
        }
    }
    return trace;
}

struct Cost {
    double journey = 0;
    double overdue_wait = 0;
    double max_wait = 0;

    double total() const {
        return journey + 0.75 * overdue_wait + 0.5 * max_wait;
    }
};

// Compare the first scheduling choice, then use the same heuristic
// continuation for both branches. The same future arrivals are delivered to
// this elevator in each branch. All included passengers must be served.
Cost rollout(const Snapshot& snapshot, const std::vector<Job>& future, bool first_insertion) {
    Elevator car = snapshot.car;
    const double start = snapshot.decision_time;
    const double wait_limit = traffic::wait_limit(car);
    double time = start;
    size_t arrived = 0;
    size_t delivered = 0;
    size_t total = car.jobs.size() + car.on.size() + future.size();
    const size_t limit = 8 * total + 50;
    bool first = true;
    Cost cost;

    auto accept_arrivals = [&](double until) {
        while (arrived < future.size() && future[arrived].time <= until + 1e-9) {
            car.jobs.push_back(future[arrived]);
            ++arrived;
        }
    };
    for (size_t i = 0; i < limit; ++i) {
        if (car.jobs.empty() && car.on.empty()) {
            if (arrived == future.size()) {
                if (delivered != total) throw std::runtime_error("Passenger lost in rollout");
                return cost;
            }
            time = std::max(time, future[arrived].time);
            accept_arrivals(time);
        }
        bool insertion = first ? first_insertion : hybrid::heuristic_insertion(car);
        first = false;
        const Stop stop = hybrid::choose_stop(car, insertion);
        if (!car.serves(stop.floor)) throw std::runtime_error("Teacher selected unserved floor");
        if (insertion && stop.floor != car.floor)
            car.dir = stop.floor > car.floor ? 1 : -1;

        // Arrivals while travelling can board at a directional stop; only
        // previously planned pickups board at an insertion stop.
        time += hybrid::travel_time(car, car.floor, stop.floor) + car.door_open;
        accept_arrivals(time);
        const Stop events = hybrid::board(car, stop, insertion, time);
        if (car.on.size() > size_t(car.cap)) throw std::runtime_error("Teacher capacity violation");
        for (const Job& job : events.pick) {
            double wait = std::max(0.0, time - job.time);
            cost.overdue_wait += std::max(0.0, wait - wait_limit);
            cost.max_wait = std::max(cost.max_wait, wait);
        }
        for (const Job& job : events.drop) {
            // Prior time spent travelling/waiting is constant for the two
            // choices; subtract it from the remaining journey component.
            cost.journey += std::max(0.0, time - std::max(start, job.time));
            ++delivered;
        }
        time += car.doors - car.door_open +
                car.handling * (events.pick.size() + events.drop.size());
        accept_arrivals(time);
        car.floor = stop.floor;
    }
    throw std::runtime_error("Teacher did not drain all passengers");
}

} // namespace

int main(int argc, char** argv) {
    if (argc != 5) {
        std::cerr << "Usage: traffic_teacher TRACE GENERATION_SECONDS HORIZON_SECONDS STRIDE\n";
        return 1;
    }
    try {
        Trace trace = read_trace(argv[1]);
        double duration = std::stod(argv[2]);
        double horizon = std::stod(argv[3]);
        size_t stride = std::stoul(argv[4]);
        if (duration <= horizon || horizon <= 0 || stride == 0)
            throw std::runtime_error("Invalid teacher sampling parameters");

        size_t eligible = 0, samples = 0;
        std::cout << std::setprecision(17);
        for (const Snapshot& snapshot : trace.snapshots) {
            // Exclude the end of request generation to avoid using artificially
            // short future windows, and subsample nearby correlated snapshots.
            if (snapshot.decision_time + horizon > duration) continue;
            if (eligible++ % stride != 0) continue;

            const auto& arrivals = trace.arrivals.at(snapshot.car.id);
            std::vector<Job> future;
            for (const Job& job : arrivals) {
                if (job.time > snapshot.decision_time &&
                    job.time <= snapshot.decision_time + horizon)
                    future.push_back(job);
            }
            bool heuristic = hybrid::heuristic_insertion(snapshot.car);
            auto inputs = traffic::features(snapshot.car, snapshot.feature_time);
            Cost baseline = rollout(snapshot, future, heuristic);
            Cost alternative = rollout(snapshot, future, !heuristic);
            for (float value : inputs) std::cout << value << ',';
            std::cout << baseline.total() << ',' << alternative.total()
                      << ',' << future.size() << '\n';
            ++samples;
        }
        std::cerr << "Labeled " << samples << " decision snapshots\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
