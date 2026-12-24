"""Run the actual simulator with a local pipe instead of loopback TCP.

The research runner is deliberately separate from the normal CLI. It uses
the same Simulator, C++ allocator, request generator and fixed time step.
The direct pipe reduces the overhead of large offline experiment batches.
"""
import os
from pathlib import Path
import subprocess

from allocation_algorithm.allocator_server import NativeAllocator, encode, read_jobs
from request_generator.generator import RequestGenerator
from shared.common import ROOT
from simulator.interfaces import RemoteAllocator
from simulator.simulator import Simulator


def executable(name):
    if os.name == "nt":
        name += ".exe"
    build = ROOT / "allocation_algorithm" / "native" / "build"
    for directory in (build, build / "Release"):
        path = directory / name
        if path.is_file():
            return path
    raise FileNotFoundError(f"Build the native {name} executable first.")


class PipeAllocator(RemoteAllocator):
    """Reuse the transport adapter without starting a second TCP server."""

    def __init__(self, config, algorithm, trace=None):
        args = [str(executable("elevator_allocator"))]
        if trace is not None:
            args += ["--trace", str(trace.resolve())]
        self.process = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, encoding="utf-8",
        )
        self.native = NativeAllocator(self.process, algorithm)
        self.client = self
        self.simulator = None
        self.spec = {car["id"]: car for car in config["building"]["elevators"]}
        try:
            self.call("config", config)
        except BaseException:
            self.close()
            raise

    def call(self, op, data=None):
        return self.native.handle(op, data)

    def plan(self, elevator_id):
        # The timestamp is only for trace sampling; the allocator derives
        # features from the same observed clock as the normal transport.
        tokens = self.native.call("plan", encode(elevator_id), self.simulator.t)
        return [
            [int(next(tokens)), read_jobs(tokens), read_jobs(tokens)]
            for _ in range(int(next(tokens)))
        ]

    def close(self):
        if self.process.stdin is not None and not self.process.stdin.closed:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()


def run_simulation(config, folder, algorithm, rate, duration, trace=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    allocator = PipeAllocator(
        config, algorithm, folder / "decision_trace.txt" if trace else None,
    )
    generator = None
    simulator = None
    try:
        generator = RequestGenerator(config, folder / "requests.csv", rate)
        simulator = Simulator(
            config, folder, rate, algorithm=algorithm, generator=generator,
            optimize_esp32=True, allocator=allocator,
        )
        allocator.simulator = simulator
        while simulator.t < duration:
            simulator.step()
        simulator.stop()
        # A time limit is a failure condition, not a completed benchmark.
        while not simulator.done and simulator.t < duration + 36000:
            simulator.step()
        if not simulator.done:
            raise RuntimeError(f"{algorithm} did not drain all passengers")
        return folder / "benchmark.json"
    finally:
        if generator is not None and generator.active:
            generator.stop()
        if simulator is not None and not simulator.done:
            simulator.close_diagnostics()
        allocator.close()
