import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from simulator.parallel import Comparison
from shared.common import ROOT
from shared.transport import Client


class OptimizationTest(unittest.TestCase):
    def test_alg_1_equivalence(self):
        config = json.loads((ROOT / 'config/config.json').read_text())
        results = []
        for optimized in (False, True):
            counts = {}
            original = Client.call

            def count(client, op, payload=None):
                counts[op] = counts.get(op, 0) + 1
                return original(client, op, payload)
            with tempfile.TemporaryDirectory() as tmp, patch.object(Client, 'call', count):
                folder = Path(tmp)
                comparison = Comparison(
                    config,
                    folder,
                    ['alg_1'],
                    0.18,
                    '127.0.0.1',
                    None,
                    optimize_esp32=optimized
                )
                try:
                    while comparison.time < 60:
                        comparison.step()
                    comparison.stop()
                    while not comparison.done:
                        comparison.step()
                    results.append((
                        (folder / 'output.csv').read_bytes(),
                        (folder / 'benchmark.json').read_bytes(),
                        counts
                    ))
                finally:
                    comparison.close()
        self.assertEqual(results[0][:2], results[1][:2])
        for op in ('state', 'plan', 'complete'):
            self.assertLess(results[1][2][op], results[0][2][op])
        print('Baseline:', results[0][2], '\nOptimized:', results[1][2])
if __name__ == '__main__':
    unittest.main()
