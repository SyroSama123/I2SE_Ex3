"""Collect simulation states and label matched future-arrival rollouts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

from research.simulation_runner import executable, run_simulation
from shared.common import ROOT, load

BUILDINGS = ("tower", "compact", "zoned")
RATES = (0.06, 0.12, 0.20)
SPLIT_SEEDS = {"train": (1001, 1002), "validation": (2001,), "test": (3001,)}
# Deliberately use several existing policies to collect diverse queue states.
BEHAVIOURS = ("alg_adaptive", "alg_nn_adaptive", "alg_hybrid_look")


def scenarios():
    for split, seeds in SPLIT_SEEDS.items():
        buildings = BUILDINGS + (("terraced",) if split == "test" else ())
        for seed in seeds:
            for i, building in enumerate(buildings):
                for j, rate in enumerate(RATES):
                    mode = BEHAVIOURS[(seed + i + j) % len(BEHAVIOURS)]
                    yield dict(split=split, seed=seed, building=building,
                               rate=rate, behaviour=mode)


def collect_one(args):
    scenario, output, duration, horizon, stride = args
    scenario = dict(scenario)
    name = f'{scenario["building"]}_{scenario["seed"]}_{scenario["rate"]:.2f}'
    folder = output / scenario["split"] / name
    config_path = ROOT / "research" / "buildings" / (scenario["building"] + ".json")
    config = load(config_path)
    config["seed"] = scenario["seed"]

    benchmark = run_simulation(
        config, folder, scenario["behaviour"], scenario["rate"], duration, trace=True,
    )
    dataset = folder / "labeled.csv"
    with dataset.open("wb") as file:
        subprocess.run([
            str(executable("traffic_teacher")), str(folder / "decision_trace.txt"),
            str(duration), str(horizon), str(stride),
        ], stdout=file, check=True)

    samples = sum(1 for line in dataset.read_bytes().splitlines() if line)
    if not samples:
        raise RuntimeError(f"No snapshots for {name}")
    scenario.update(
        samples=samples,
        dataset=dataset.relative_to(output).as_posix(),
        completed_passengers=json.loads(benchmark.read_text())["passengers_dropped_off"],
        config_sha256=hashlib.sha256(config_path.read_bytes()).hexdigest(),
        dataset_sha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),
    )
    return scenario


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "research" / "traffic_data")
    parser.add_argument("--duration", type=float, default=1200)
    parser.add_argument("--horizon", type=float, default=120)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 0 < args.horizon < args.duration or args.stride < 1 or args.workers < 1:
        parser.error("Require positive workers, stride, and duration > horizon > 0")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    # Never let stale metadata describe an incomplete collection.
    if manifest_path.exists():
        manifest_path.unlink()
    tasks = [(s, output, args.duration, args.horizon, args.stride) for s in scenarios()]
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(collect_one, tasks):
            results.append(result)
            print(
                f'{len(results)}/{len(tasks)}: {result["split"]} '
                f'{result["building"]}, seed {result["seed"]}, '
                f'rate {result["rate"]}: {result["samples"]} snapshots',
                flush=True,
            )
    provenance_files = [
        "allocation_algorithm/native/traffic_features.h",
        "allocation_algorithm/native/hybrid.h",
        "allocation_algorithm/native/core.h",
        "allocation_algorithm/native/trace_writer.h",
        "allocation_algorithm/native/elevator_types.h",
        "allocation_algorithm/native/main.cpp",
        "allocation_algorithm/allocator_server.py",
        "research/simulation_runner.py",
        "research/collect_traffic_data.py",
        "research/traffic_teacher.cpp",
        "simulator/simulator.py",
        "request_generator/generator.py",
    ]
    manifest = dict(
        duration_s=args.duration, horizon_s=args.horizon, stride=args.stride,
        scenarios=results,
        source_sha256={
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
            for p in provenance_files
        },
        executable_sha256={
            name: hashlib.sha256(executable(name).read_bytes()).hexdigest()
            for name in ("traffic_teacher", "elevator_allocator")
        },
    )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
