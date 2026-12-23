import csv, json, tempfile, unittest
from pathlib import Path
from shared.common import ROOT
from simulator.parallel import Comparison


class ClassicalTest(unittest.TestCase):
    def test_comparison(self):
        config = json.loads((ROOT / 'config/config.json').read_text())
        names = ['alg_1', 'alg_linear', 'alg_nearest', 'alg_scan', 'alg_look']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            c = Comparison(config, root, names, 0.18, '127.0.0.1', None)
            try:
                while c.time < 60:
                    c.step()
                c.stop()
                while not c.done and c.time < 2000:
                    c.step()
                self.assertTrue(c.done)
                for name in names:
                    with (root / name / 'output.csv').open() as f:
                        rows = list(csv.DictReader(f))
                    with (root / 'requests.csv').open() as f:
                        ids = {r['request_id'] for r in csv.DictReader(f)}
                    for event in ('ASSIGN', 'PICKUP', 'DROPOFF'):
                        actual = [r['request_id'] for r in rows if r['event'] == event]
                        self.assertEqual(len(actual), len(ids))
                        self.assertEqual(set(actual), ids)
                    b = json.loads((root / name / 'benchmark.json').read_text())
                    self.assertEqual(b['passengers_dropped_off'], len(ids))
                    self.assertAlmostEqual(b['average_journey_time_s'], b['average_waiting_time_s'] + b['average_riding_time_s'])
            finally:
                c.close()
