"""Compare native PC and ESP32 execution of the same simulated workload."""

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import time

from allocation_algorithm.discovery import available_algorithms, native_executable
from request_generator.generator import TRAFFIC_PATTERNS
from shared.common import ROOT, floors, load
from simulator.research import write_json
from simulator.sessions import create_session


DEFAULT_ALGORITHMS = (
    "alg_look",
    "alg_hybrid_look",
    "alg_adaptive",
    "alg_nn_adaptive",
    "alg_nn_traffic",
    "alg_soft_age_look",
)
EVENTS = ("ASSIGN", "PICKUP", "DROPOFF")
TIME_TOLERANCE_S = 0.001


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip", help="ESP32 IP address from the serial monitor")
    parser.add_argument("--algorithms", nargs="+", choices=available_algorithms(),
                        default=DEFAULT_ALGORITHMS)
    parser.add_argument("--config", type=Path,
                        default=ROOT / "research" / "buildings" / "tower.json")
    parser.add_argument("--duration", type=float, default=300)
    parser.add_argument("--rate", type=float, default=0.08)
    parser.add_argument("--seed", type=int, default=67)
    parser.add_argument("--traffic-pattern", choices=TRAFFIC_PATTERNS, default="mixed")
    parser.add_argument("--output", type=Path, default=ROOT / "sessions" / "esp32_benchmark")
    args = parser.parse_args()
    if any(not math.isfinite(x) or x <= 0 for x in (args.rate, args.duration)):
        parser.error("Rate and duration must be finite and positive.")
    if len(set(args.algorithms)) != len(args.algorithms):
        parser.error("Duplicate algorithms are not allowed.")
    return args


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def run_session(args, algorithm, output, esp32):
    output.mkdir(parents=True, exist_ok=False)
    command = [
        sys.executable, str(ROOT / "main.py"), algorithm,
        "--config", str(args.config.resolve()),
        "--headless", str(args.duration),
        "--rate", str(args.rate), "--seed", str(args.seed),
        "--traffic-pattern", args.traffic_pattern,
        "--output", str(output),
    ]
    if esp32:
        command += ["--esp32", args.ip, "--profile-esp32"]
    started = time.perf_counter()
    subprocess.run(command, cwd=ROOT, check=True)
    elapsed = time.perf_counter() - started

    sessions = [path for path in output.iterdir() if path.is_dir()]
    if len(sessions) != 1 or not read_json(sessions[0] / "metadata.json")["completed"]:
        raise RuntimeError(f"Expected one completed simulation under {output}")
    session = sessions[0]
    info = read_json(session / "metadata.json")
    if (
        info["algorithms"] != [algorithm]
        or info["platform"] != ("ESP32" if esp32 else "PC")
        or info["traffic_pattern"] != args.traffic_pattern
        or info["arrival_rate_per_s"] != args.rate
        or info["requested_generation_duration_s"] != args.duration
    ):
        raise RuntimeError(f"Unexpected session metadata in {session}")
    if esp32 and not (session / "esp32_profile.json").is_file():
        raise RuntimeError(f"Missing ESP32 profile in {session}")
    return session, elapsed


def read_events(session, requests, config):
    """Check the passenger lifecycle before comparing two event streams."""
    served = {
        car["id"]: set(floors(car["floors"]))
        for car in config["building"]["elevators"]
    }
    capacity = {
        car["id"]: min(car["max_persons"], max(1, int(car["max_weight_kg"] // 75)))
        for car in config["building"]["elevators"]
    }
    occupancy = {car_id: 0 for car_id in served}
    events = {}
    service_order = {car_id: [] for car_id in served}
    request_keys = {(rid, kind) for rid in requests for kind in EVENTS}

    for row in read_csv(session / "output.csv"):
        key = (row["request_id"], row["event"])
        if key not in request_keys or key in events:
            raise RuntimeError(f"Unexpected or duplicate event {key} in {session}")
        rid, kind = key
        request = requests[rid]
        source, destination = int(request["src"]), int(request["dst"])
        car_id = row["elevator_id"]
        floor = int(row["floor"])
        expected_floor = destination if kind == "DROPOFF" else source
        if (
            int(row["src"]) != source or int(row["dst"]) != destination
            or floor != expected_floor
            or car_id not in served
            or not {source, destination} <= served[car_id]
        ):
            raise RuntimeError(f"Invalid elevator or floor for {key} in {session}")

        timestamp = float(row["time_s"])
        if not math.isfinite(timestamp):
            raise RuntimeError(f"Invalid timestamp for {key} in {session}")
        if kind == "PICKUP":
            occupancy[car_id] += 1
        elif kind == "DROPOFF":
            occupancy[car_id] -= 1
        if not 0 <= occupancy[car_id] <= capacity[car_id]:
            raise RuntimeError(f"Capacity violation for {key} in {session}")
        if kind != "ASSIGN":
            service_order[car_id].append(key)
        events[key] = (car_id, floor, timestamp)

    if set(events) != request_keys or any(occupancy.values()):
        raise RuntimeError(f"Incomplete passenger events in {session}")

    for rid, request in requests.items():
        assign, pickup, drop = (events[(rid, kind)] for kind in EVENTS)
        if not (
            assign[0] == pickup[0] == drop[0]
            and assign[2] <= pickup[2] <= drop[2]
            and math.isclose(assign[2], float(request["time_s"]),
                             rel_tol=0, abs_tol=TIME_TOLERANCE_S)
        ):
            raise RuntimeError(f"Invalid lifecycle for {rid} in {session}")

    return events, service_order


def compare_sessions(pc, esp, algorithm):
    pc_info = read_json(pc / "metadata.json")
    esp_info = read_json(esp / "metadata.json")
    if (
        pc_info["config"] != esp_info["config"]
        or pc_info["source_sha256"] != esp_info["source_sha256"]
        or pc_info["actual_generation_stop_s"] != esp_info["actual_generation_stop_s"]
    ):
        raise RuntimeError("PC and ESP32 workload metadata differ.")

    pc_requests = (pc / "requests.csv").read_bytes()
    if pc_requests != (esp / "requests.csv").read_bytes():
        raise RuntimeError("PC and ESP32 request streams differ; cannot compare.")

    request_rows = read_csv(pc / "requests.csv")
    requests = {row["request_id"]: row for row in request_rows}
    if len(requests) != len(request_rows):
        raise RuntimeError("Duplicate input request IDs.")
    pc_events, pc_order = read_events(pc, requests, pc_info["config"])
    esp_events, esp_order = read_events(esp, requests, pc_info["config"])

    mismatches = {kind: 0 for kind in EVENTS}
    time_mismatches = {kind: 0 for kind in EVENTS}
    max_delta = 0.0
    for key, pc_event in pc_events.items():
        esp_event = esp_events[key]
        if pc_event[:2] != esp_event[:2]:
            mismatches[key[1]] += 1
        delta = abs(pc_event[2] - esp_event[2])
        if delta > TIME_TOLERANCE_S:
            time_mismatches[key[1]] += 1
        max_delta = max(max_delta, delta)

    pc_stats = read_json(pc / "benchmark.json")
    esp_stats = read_json(esp / "benchmark.json")
    for stats in (pc_stats, esp_stats):
        if not (
            stats["passengers_picked_up"] == stats["passengers_dropped_off"] == len(requests)
        ):
            raise RuntimeError("Benchmark passenger counts disagree with the input stream.")
    pc_policy_path = pc / "policy_stats.json"
    esp_policy_path = esp / "policy_stats.json"
    policy_match = (
        read_json(pc_policy_path) == read_json(esp_policy_path)
        if pc_policy_path.exists() and esp_policy_path.exists() else None
    )

    metrics = (
        "average_waiting_time_s", "average_riding_time_s", "average_journey_time_s",
        "maximum_waiting_time_s", "p95_waiting_time_s", "simulation_duration_s",
    )
    comparisons = {
        name: dict(
            pc=pc_stats.get(name),
            esp32=esp_stats.get(name),
            difference_s=(
                esp_stats[name] - pc_stats[name]
                if esp_stats.get(name) is not None and pc_stats.get(name) is not None
                else None
            ),
        )
        for name in metrics
    }
    profile = read_json(esp / "esp32_profile.json")
    firmware = profile["firmware"]
    if firmware["algorithm"] != algorithm:
        raise RuntimeError("The ESP32 reported a different algorithm.")
    if firmware["successful_assignments"] != len(requests):
        raise RuntimeError("ESP32 profile assignment count disagrees with requests.")

    return dict(
        requests=len(requests),
        requests_identical=True,
        event_logs_byte_identical=(pc / "output.csv").read_bytes() == (esp / "output.csv").read_bytes(),
        elevator_or_floor_mismatches=mismatches,
        events_outside_time_tolerance=time_mismatches,
        time_tolerance_s=TIME_TOLERANCE_S,
        maximum_absolute_event_time_difference_s=max_delta,
        service_order_matches=pc_order == esp_order,
        policy_stats_match=policy_match,
        events_match_within_tolerance=(
            not any(mismatches.values()) and not any(time_mismatches.values())
            and pc_order == esp_order
        ),
        benchmark=comparisons,
        esp32_profile=profile,
    )


def main():
    args = arguments()
    if native_executable() is None:
        raise RuntimeError("Build the native PC allocator before the paired benchmark.")

    config = load(args.config)
    config["seed"] = args.seed
    root = create_session(args.output.resolve())
    report = dict(
        completed=False,
        config=config,
        rate=args.rate,
        duration_s=args.duration,
        traffic_pattern=args.traffic_pattern,
        algorithms=list(args.algorithms),
        results={},
    )
    write_json(root / "comparison.json", report)
    print(f"Results: {root}", flush=True)

    for algorithm in args.algorithms:
        target = root / algorithm
        target.mkdir()
        print(f"\n{algorithm}: PC reference", flush=True)
        pc, pc_elapsed = run_session(args, algorithm, target / "pc", False)
        print(f"\n{algorithm}: ESP32 profile", flush=True)
        esp, esp_elapsed = run_session(args, algorithm, target / "esp32", True)

        result = compare_sessions(pc, esp, algorithm)
        result["pc_session"] = pc.relative_to(root).as_posix()
        result["esp32_session"] = esp.relative_to(root).as_posix()
        result["pc_process_wall_duration_s"] = pc_elapsed
        result["esp32_process_wall_duration_s"] = esp_elapsed
        report["results"][algorithm] = result
        write_json(root / "comparison.json", report)
        print(
            f"{algorithm}: events match within tolerance = "
            f"{result['events_match_within_tolerance']}", flush=True
        )

    report["completed"] = True
    write_json(root / "comparison.json", report)
    print(f"ESP32 comparisons complete. Results: {root}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted; completed pairs remain in the results folder.", file=sys.stderr)
        sys.exit(130)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Benchmark stopped: {error}", file=sys.stderr)
        sys.exit(1)
