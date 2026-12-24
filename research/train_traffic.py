"""Train a traffic-aware residual policy selector and export shared C++ weights."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from research.train import FEATURES as ORIGINAL_FEATURES, matrix, vector, predict
from shared.common import ROOT

FEATURES = ORIGINAL_FEATURES + [
    "arrival_rate_times_cycle",
    "arrival_rate_times_cycle_per_capacity",
    "mean_wait_relative_to_limit",
    "overdue_wait_fraction",
    "heuristic_prefers_insertion",
]
ARCHITECTURE = (len(FEATURES), 24, 12, 1)
# Values over 1 represent the unchanged heuristic as an explicit fallback.
THRESHOLDS = np.r_[np.arange(0.40, 0.951, 0.025), 1.01]


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_datasets(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    groups = {}
    split_seeds = {}
    for scenario in manifest["scenarios"]:
        path = directory / scenario["dataset"]
        if file_hash(path) != scenario["dataset_sha256"]:
            raise ValueError(f"Dataset no longer matches manifest: {path}")
        rows = np.loadtxt(path, delimiter=",", ndmin=2)
        if rows.shape != (scenario["samples"], len(FEATURES) + 3):
            raise ValueError(f"Invalid training rows: {path}")
        if not np.isfinite(rows).all() or np.any(rows[:, -3:] < 0):
            raise ValueError(f"Invalid costs or features: {path}")
        split = scenario["split"]
        groups.setdefault(split, []).append(rows)
        split_seeds.setdefault(split, set()).add(scenario["seed"])
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        if split_seeds[a] & split_seeds[b]:
            raise ValueError("A seed is present in more than one split")
    return {name: np.concatenate(rows) for name, rows in groups.items()}, manifest


def unpack(rows):
    return rows[:, :len(FEATURES)].astype(np.float32), rows[:, -3:-1]


def initialize(rng):
    params = []
    for n_in, n_out in zip(ARCHITECTURE, ARCHITECTURE[1:]):
        params.append(
            rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)).astype(np.float32)
        )
        params.append(np.zeros(n_out, dtype=np.float32))
    return params


def chosen_cost(costs, override):
    return costs[np.arange(len(costs)), override.astype(int)]


def validation_choice(data, params):
    x, costs = unpack(data)
    _, _, probability = predict(x, params)
    options = [
        (chosen_cost(costs, probability >= t).sum(), -t)
        for t in THRESHOLDS
    ]
    cost, neg_threshold = min(options)
    return float(cost), float(-neg_threshold)


def evaluate(rows, params, threshold):
    x, costs = unpack(rows)
    _, _, probability = predict(x, params)
    override = probability >= threshold
    optimal = costs.min(axis=1)
    selected = chosen_cost(costs, override)
    preferred = costs[:, 1] < costs[:, 0] - 1e-7
    non_tied = np.abs(costs[:, 1] - costs[:, 0]) > 1e-7
    denom = max(1, optimal.sum())
    baseline_cost = max(1, costs[:, 0].sum())
    return dict(
        samples=len(rows),
        non_tied_samples=int(non_tied.sum()),
        teacher_prefers_override_rate=float(preferred.mean()),
        model_override_rate=float(override.mean()),
        accuracy_non_tied=float((override[non_tied] == preferred[non_tied]).mean())
        if non_tied.any() else None,
        excess_cost_percent=float(100 * (selected.sum() - optimal.sum()) / denom),
        heuristic_excess_cost_percent=float(100 * (costs[:, 0].sum() - optimal.sum()) / denom),
        always_override_excess_cost_percent=float(100 * (costs[:, 1].sum() - optimal.sum()) / denom),
        improvement_vs_heuristic_percent=float(100 * (baseline_cost - selected.sum()) / baseline_cost),
        samples_with_future_arrivals=int((rows[:, -1] > 0).sum()),
        mean_future_arrivals=float(rows[:, -1].mean()),
    )


def fit(train_rows, validation_rows, seed, epochs):
    rng = np.random.default_rng(seed)
    inputs, costs = unpack(train_rows)
    advantage = costs[:, 0] - costs[:, 1]
    labels = (advantage > 1e-7).astype(np.float32)
    gaps = np.abs(advantage)
    nonzero = gaps[gaps > 1e-7]
    scale = max(1.0, float(np.median(nonzero))) if len(nonzero) else 1
    # A mistake with a large cost difference matters more than a near-tie.
    weights = (0.05 + np.minimum(10, gaps / scale)).astype(np.float32)

    params = initialize(rng)
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    best = None
    best_threshold = 1.01
    best_cost = float("inf")
    best_epoch = 0
    step = 0
    for epoch in range(1, epochs + 1):
        order = rng.permutation(len(inputs))
        for start in range(0, len(inputs), 64):
            index = order[start:start + 64]
            x, y, weight = inputs[index], labels[index], weights[index]
            h1, h2, probability = predict(x, params)
            d3 = (((probability - y) * weight) / weight.sum())[:, None]
            d2 = (d3 @ params[4].T) * (h2 > 0)
            d1 = (d2 @ params[2].T) * (h1 > 0)
            gradients = [
                x.T @ d1, d1.sum(axis=0),
                h1.T @ d2, d2.sum(axis=0),
                h2.T @ d3, d3.sum(axis=0),
            ]
            step += 1
            for i, gradient in enumerate(gradients):
                m[i] = 0.9 * m[i] + 0.1 * gradient
                v[i] = 0.999 * v[i] + 0.001 * gradient**2
                corrected_m = m[i] / (1 - 0.9**step)
                corrected_v = v[i] / (1 - 0.999**step)
                params[i] -= 0.002 * corrected_m / (np.sqrt(corrected_v) + 1e-8)

        cost, threshold = validation_choice(validation_rows, params)
        if cost < best_cost:
            best_cost = cost
            best_epoch = epoch
            best_threshold = threshold
            best = [p.copy() for p in params]
    return best, best_epoch, best_threshold


def export(params, threshold, path):
    w1, b1, w2, b2, w3, b3 = params
    header = """// Generated by research/train_traffic.py. Do not edit weights manually.
#pragma once
#include "traffic_features.h"

namespace traffic_model {
static_assert(traffic::feature_count == 17, "Retrain after changing features");
"""
    header += matrix("w1", w1.T) + vector("b1", b1)
    header += matrix("w2", w2.T) + vector("b2", b2)
    header += vector("w3", w3.ravel()) + vector("b3", b3)
    header += f"constexpr float threshold = {threshold:.9e}f;\n"
    header += """
inline float override_probability(const traffic::Features& inputs) {
    float h1[24] = {};
    float h2[12] = {};
    for (size_t i = 0; i < 24; ++i) {
        float activation = b1[i];
        for (size_t j = 0; j < inputs.size(); ++j)
            activation += w1[i][j] * inputs[j];
        h1[i] = std::max(0.0f, activation);
    }
    for (size_t i = 0; i < 12; ++i) {
        float activation = b2[i];
        for (size_t j = 0; j < 24; ++j)
            activation += w2[i][j] * h1[j];
        h2[i] = std::max(0.0f, activation);
    }
    float logit = b3[0];
    for (size_t i = 0; i < 12; ++i) logit += w3[i] * h2[i];
    return 1.0f / (1.0f + std::exp(-std::max(-40.0f, std::min(40.0f, logit))));
}

inline bool override_heuristic(const traffic::Features& inputs) {
    return override_probability(inputs) >= threshold;
}
} // namespace traffic_model
"""
    path.write_text(header, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "research" / "traffic_data")
    parser.add_argument("--seed", type=int, default=2028)
    parser.add_argument("--epochs", type=int, default=120)
    args = parser.parse_args()
    if args.epochs < 1 or args.seed < 0:
        parser.error("Epochs must be positive and seed nonnegative")

    data, manifest = load_datasets(args.data)
    params, epoch, threshold = fit(data["train"], data["validation"], args.seed, args.epochs)
    model = ROOT / "allocation_algorithm" / "native" / "traffic_model.h"
    export(params, threshold, model)
    report = dict(
        method="supervised residual policy selection from simulator decision traces",
        architecture=list(ARCHITECTURE),
        parameters=sum(int(p.size) for p in params),
        inputs=FEATURES,
        selected_epoch=epoch,
        epochs=args.epochs,
        optimizer_seed=args.seed,
        numpy_version=np.__version__,
        override_threshold=threshold,
        model_sha256=file_hash(model),
        training_script_sha256=file_hash(Path(__file__)),
        data_manifest=manifest,
        training=evaluate(data["train"], params, threshold),
        validation=evaluate(data["validation"], params, threshold),
        test=evaluate(data["test"], params, threshold),
        test_by_building={},
    )
    for building in sorted({s["building"] for s in manifest["scenarios"] if s["split"] == "test"}):
        subset = np.concatenate([
            np.loadtxt(args.data / s["dataset"], delimiter=",", ndmin=2)
            for s in manifest["scenarios"]
            if s["split"] == "test" and s["building"] == building
        ])
        report["test_by_building"][building] = evaluate(subset, params, threshold)
    report_path = ROOT / "research" / "traffic_training_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "parameters", "selected_epoch", "override_threshold", "training", "validation", "test",
        "test_by_building",
    )}, indent=2))
    print("Rebuild the native allocator and reflash the ESP32 before using the new weights.")


if __name__ == "__main__":
    main()
