import unittest
from simulator.research import tied_groups


class ResearchTest(unittest.TestCase):
    def test_ties(self):
        self.assertEqual(tied_groups({'a': {'m': 1}, 'b': {'m': 1}, 'c': {'m': 2}}, {'m': ['a', 'b', 'c']}), {'m': [['a', 'b'], ['c']]})
