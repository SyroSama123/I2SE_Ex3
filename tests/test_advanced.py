import csv, json, tempfile, unittest
from pathlib import Path
from shared.common import ROOT
from simulator.parallel import Comparison


class AdvancedTest(unittest.TestCase):
    def test_advanced_and_summary(self):
        config = json.loads((ROOT / 'config/config.json').read_text())
        names = [
            'alg_1',
            'alg_eta',
            'alg_insertion',
            'alg_standby_greedy',
            'alg_standby_linear',
            'alg_standby_exp',
            'alg_standby_quadratic'
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            c = Comparison(config, root, names, 0.18, '127.0.0.1', None)
            try:
                while c.time < 30:
                    c.step()
                c.stop()
                while not c.done and c.time < 2000:
                    c.step()
                self.assertTrue(c.done)
                report = json.loads((root / 'benchmark.json').read_text())
                self.assertEqual(set(report['algorithms']), set(names))
                with (root / 'requests.csv').open() as f:
                    requests = {r['request_id']: r for r in csv.DictReader(f)}
                for name in names:
                    with (root / name / 'output.csv').open() as f:
                        rows = list(csv.DictReader(f))
                    for event in ('ASSIGN', 'PICKUP', 'DROPOFF'):
                        actual = [r['request_id'] for r in rows if r['event'] == event]
                        self.assertCountEqual(actual, requests.keys())
                    for rid, r in requests.items():
                        a, p, d = [next((x for x in rows if x['request_id'] == rid and x['event'] == event)) for event in ('ASSIGN', 'PICKUP', 'DROPOFF')]
                        self.assertEqual(a['elevator_id'], p['elevator_id'])
                        self.assertEqual(p['elevator_id'], d['elevator_id'])
                        self.assertEqual(p['floor'], r['src'])
                        self.assertEqual(d['floor'], r['dst'])
                        self.assertLessEqual(float(a['time_s']), float(p['time_s']))
                        self.assertLessEqual(float(p['time_s']), float(d['time_s']))
                    self.assertEqual(report['algorithms'][name]['passengers_dropped_off'], len(requests))
                metric = 'total_journey_time_s'
                self.assertEqual(report['rankings'][metric], sorted(names, key=lambda n: (report['algorithms'][n][metric], n)))
            finally:
                c.close()
