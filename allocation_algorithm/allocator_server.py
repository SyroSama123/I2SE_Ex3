"""TCP/JSON transport adapter. All allocation decisions execute in C++."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess

from allocation_algorithm.discovery import available_algorithms
from shared.common import validate, floors
from shared.transport import serve


def encode(value):
    return value.encode("utf-8").hex()


def decode(value):
    return bytes.fromhex(value).decode("utf-8")


def read_jobs(tokens):
    return [
        dict(
            request_id=decode(next(tokens)),
            time_s=float(next(tokens)),
            src=int(next(tokens)),
            dst=int(next(tokens)),
        )
        for _ in range(int(next(tokens)))
    ]


class NativeAllocator:
    def __init__(self, process, algorithm):
        self.process = process
        self.algorithm = algorithm

    def call(self, op, *args):
        arguments = [
            json.dumps(arg, ensure_ascii=False) if isinstance(arg, str) else str(arg)
            for arg in args
        ]
        self.process.stdin.write(" ".join([op, *arguments]) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline().strip()
        if not line.startswith("ok"):
            raise RuntimeError(line or "Native allocator disconnected")
        return iter(shlex.split(line)[1:])

    def configure(self, config):
        validate("SimulationConfig", config)
        self.call("select", self.algorithm)
        self.call("reset")
        for car in config["building"]["elevators"]:
            served = floors(car["floors"])
            capacity = min(car["max_persons"], max(1, int(car["max_weight_kg"] // 75)))
            self.call(
                "add", encode(car["id"]), car["initial_floor"], capacity,
                car["max_speed_floors_per_s"], car["acceleration_floors_per_s2"],
                car["door_open_s"] + car["door_close_s"],
                car["boarding_time_s"]["mean"], len(served), *served, car["door_open_s"],
            )

    def handle(self, op, data):
        if op == "config":
            self.configure(data)
        elif op == "algorithm":
            return self.algorithm
        elif op == "dynamic_boarding":
            return next(self.call(op)) == "1"
        elif op == "policy_stats":
            tokens = self.call(op)
            counts = {}
            for _ in range(int(next(tokens))):
                elevator_id = decode(next(tokens))
                counts[elevator_id] = dict(insertion=int(next(tokens)), look=int(next(tokens)))
                if self.algorithm == "alg_nn_traffic":
                    counts[elevator_id]["overrides"] = int(next(tokens))
                if self.algorithm in ("alg_age_adaptive", "alg_age_look"):
                    counts[elevator_id]["priority"] = int(next(tokens))
                if self.algorithm in ("alg_soft_age_adaptive", "alg_soft_age_look"):
                    counts[elevator_id]["soft_age_comparisons"] = int(next(tokens))
                    counts[elevator_id]["soft_age_switches"] = int(next(tokens))
            return counts
        elif op == "request":
            validate("Request", data)
            tokens = self.call(
                op, encode(data["request_id"]), data["time_s"], data["src"], data["dst"]
            )
            return dict(request_id=data["request_id"], elevator_id=decode(next(tokens)))
        elif op == "state":
            self.call(op, encode(data["elevator_id"]), data["floor"], len(data["queue"]))
        elif op == "complete":
            self.call(
                op, encode(data["elevator_id"]),
                *[encode(request["request_id"]) for request in data["requests"]],
            )
        elif op == "plan":
            tokens = self.call(op, encode(data))
            return [
                [int(next(tokens)), read_jobs(tokens), read_jobs(tokens)]
                for _ in range(int(next(tokens)))
            ]
        elif op == "boarding":
            tokens = self.call(op, encode(data["elevator_id"]), data["floor"], data["time_s"])
            return [read_jobs(tokens), read_jobs(tokens)]
        else:
            raise ValueError("Unknown operation")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--algorithm", choices=available_algorithms(), default="alg_1")
    args = parser.parse_args()

    root = Path(__file__).parent / "native"
    name = "elevator_allocator" + (".exe" if os.name == "nt" else "")
    executable = next(
        (path for path in [root / "build" / name, root / "build" / "Release" / name]
         if path.exists()), None
    )
    if executable is None:
        raise SystemExit(
            "Build native allocator first:\n"
            "cmake -S allocation_algorithm/native -B allocation_algorithm/native/build\n"
            "cmake --build allocation_algorithm/native/build --config Release"
        )

    with subprocess.Popen(
        [str(executable)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        text=True, encoding="utf-8"
    ) as process:
        allocator = NativeAllocator(process, args.algorithm)
        try:
            serve(allocator.handle, args.port)
        finally:
            process.stdin.close()


if __name__ == "__main__":
    main()
