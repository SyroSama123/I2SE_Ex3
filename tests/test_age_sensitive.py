"""Deterministic native-allocator checks; no simulator benchmarks."""
from contextlib import contextmanager
import json
import subprocess
import unittest

from allocation_algorithm.allocator_server import NativeAllocator
from allocation_algorithm.discovery import available_algorithms
from research.simulation_runner import executable
from shared.common import ROOT


MODES = ("alg_age_adaptive", "alg_age_look")


class AgeSensitiveTest(unittest.TestCase):
    def config(self, capacity=2):
        config = json.loads((ROOT / "config/config.json").read_text())
        building = config["building"]
        served = [-3, 0, 4, 9, 15]
        building["floors"] = served
        car = building["elevators"][0]
        car.update(
            id="E1", floors=served, initial_floor=0,
            max_persons=capacity, max_weight_kg=75 * capacity,
            max_speed_floors_per_s=2.0, acceleration_floors_per_s2=1.0,
        )
        building["elevators"] = [car]
        return config

    @contextmanager
    def allocator(self, mode, capacity=2, config=None):
        process = subprocess.Popen(
            [str(executable("elevator_allocator"))],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, encoding="utf-8",
        )
        allocator = NativeAllocator(process, mode)
        try:
            allocator.handle("config", config or self.config(capacity))
            self.assertTrue(allocator.handle("dynamic_boarding", None))
            yield allocator
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.stdout.close()

    def request(self, allocator, name, timestamp, source, destination):
        result = allocator.handle("request", dict(
            request_id=name, time_s=timestamp, src=source, dst=destination,
        ))
        return result["elevator_id"]

    def plan(self, allocator, car="E1"):
        stops = allocator.handle("plan", car)
        self.assertEqual(len(stops), 1)
        return stops[0][0]

    def board(self, allocator, floor, timestamp, car="E1"):
        result = allocator.handle("boarding", dict(
            elevator_id=car, floor=floor, time_s=timestamp,
        ))
        # Convey the settled floor to the allocator, as the simulator does.
        allocator.handle("state", dict(elevator_id=car, floor=floor, queue=[]))
        return [[job["request_id"] for job in event] for event in result]

    def stats(self, allocator, car="E1"):
        return allocator.handle("policy_stats", None)[car]

    def test_registered_and_light_traffic_matches_base(self):
        for mode, base_mode in zip(MODES, ("alg_adaptive", "alg_hybrid_look")):
            with self.subTest(mode=mode):
                self.assertIn(mode, available_algorithms())
                with self.allocator(mode) as aged, self.allocator(base_mode) as base:
                    for allocator in (aged, base):
                        self.request(allocator, "A", 0, 0, 4)
                    self.assertEqual(self.plan(aged), self.plan(base))
                    self.assertEqual(self.board(aged, 0, 2), self.board(base, 0, 2))
                    self.assertEqual(self.plan(aged), self.plan(base))
                    self.assertEqual(self.board(aged, 4, 10), self.board(base, 4, 10))
                    self.assertEqual(self.stats(aged)["priority"], 0)
                    self.assertEqual(aged.handle("plan", "E1"), [])

    def test_overdue_pickup_groups_riders_and_reserves_capacity(self):
        for mode in MODES:
            with self.subTest(mode=mode), self.allocator(mode) as allocator:
                self.request(allocator, "old", 0, 4, 15)
                self.request(allocator, "companion", 1, 4, 9)
                self.request(allocator, "opposite", 2, 4, -3)
                self.request(allocator, "new", 500, 0, 9)
                self.assertEqual(self.plan(allocator), 4)
                self.request(allocator, "late", 501, 4, 15)
                self.assertEqual(self.board(allocator, 4, 505), [[], ["old", "companion"]])
                # The older onboard request is protected; drop a companion
                # along its direct path without admitting more riders.
                self.assertEqual(self.plan(allocator), 9)
                self.assertEqual(self.board(allocator, 9, 515), [["companion"], []])
                self.assertEqual(self.plan(allocator), 15)
                self.assertEqual(self.board(allocator, 15, 525), [["old"], []])
                self.assertEqual(self.stats(allocator)["priority"], 3)
                # The previously unserved opposite-direction request now
                # has priority.
                self.assertEqual(self.plan(allocator), 4)
                self.assertEqual(self.board(allocator, 4, 540), [[], ["opposite"]])
                self.assertEqual(self.plan(allocator), -3)
                self.assertEqual(self.board(allocator, -3, 550), [["opposite"], []])

    def test_full_car_frees_capacity_before_overdue_pickup(self):
        with self.allocator("alg_age_look", capacity=1) as allocator:
            self.request(allocator, "old_waiting", 0, -3, 4)
            self.request(allocator, "onboard", 1, 0, 9)
            self.assertEqual(self.plan(allocator), 0)
            self.assertEqual(self.board(allocator, 0, 2), [[], ["onboard"]])
            self.request(allocator, "new", 500, 0, 15)
            # The oldest waiting request lies below the current floor, but
            # the car is full and its only onboard destination is above it.
            self.assertEqual(self.plan(allocator), 9)
            self.assertEqual(self.board(allocator, 9, 510), [["onboard"], []])
            self.assertEqual(self.plan(allocator), -3)
            self.assertEqual(self.board(allocator, -3, 525), [[], ["old_waiting"]])
            self.assertEqual(self.plan(allocator), 4)
            self.assertEqual(self.board(allocator, 4, 535), [["old_waiting"], []])

    def test_assignment_respects_sparse_service_zones_and_weight_limit(self):
        config = self.config(capacity=3)
        building = config["building"]
        first = building["elevators"][0]
        first.update(floors=[-3, 0, 4], max_weight_kg=75)
        second = dict(first, id="E2", floors=[0, 9, 15], initial_floor=15)
        building["elevators"].append(second)
        for mode in MODES:
            with self.subTest(mode=mode), self.allocator(mode, config=config) as allocator:
                self.assertEqual(self.request(allocator, "low", 0, 0, -3), "E1")
                self.assertEqual(self.request(allocator, "high", 1, 9, 15), "E2")
                self.assertEqual(self.request(allocator, "later", 500, 0, 4), "E1")
                self.assertEqual(self.plan(allocator, "E1"), 0)
                self.assertEqual(self.board(allocator, 0, 501, "E1"), [[], ["low"]])
                self.assertEqual(self.plan(allocator, "E1"), -3)
                self.assertEqual(self.board(allocator, -3, 511, "E1"), [["low"], []])
                self.assertEqual(self.plan(allocator, "E2"), 9)
                self.assertEqual(self.board(allocator, 9, 515, "E2"), [[], ["high"]])

    def test_threshold_scales_with_travel_time(self):
        # For a small fast car, 150 seconds exceeds the fixed minimum age.
        # For a tall slow car, three estimated cycles exceed that age.
        for slow in (False, True):
            config = self.config()
            car = config["building"]["elevators"][0]
            if slow:
                car["max_speed_floors_per_s"] = 0.2
                car["acceleration_floors_per_s2"] = 0.1
            with self.subTest(slow=slow), self.allocator(
                "alg_age_look", config=config
            ) as allocator:
                self.request(allocator, "old", 0, 4, 15)
                self.request(allocator, "new", 150, 0, 9)
                self.plan(allocator)
                self.assertEqual(self.stats(allocator)["priority"], 0 if slow else 1)


if __name__ == "__main__":
    unittest.main()
