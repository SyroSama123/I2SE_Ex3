"""Integration tests for strategy switching, service zones, and capacity."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from shared.common import ROOT, floors
from simulator.parallel import Comparison


MODES = [
    "alg_hybrid_insertion",
    "alg_hybrid_look",
    "alg_adaptive",
    "alg_nn_adaptive",
    "alg_nn_traffic",
    "alg_soft_age_adaptive",
    "alg_soft_age_look",
]


class HybridTest(unittest.TestCase):
    def config(self):
        config = json.loads((ROOT / "config/config.json").read_text())
        config["seed"] = 2029
        building = config["building"]
        building["floors"] = [-2, 0, 3, 5, 10, 12]
        car1, car2 = building["elevators"]
        car1.update(floors=[-2, 0, 3], initial_floor=-2, max_persons=1)
        car2.update(floors=[0, 5, 10, 12], initial_floor=12, max_weight_kg=150)
        return config

    def run_comparison(self, config, folder, names, optimized):
        comparison = Comparison(
            config, folder, names, 0.25, "127.0.0.1", None,
            optimize_esp32=optimized,
        )
        try:
            while comparison.time < 90:
                comparison.step()
            comparison.stop()
            while not comparison.done and comparison.time < 2500:
                comparison.step()
            self.assertTrue(comparison.done, "Passengers failed to drain")
        finally:
            comparison.close()

    def read_rows(self, path):
        with path.open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    def check_events(self, config, root, mode):
        requests = self.read_rows(root / "requests.csv")
        events = self.read_rows(root / mode / "output.csv")
        ids = [request["request_id"] for request in requests]
        for event in ("ASSIGN", "PICKUP", "DROPOFF"):
            self.assertCountEqual(
                [row["request_id"] for row in events if row["event"] == event], ids
            )

        cars = {
            car["id"]: car for car in config["building"]["elevators"]
        }
        load = dict.fromkeys(cars, 0)
        assigned = {}
        for row in events:
            rid, car, event = row["request_id"], row["elevator_id"], row["event"]
            self.assertIn(int(row["src"]), floors(cars[car]["floors"]))
            self.assertIn(int(row["dst"]), floors(cars[car]["floors"]))
            if event == "ASSIGN":
                assigned[rid] = (car, float(row["time_s"]))
            else:
                self.assertEqual(assigned[rid][0], car)
                self.assertGreaterEqual(float(row["time_s"]), assigned[rid][1])
                self.assertEqual(row["floor"], row["src" if event == "PICKUP" else "dst"])
                load[car] += 1 if event == "PICKUP" else -1
                limit = min(cars[car]["max_persons"], int(cars[car]["max_weight_kg"] // 75))
                self.assertGreaterEqual(load[car], 0)
                self.assertLessEqual(load[car], limit)
        self.assertEqual(load, dict.fromkeys(cars, 0))

        stats = json.loads((root / mode / "policy_stats.json").read_text())
        self.assertEqual(set(stats), set(cars))
        self.assertGreater(sum(v["insertion"] + v["look"] for v in stats.values()), 0)
        if mode == "alg_nn_traffic":
            for counts in stats.values():
                self.assertGreaterEqual(counts["overrides"], 0)
                self.assertLessEqual(counts["overrides"], counts["insertion"] + counts["look"])
        if mode.startswith("alg_soft_age_"):
            for counts in stats.values():
                self.assertGreaterEqual(counts["soft_age_switches"], 0)
                self.assertLessEqual(counts["soft_age_switches"], counts["soft_age_comparisons"])
                self.assertLessEqual(counts["soft_age_comparisons"], counts["look"])
        if mode == "alg_hybrid_insertion":
            self.assertEqual(sum(v["look"] for v in stats.values()), 0)
        if mode == "alg_hybrid_look":
            self.assertEqual(sum(v["insertion"] for v in stats.values()), 0)

    def test_sparse_service_zones_and_policy_switching(self):
        config = self.config()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_comparison(config, root, MODES, False)
            for mode in MODES:
                self.check_events(config, root, mode)
            report = json.loads((root / "benchmark.json").read_text())
            self.assertEqual(set(report["algorithms"]), set(MODES))

    def test_optimized_transport_equivalence(self):
        config = self.config()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "normal", root / "optimized"
            a.mkdir()
            b.mkdir()
            modes = ["alg_adaptive", "alg_nn_adaptive", "alg_nn_traffic"]
            self.run_comparison(config, a, modes, False)
            self.run_comparison(config, b, modes, True)
            for mode in modes:
                for name in ("requests.csv", "output.csv", "benchmark.json", "policy_stats.json"):
                    self.assertEqual(
                        (a / mode / name).read_bytes(), (b / mode / name).read_bytes()
                    )
