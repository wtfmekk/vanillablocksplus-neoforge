"""Controls for ingredient availability and discovery, including circular triggers."""
import unittest

from limited import route

ROOT = "minecraft:terracotta"
OTHER = "minecraft:bedrock"


class Routes(unittest.TestCase):
    def setUp(self):
        self.recipes = {
            "a": dict(item="slab", ingredients=[[ROOT], [], [ROOT]]),
            "b": dict(item="plate", ingredients=[["slab", OTHER], ["slab"]]),
            "c": dict(item="result", ingredients=[["plate"]]),
        }
        self.triggers = {"a": {ROOT}, "b": {"slab"}, "c": {"plate"}}

    def test_builds_forward_and_preserves_slot_multiplicity(self):
        stages, evidence = route(self.recipes, self.triggers, {OTHER})
        self.assertEqual([s["items"] for s in stages], [[ROOT], ["slab"], ["plate"]])
        self.assertEqual(evidence["a"]["ingredient_slots"], [ROOT, ROOT])
        self.assertEqual(evidence["b"]["ingredient_slots"], ["slab", "slab"])

    def test_no_self_unlock(self):
        self.triggers["a"] = {"slab"}
        self.assertFalse(route(self.recipes, self.triggers, set())[1])

    def test_new_entry_does_not_grant_material(self):
        self.triggers["b"] = {ROOT}
        self.recipes["b"]["ingredients"].append([OTHER])
        observations, paths = route(self.recipes, self.triggers, {OTHER})
        self.assertIn("b", observations[0]["expected"])
        self.assertEqual(set(paths), {"a"})

    def test_cycles_and_alternatives(self):
        self.recipes["a"]["ingredients"][0] = ["plate", OTHER]
        self.assertFalse(route(self.recipes, self.triggers, {OTHER})[1])
        self.assertEqual(len(route(self.recipes, self.triggers, set())[1]), 3)


if __name__ == "__main__":
    unittest.main()
