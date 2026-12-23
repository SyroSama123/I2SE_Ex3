"""Train a small offline policy selector; export C++ weights for PC and ESP32."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess

import numpy as np


ROOT = Path(__file__).resolve().parent.parent
NATIVE = ROOT / "allocation_algorithm" / "native"
FEATURES = [
    "waiting_to_capacity", "onboard_fraction", "waiting_count",
    "pickup_at_current_floor", "direction_agreement", "mean_pickup_distance",
    "mean_trip_distance", "oldest_source_cluster", "oldest_wait",
    "mean_dropoff_distance", "travel_to_door_ratio", "capacity",
]


def teacher_executable():
    name = "generate_training_data" + (".exe" if os.name == "nt" else "")
    for path in (NATIVE / "build" / name, NATIVE / "build" / "Release" / name):
        if path.is_file():
            return path
    raise SystemExit("Build the generate_training_data CMake target first.")


def dataset(executable, seed, count):
    source = subprocess.check_output([str(executable), str(seed), str(count)])
    table = np.loadtxt(io.BytesIO(source), delimiter=",", ndmin=2)
    if table.shape != (count, len(FEATURES) + 2) or not np.isfinite(table).all():
        raise ValueError("Invalid teacher output")
    inputs = table[:, :-2].astype(np.float32)
    costs = table[:, -2:]
    labels = (costs[:, 0] <= costs[:, 1]).astype(np.float32)
    # Emphasize cases where choosing the wrong policy costs more.
    weights = 0.25 + 3 * np.abs(costs[:, 0] - costs[:, 1]) / np.maximum(
        1, costs.max(axis=1)
    )
    return inputs, costs, labels, weights.astype(np.float32)


def initialize(rng):
    sizes = (len(FEATURES), 16, 8, 1)
    params = []
    for n_in, n_out in zip(sizes, sizes[1:]):
        params.append(
            rng.normal(0, np.sqrt(2 / n_in), (n_in, n_out)).astype(np.float32)
        )
        params.append(np.zeros(n_out, dtype=np.float32))
    return params


def predict(inputs, params):
    w1, b1, w2, b2, w3, b3 = params
    h1 = np.maximum(0, inputs @ w1 + b1)
    h2 = np.maximum(0, h1 @ w2 + b2)
    logits = (h2 @ w3 + b3).ravel()
    probabilities = 1 / (1 + np.exp(-np.clip(logits, -40, 40)))
    return h1, h2, probabilities


def evaluate(data, params):
    inputs, costs, labels, _ = data
    _, _, probabilities = predict(inputs, params)
    insertion = probabilities >= 0.5
    selected = costs[np.arange(len(costs)), np.where(insertion, 0, 1)]
    optimal = costs.min(axis=1)
    non_tied = np.abs(costs[:, 0] - costs[:, 1]) > 1e-7
    denom = max(1, optimal.sum())
    return {
        "samples": len(costs),
        "non_tied_samples": int(non_tied.sum()),
        "accuracy_non_tied": (
            float(np.mean(insertion[non_tied] == labels[non_tied]))
            if non_tied.any() else None
        ),
        "insertion_selection_rate": float(insertion.mean()),
        "excess_cost_percent": float(100 * (selected.sum() - optimal.sum()) / denom),
        "always_insertion_excess_cost_percent": float(
            100 * (costs[:, 0].sum() - optimal.sum()) / denom
        ),
        "always_look_excess_cost_percent": float(
            100 * (costs[:, 1].sum() - optimal.sum()) / denom
        ),
    }


def train(data, validation, seed, epochs):
    rng = np.random.default_rng(seed)
    inputs, _, labels, weights = data
    params = initialize(rng)
    first_moment = [np.zeros_like(p) for p in params]
    second_moment = [np.zeros_like(p) for p in params]
    step = 0
    best = None
    best_cost = float("inf")
    best_epoch = 0
    for epoch in range(epochs):
        order = rng.permutation(len(inputs))
        for start in range(0, len(inputs), 64):
            indices = order[start:start + 64]
            x, y, weight = inputs[indices], labels[indices], weights[indices]
            h1, h2, p = predict(x, params)
            # Gradient of weighted binary cross-entropy with sigmoid output.
            d3 = (((p - y) * weight) / weight.sum())[:, None]
            d2 = (d3 @ params[4].T) * (h2 > 0)
            d1 = (d2 @ params[2].T) * (h1 > 0)
            gradients = [
                x.T @ d1, d1.sum(axis=0),
                h1.T @ d2, d2.sum(axis=0),
                h2.T @ d3, d3.sum(axis=0),
            ]
            step += 1
            for i, gradient in enumerate(gradients):
                first_moment[i] = 0.9 * first_moment[i] + 0.1 * gradient
                second_moment[i] = 0.999 * second_moment[i] + 0.001 * gradient**2
                m = first_moment[i] / (1 - 0.9**step)
                v = second_moment[i] / (1 - 0.999**step)
                params[i] -= 0.003 * m / (np.sqrt(v) + 1e-8)

        score = evaluate(validation, params)["excess_cost_percent"]
        if score < best_cost:
            best_cost, best_epoch = score, epoch + 1
            best = [p.copy() for p in params]
    return best, best_epoch


def numbers(values):
    # Scientific notation avoids invalid C++ literals like "0f".
    return ", ".join(f"{float(v):.9e}f" for v in values)


def matrix(name, values):
    rows, cols = values.shape
    body = ",\n".join("    {" + numbers(row) + "}" for row in values)
    return f"constexpr float {name}[{rows}][{cols}] = {{\n{body}\n}};\n"


def vector(name, values):
    return f"constexpr float {name}[{len(values)}] = {{{numbers(values)}}};\n"


def export(params, path):
    w1, b1, w2, b2, w3, b3 = params
    header = """// Generated by research/train.py. Do not edit weights manually.
#pragma once
#include "hybrid.h"

namespace learned_model {
static_assert(hybrid::feature_count == 12, "Retrain after changing features");
"""
    header += matrix("w1", w1.T) + vector("b1", b1)
    header += matrix("w2", w2.T) + vector("b2", b2)
    header += vector("w3", w3.ravel()) + vector("b3", b3)
    header += """
inline float insertion_probability(const hybrid::Features& inputs) {
    float h1[16] = {};
    float h2[8] = {};
    for (size_t i = 0; i < 16; ++i) {
        float activation = b1[i];
        for (size_t j = 0; j < inputs.size(); ++j)
            activation += w1[i][j] * inputs[j];
        h1[i] = std::max(0.0f, activation);
    }
    for (size_t i = 0; i < 8; ++i) {
        float activation = b2[i];
        for (size_t j = 0; j < 16; ++j)
            activation += w2[i][j] * h1[j];
        h2[i] = std::max(0.0f, activation);
    }
    float logit = b3[0];
    for (size_t i = 0; i < 8; ++i) logit += w3[i] * h2[i];
    return 1.0f / (1.0f + std::exp(-std::max(-40.0f, std::min(40.0f, logit))));
}
} // namespace learned_model
"""
    path.write_text(header, encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--train-samples", type=int, default=6000)
    parser.add_argument("--validation-samples", type=int, default=1500)
    parser.add_argument("--test-samples", type=int, default=1500)
    parser.add_argument("--epochs", type=int, default=100)
    args = parser.parse_args()
    if min(args.train_samples, args.validation_samples, args.test_samples, args.epochs) <= 0:
        parser.error("Sample counts and epochs must be positive.")
    if not 0 <= args.seed <= 2**32 - 4:
        parser.error("Seed must be between 0 and 2^32 - 4.")
    executable = teacher_executable()
    train_data = dataset(executable, args.seed, args.train_samples)
    validation = dataset(executable, args.seed + 1, args.validation_samples)
    test_data = dataset(executable, args.seed + 2, args.test_samples)
    params, best_epoch = train(train_data, validation, args.seed, args.epochs)
    model = NATIVE / "learned_model.h"
    export(params, model)
    report = {
        "method": "supervised policy selection from deterministic snapshot rollouts",
        "architecture": [12, 16, 8, 1],
        "parameters": sum(int(p.size) for p in params),
        "inputs": FEATURES,
        "seed": args.seed,
        "validation_seed": args.seed + 1,
        "test_seed": args.seed + 2,
        "epochs": args.epochs,
        "selected_epoch": best_epoch,
        "numpy_version": np.__version__,
        "teacher_source_sha256": digest(ROOT / "research/generate_training_data.cpp"),
        "scheduler_source_sha256": digest(NATIVE / "hybrid.h"),
        "model_sha256": digest(model),
        "training": evaluate(train_data, params),
        "validation": evaluate(validation, params),
        "test": evaluate(test_data, params),
    }
    path = ROOT / "research" / "training_report.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("Rebuild the native allocator and ESP32 firmware to use these weights.")


if __name__ == "__main__":
    main()
