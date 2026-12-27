import csv, json, tempfile, unittest
import math
from pathlib import Path
from shared.common import ROOT, floors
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
                    with (root / name / 'stops.csv').open(newline='') as f:
                        stops = list(csv.DictReader(f))
                    cars = {car['id']: car for car in config['building']['elevators']}
                    for stop in stops:
                        self.assertIn(int(stop['floor']), floors(cars[stop['elevator_id']]['floors']))
                        self.assertEqual(stop['opens_doors'], '1')
                    timestamps = [float(stop['time_s']) for stop in stops]
                    self.assertEqual(timestamps, sorted(timestamps))
                    for row in rows:
                        if row['event'] == 'ASSIGN':
                            continue
                        # Passenger events occur at the end of door opening.
                        self.assertTrue(any(
                            stop['elevator_id'] == row['elevator_id']
                            and stop['floor'] == row['floor']
                            and math.isclose(
                                float(stop['time_s']) + cars[row['elevator_id']]['door_open_s'],
                                float(row['time_s']), abs_tol=1e-6,
                            )
                            for stop in stops
                        ))
                    b = json.loads((root / name / 'benchmark.json').read_text())
                    self.assertEqual(b['passengers_dropped_off'], len(ids))
                    self.assertAlmostEqual(b['average_journey_time_s'], b['average_waiting_time_s'] + b['average_riding_time_s'])
            finally:
                c.close()
