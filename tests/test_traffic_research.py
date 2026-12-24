"""Test the trace collector, teacher, and PC inference integration."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from research.simulation_runner import executable, run_simulation
from shared.common import ROOT
from simulator.parallel import Comparison


class TrafficResearchTest(unittest.TestCase):
    def test_direct_pipe_matches_standard_simulator(self):
        config = json.loads((ROOT / "config/config.json").read_text())
        config["seed"] = 74
        mode = "alg_nn_traffic"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            normal, direct = root / "normal", root / "direct"
            normal.mkdir()
            comparison = Comparison(
                config, normal, [mode], 0.18, "127.0.0.1", None,
                optimize_esp32=True,
            )
            try:
                while comparison.time < 60:
                    comparison.step()
                comparison.stop()
                while not comparison.done and comparison.time < 2500:
                    comparison.step()
                self.assertTrue(comparison.done)
            finally:
                comparison.close()
            run_simulation(config, direct, mode, 0.18, 60, trace=True)
            for name in ("requests.csv", "output.csv", "benchmark.json", "policy_stats.json"):
                self.assertEqual((normal / name).read_bytes(), (direct / name).read_bytes())
            trace = (direct / "decision_trace.txt").read_text()
            self.assertTrue(any(line.startswith("S ") for line in trace.splitlines()))
            self.assertTrue(any(line.startswith("A ") for line in trace.splitlines()))

    def teacher(self, trace):
        try:
            binary = executable("traffic_teacher")
        except FileNotFoundError:
            self.skipTest("Optional traffic_teacher executable is not built")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "trace.txt")
            path.write_text(trace)
            row = subprocess.check_output(
                [str(binary), str(path), "300", "120", "1"], text=True
            )
            return list(map(float, row.strip().split(",")))

    def test_teacher_includes_future_arrivals(self):
        # One waiting party, one car, two served floors. Future request
        # arrives while the doors open. LOOK can board the newcomer; the
        # insertion stop only admits the already planned pickup.
        trace = (
            'A E j1 0 0 1\n'
            'S E 0 0 0 2 1 1 2 1 1 1 1 0 2 0 1 1 j1 0 0 1 0\n'
        )
        closed = self.teacher(trace)
        open_stream = self.teacher(trace + 'A E j2 0.5 0 1\n')
        self.assertEqual(len(closed), 20)
        self.assertEqual(closed[-1], 0)
        self.assertAlmostEqual(closed[-3], 6.5)
        self.assertAlmostEqual(closed[-2], 6.5)
        self.assertEqual(open_stream[-1], 1)
        self.assertGreater(open_stream[-3], open_stream[-2])

    def test_teacher_penalizes_overdue_wait(self):
        trace = (
            'A E j1 0 0 1\n'
            'S E 100 100 0 2 1 1 2 1 1 1 1 0 2 0 1 1 j1 0 0 1 0\n'
        )
        result = self.teacher(trace)
        # Remaining journey 6s; wait 101s; wait limit 60s.
        self.assertAlmostEqual(result[-3], 6 + 0.75 * 41 + 0.5 * 101)
        self.assertAlmostEqual(result[-2], result[-3])
