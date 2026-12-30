import unittest
import json
from pathlib import Path
from evidence import check


class Evidence(unittest.TestCase):
    def test_drift(self):
        network=json.loads(Path('catalog/network.json').read_text())
        starters=json.loads(Path('catalog/starters.json').read_text())
        check(network,starters)
        with self.assertRaises(ValueError):
            check(network,starters[:-1])
        network['profiles']['companion']['pathBytes']=3
        with self.assertRaises(ValueError):
            check(network,starters)
