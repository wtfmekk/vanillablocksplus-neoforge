"""Ensure the recipe and descriptor comparisons reject count-preserving regressions."""
import gzip
import json
from pathlib import Path
import unittest

import profiles


def load(sample):
    return json.loads(gzip.decompress((profiles.HERE / sample / "fabric.json.gz").read_bytes()))


class Controls(unittest.TestCase):
    def check_change(self, sample, records, key):
        result = profiles.audit(sample, records)
        self.assertFalse(result["matches"])
        self.assertIn(key, {d["id"] for d in result["differences"]})

    def test_bad_duration(self):
        data = load("descriptors")
        key = next(k for k in data if "ticks" in data[k])
        data[key]["ticks"] += 1
        self.check_change("descriptors", data, key)

    def test_bad_wood(self):
        data = load("descriptors")
        key = next(k for k in data if "wood" in data[k])
        data[key]["wood"] = "missing"
        self.check_change("descriptors", data, key)

    def test_swapped_winner(self):
        data = load("recipes")
        key = "vanillablocksplus:iron_bit#0"
        self.assertEqual(data[key][0], "minecraft:iron_trapdoor")
        data[key].reverse()
        self.check_change("recipes", data, key)

    def test_lost_variant(self):
        data = load("recipes")
        key = next(k for k in data if k.endswith("#3"))
        data[key + "0"] = data.pop(key)
        self.check_change("recipes", data, key)

    def test_cyclic_recipes(self):
        table = {
            "1": {"item": "a", "ingredients": [["b"]]},
            "2": {"item": "b", "ingredients": [["a"]]},
            "3": {"item": "c", "ingredients": [[], ["a", "minecraft:stick"]]},
        }
        self.assertEqual(profiles.reachability(table, table, set("abc")), ["a", "b"])
        table["1"]["ingredients"][0].append("c")
        self.assertFalse(profiles.reachability(table, table, set("abc")))


if __name__ == "__main__":
    unittest.main()
