"""Compare the learned controllers and baselines on fresh simulator runs."""
import argparse
from collections import defaultdict
import csv
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import statistics

from research.simulation_runner import run_simulation, executable
from shared.common import ROOT, load, floors

MODES = (
    "alg_look", "alg_hybrid_insertion", "alg_hybrid_look",
    "alg_adaptive", "alg_nn_adaptive", "alg_nn_traffic",
)
METRICS = (
    "average_waiting_time_s", "average_riding_time_s", "average_journey_time_s",
    "maximum_waiting_time_s", "p95_waiting_time_s", "simulation_duration_s",
)


def verify_events(config, folder, benchmark):
    """Verify end-to-end passenger conservation and elevator constraints."""
    with (folder / "requests.csv").open(newline="", encoding="utf-8") as file:
        request_rows = list(csv.DictReader(file))
    requests = {row["request_id"]: row for row in request_rows}
    if len(requests) != len(request_rows):
        raise RuntimeError("Duplicate generated request ID")
    cars = {car["id"]: car for car in config["building"]["elevators"]}
    served = {name: set(floors(car["floors"])) for name, car in cars.items()}
    limits = {
        name: min(car["max_persons"], max(1, int(car["max_weight_kg"] // 75)))
        for name, car in cars.items()
    }
    occupancy = dict.fromkeys(cars, 0)
    history = defaultdict(list)
    with (folder / "output.csv").open(newline="", encoding="utf-8") as file:
        for event in csv.DictReader(file):
            rid, car, kind = event["request_id"], event["elevator_id"], event["event"]
            request = requests[rid]
            history[rid].append(event)
            if not {int(request["src"]), int(request["dst"])} <= served[car]:
                raise RuntimeError("Assigned elevator cannot serve request")
            if kind == "PICKUP":
                if int(event["floor"]) != int(request["src"]):
                    raise RuntimeError("Incorrect pickup floor")
                occupancy[car] += 1
            elif kind == "DROPOFF":
                if int(event["floor"]) != int(request["dst"]):
                    raise RuntimeError("Incorrect dropoff floor")
                occupancy[car] -= 1
            if not 0 <= occupancy[car] <= limits[car]:
                raise RuntimeError("Elevator capacity violation")
    if set(history) != set(requests) or any(occupancy.values()):
        raise RuntimeError("Passengers missing or still onboard")
    for events in history.values():
        times = [float(e["time_s"]) for e in events]
        if (
            [e["event"] for e in events] != ["ASSIGN", "PICKUP", "DROPOFF"]
            or len({e["elevator_id"] for e in events}) != 1
            or times != sorted(times)
        ):
            raise RuntimeError("Invalid passenger event sequence")
    if not len(requests) == benchmark["passengers_picked_up"] == benchmark["passengers_dropped_off"]:
        raise RuntimeError("Benchmark passenger counts do not match event logs")
    return len(requests)


def job(args):
    building, seed, rate, algorithm, output, duration = args
    config_path = ROOT / "research" / "buildings" / (building + ".json")
    config = load(config_path)
    config["seed"] = seed
    folder = output / f"{building}_{seed}_{rate:.2f}" / algorithm
    benchmark_path = run_simulation(config, folder, algorithm, rate, duration)
    benchmark = json.loads(benchmark_path.read_text())
    validated_passengers = verify_events(config, folder, benchmark)
    policy_path = folder / "policy_stats.json"
    return dict(
        building=building, seed=seed, rate=rate, algorithm=algorithm,
        benchmark=benchmark, validated_passengers=validated_passengers,
        policy_stats=json.loads(policy_path.read_text()) if policy_path.exists() else {},
        request_sha256=hashlib.sha256((folder / "requests.csv").read_bytes()).hexdigest(),
        output_sha256=hashlib.sha256((folder / "output.csv").read_bytes()).hexdigest(),
        config_sha256=hashlib.sha256(config_path.read_bytes()).hexdigest(),
    )


def summarize(results):
    groups = {}
    for result in results:
        key = (result["building"], result["rate"], result["seed"])
        groups.setdefault(key, {})[result["algorithm"]] = result
    for key, session in groups.items():
        if set(session) != set(MODES):
            raise RuntimeError(f"Incomplete results: {key}")
        hashes = {r["request_sha256"] for r in session.values()}
        counts = {r["benchmark"]["passengers_dropped_off"] for r in session.values()}
        if len(hashes) != 1 or len(counts) != 1:
            raise RuntimeError(f"Different request streams or passenger counts: {key}")
    summary = []
    for building, rate in sorted({(b, r) for b, r, _ in groups}):
        sessions = [s for (b, r, _), s in groups.items() if (b, r) == (building, rate)]
        algorithms = {}
        for name in MODES:
            rows = [s[name] for s in sessions]
            algorithms[name] = {
                metric: statistics.mean(row["benchmark"][metric] for row in rows)
                for metric in METRICS
            }
            algorithms[name]["journey_wins"] = sum(
                s[name]["benchmark"]["average_journey_time_s"] ==
                min(row["benchmark"]["average_journey_time_s"] for row in s.values())
                for s in sessions
            )
            algorithms[name]["policy_counts"] = {
                kind: sum(
                    counts.get(kind, 0)
                    for row in rows for counts in row["policy_stats"].values()
                )
                for kind in ("insertion", "look", "overrides")
            }
        summary.append(dict(building=building, rate=rate, sessions=len(sessions),
                            algorithms=algorithms))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "research" / "traffic_evaluation")
    parser.add_argument("--buildings", nargs="+", default=["tower", "terraced"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[47, 48, 49])
    parser.add_argument("--rates", nargs="+", type=float, default=[0.08, 0.12, 0.18])
    parser.add_argument("--duration", type=float, default=1800)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.duration <= 0 or args.workers <= 0 or any(r <= 0 for r in args.rates):
        parser.error("Duration, worker count and rates must be positive")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    tasks = [
        (b, s, r, a, output, args.duration)
        for b in args.buildings for s in args.seeds for r in args.rates for a in MODES
    ]
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(job, tasks):
            results.append(result)
            print(
                f'{len(results)}/{len(tasks)} {result["building"]} '
                f'seed {result["seed"]} rate {result["rate"]} {result["algorithm"]}: '
                f'AJT {result["benchmark"]["average_journey_time_s"]:.2f}s',
                flush=True,
            )
    report = dict(
        duration_s=args.duration,
        buildings=args.buildings, seeds=args.seeds, rates=args.rates,
        executable_sha256=hashlib.sha256(executable("elevator_allocator").read_bytes()).hexdigest(),
        model_sha256=hashlib.sha256(
            (ROOT / "allocation_algorithm/native/traffic_model.h").read_bytes()
        ).hexdigest(),
        summary=summarize(results), runs=results,
        verification=dict(
            validated_runs=len(results),
            completed_journeys=sum(r["validated_passengers"] for r in results),
            checks=[
                "identical request streams within comparisons",
                "one assignment, pickup and dropoff per generated passenger",
                "compatible and consistent elevator, correct floors, ordered times",
                "capacity respected and no passengers left onboard",
            ],
        ),
        source_sha256={
            str(path.relative_to(ROOT)).replace("\\", "/"):
                hashlib.sha256(path.read_bytes()).hexdigest()
            for directory in ("allocation_algorithm", "simulator", "request_generator", "shared", "research")
            for path in sorted((ROOT / directory).rglob("*"))
            if path.is_file() and path.suffix in (".py", ".cpp", ".h")
            and not any(part in path.parts for part in ("build", "traffic_data", "traffic_evaluation"))
        },
    )
    (output / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
