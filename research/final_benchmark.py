"""Run and resume the final local PC comparison suite.

Use the regular simulator CLI so the benchmark follows the same request
generation, allocator transport and logging path as earlier sessions.
"""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import subprocess
import sys

from allocation_algorithm.discovery import available_algorithms, native_executable
from request_generator.generator import TRAFFIC_PATTERNS
from shared.common import ROOT, load
from simulator.research import metadata, write_json


BUILDING_DIRECTORY = ROOT / "research" / "buildings"
BUILDINGS = (
    "tower", "compact", "zoned", "terraced",
    "residential_single", "hotel_twin", "hospital_three", "office_four",
    "highrise_zoned", "split_level_sparse",
)
HYBRID_ALGORITHMS = (
    "alg_hybrid_insertion", "alg_hybrid_look", "alg_adaptive",
    "alg_nn_adaptive", "alg_nn_traffic", "alg_soft_age_adaptive",
    "alg_soft_age_look",
)
ALGORITHMS = ("alg_1", "alg_look", "alg_standby_look", *HYBRID_ALGORITHMS)
SEEDS = (64, 65, 66)
RATES = (0.04, 0.08, 0.18)
DURATION = 1800
# The default design tests the effect of load using mixed traffic, and
# the effect of traffic direction at the same middle arrival rate.
DEFAULT_SCENARIOS = (
    ("mixed", 0.04),
    ("mixed", 0.08),
    ("mixed", 0.18),
    ("uniform", 0.08),
    ("up_peak", 0.08),
    ("down_peak", 0.08),
)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--buildings", nargs="+", choices=BUILDINGS, default=BUILDINGS)
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    parser.add_argument("--rates", nargs="+", type=float)
    parser.add_argument("--patterns", nargs="+", choices=TRAFFIC_PATTERNS)
    parser.add_argument("--full-grid", action="store_true",
                        help="Compare every pattern at every rate.")
    parser.add_argument("--output", type=Path, default=ROOT / "sessions" / "final_benchmark")
    parser.add_argument("--plan-only", action="store_true",
                        help="Print the selected workload count without running anything.")
    args = parser.parse_args()

    if args.rates and any(not math.isfinite(rate) or rate <= 0 for rate in args.rates):
        parser.error("Rates must be finite and positive.")
    for values in (args.buildings, args.seeds, args.rates, args.patterns):
        if values is not None and len(set(values)) != len(values):
            parser.error("Duplicate selections are not allowed.")
    return args


def scenarios(args):
    if args.full_grid or args.rates is not None or args.patterns is not None:
        return list(itertools.product(
            args.patterns or TRAFFIC_PATTERNS, args.rates or RATES
        ))
    return list(DEFAULT_SCENARIOS)


def make_manifest(configs):
    """Freeze the experiment's inputs so a resume cannot mix different builds."""
    reference = metadata(
        configs[BUILDINGS[0]], list(ALGORITHMS), RATES[0], DURATION, "PC"
    )
    return dict(
        algorithms=list(ALGORITHMS),
        generation_duration_s=DURATION,
        source_sha256=reference["source_sha256"],
        benchmark_runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        native_allocator_sha256=reference["native_allocator_sha256"],
        building_sha256={
            name: hashlib.sha256(
                (BUILDING_DIRECTORY / f"{name}.json").read_bytes()
            ).hexdigest()
            for name in BUILDINGS
        },
        default_seeds=list(SEEDS),
        default_scenarios=[dict(pattern=pattern, rate=rate)
                           for pattern, rate in DEFAULT_SCENARIOS],
    )


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def open_study(output, manifest):
    output.mkdir(parents=True, exist_ok=True)
    path = output / "study_manifest.json"
    if path.exists():
        if read_json(path) != manifest:
            raise RuntimeError(
                "The source, native executable, building files or experiment "
                "settings differ from the existing study. Restore them or use "
                "a new --output directory to avoid mixing results."
            )
        return

    # Never silently adopt results that were not part of this study.
    if any(output.iterdir()):
        raise RuntimeError("Choose an empty output directory for a new study.")
    write_json(path, manifest)


def session_key(session, configs, manifest):
    """Return the scenario for a completed, compatible session, or None."""
    metadata_path = session / "metadata.json"
    if not metadata_path.is_file():
        return None
    info = read_json(metadata_path)
    if not info.get("completed"):
        return None

    if (
        info.get("platform") != "PC"
        or info.get("algorithms") != manifest["algorithms"]
        or info.get("source_sha256") != manifest["source_sha256"]
        or info.get("native_allocator_sha256") != manifest["native_allocator_sha256"]
        or info.get("requested_generation_duration_s") != DURATION
        or info.get("traffic_pattern") not in TRAFFIC_PATTERNS
    ):
        raise RuntimeError(f"Incompatible completed session: {session}")

    config = info["config"]
    seed = config["seed"]
    building = next(
        (name for name, fixture in configs.items()
         if {**fixture, "seed": seed} == config),
        None,
    )
    if building is None:
        raise RuntimeError(f"Unknown building configuration: {session}")

    # A completed metadata flag is only written after the combined report.
    # Also check the expected output files so a partial copy is not skipped.
    benchmark = read_json(session / "benchmark.json")
    if not benchmark.get("completed") or set(benchmark["algorithms"]) != set(ALGORITHMS):
        raise RuntimeError(f"Incomplete comparison report: {session}")
    if not (session / "requests.csv").is_file():
        raise RuntimeError(f"Missing shared requests: {session}")
    for algorithm in ALGORITHMS:
        folder = session / algorithm
        expected = ["requests.csv", "output.csv", "benchmark.json", "diagnostics.csv"]
        if algorithm in HYBRID_ALGORITHMS:
            expected.append("policy_stats.json")
        if not all((folder / filename).is_file() for filename in expected):
            raise RuntimeError(f"Incomplete algorithm results: {folder}")
        if read_json(folder / "benchmark.json") != benchmark["algorithms"][algorithm]:
            raise RuntimeError(f"Benchmark records disagree: {folder}")

    return building, info["traffic_pattern"], info["arrival_rate_per_s"], seed


def completed_sessions(output, configs, manifest):
    completed = {}
    for session in sorted(output.iterdir()):
        if not session.is_dir() or not re.fullmatch(r"session_\d+", session.name):
            continue
        key = session_key(session, configs, manifest)
        if key is None:
            continue
        if key in completed:
            raise RuntimeError(f"Duplicate completed scenarios: {completed[key]} and {session}")
        completed[key] = session
    return completed


def write_index(output, completed):
    sessions = [
        dict(
            building=building, pattern=pattern, rate=rate, seed=seed,
            session=folder.name,
        )
        for (building, pattern, rate, seed), folder in sorted(completed.items())
    ]
    write_json(output / "study_index.json", dict(
        completed_comparisons=len(sessions),
        completed_simulations=len(sessions) * len(ALGORITHMS),
        sessions=sessions,
    ))


def run_comparison(output, key):
    building, pattern, rate, seed = key
    command = [
        sys.executable, str(ROOT / "main.py"), *ALGORITHMS,
        "--config", str(BUILDING_DIRECTORY / f"{building}.json"),
        "--rate", str(rate),
        "--seed", str(seed),
        "--traffic-pattern", pattern,
        "--headless", str(DURATION),
        "--output", str(output),
    ]
    subprocess.run(command, cwd=ROOT, check=True)


def main():
    args = arguments()
    selected = [
        (building, pattern, rate, seed)
        for building in args.buildings
        for pattern, rate in scenarios(args)
        for seed in args.seeds
    ]
    print(
        f"Selected comparisons: {len(selected)} | "
        f"individual simulations: {len(selected) * len(ALGORITHMS)}",
        flush=True,
    )
    if args.plan_only:
        for pattern, rate in scenarios(args):
            print(f"  {pattern}: {rate:g} requests/s")
        return

    if native_executable() is None:
        raise RuntimeError("Build the native elevator_allocator executable first.")
    if not set(ALGORITHMS) <= set(available_algorithms()):
        raise RuntimeError("Some final benchmark algorithms are not registered.")
    limit = read_json(ROOT / "config" / "simulator.json")["max_parallel_algorithms"]
    if type(limit) is not int or limit < len(ALGORITHMS):
        raise RuntimeError(f"The benchmark requires a parallel limit of at least {len(ALGORITHMS)}.")

    output = args.output.resolve()
    configs = {name: load(BUILDING_DIRECTORY / f"{name}.json") for name in BUILDINGS}
    manifest = make_manifest(configs)
    open_study(output, manifest)
    completed = completed_sessions(output, configs, manifest)
    write_index(output, completed)

    for number, key in enumerate(selected, start=1):
        building, pattern, rate, seed = key
        print(
            f"\n[{number}/{len(selected)}] {building} | {pattern} | "
            f"rate={rate:g} | seed={seed}", flush=True,
        )
        if key in completed:
            print(f"Already completed: {completed[key].name}", flush=True)
            continue

        # Only one comparison executes at a time. The ten simulations
        # within it share the same request generator as usual.
        previous = set(output.iterdir())
        run_comparison(output, key)
        created = [
            p for p in output.iterdir()
            if p not in previous and p.is_dir() and re.fullmatch(r"session_\d+", p.name)
        ]
        if len(created) != 1 or session_key(created[0], configs, manifest) != key:
            raise RuntimeError("The comparison did not produce its expected completed session.")
        completed[key] = created[0]
        write_index(output, completed)
        print(f"Saved {created[0].name}", flush=True)

    print(f"Selected comparisons completed. Results: {output}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted. Run the same command again to resume completed work.", file=sys.stderr)
        sys.exit(130)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Benchmark stopped: {error}", file=sys.stderr)
        sys.exit(1)
