"""Deterministic verifier controls. The synthetic maps here never count as game observations."""
import unittest

from check import check_observations, closure, predictions, reachability, resources
from overlap import intersections
from recipe_facts import (
    ADDED, HIDDEN, MC, MOD, ROOT, SHAPED, SHAPELESS, files, frozen, json_bytes, parse,
)


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hashes, cls.items, cls.fabric = frozen()
        cls.raw = files(ROOT / "port/src/main/resources")
        cls.old, cls.rows = resources(cls.raw, cls.hashes)
        cls.expected, cls.counts = predictions(cls.old, cls.rows, cls.fabric)

    def test_control_counts(self):
        self.assertEqual(self.counts, {"added": 2, "replaced": 47, "identical_to_fabric": 7248,
                                     "unchanged_with_competitor_removed": 262})
        self.assertEqual(check_observations(self.expected, self.expected), self.rows.keys())

    def test_all_added_and_last_alternative_required(self):
        for sample in [k + "#0" for k in sorted(ADDED)] + [MOD + "red_stained_glass_button_from_dyeing#15"]:
            with self.subTest(sample=sample):
                fake = self.expected.copy()
                del fake[sample]
                with self.assertRaisesRegex(ValueError, "missing"):
                    check_observations(self.expected, fake)

    def test_competitions_and_wrong_winner(self):
        for sample, value in (
            ("cobblestone_button#0", [MOD + "cobblestone_button", MC + "stone_button"]),
            ("iron_wall#0", [MC + "iron_bars"]),
            ("red_stained_glass_button_from_dyeing#15", self.fabric[MOD + "red_stained_glass_button_from_dyeing#15"]),
            ("red_stained_glass_button#3", [MOD + "red_stained_glass_button"]),
            ("acacia_leaves_button#0", []),
        ):
            with self.subTest(sample=sample):
                with self.assertRaisesRegex(ValueError, "Live manager selections"):
                    check_observations(self.expected, {**self.expected, MOD + sample: value})

    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            parse('{"a#0":["a"],"a#0":["b"]}')

    def test_undeclared_recipe_change(self):
        key = MOD + "acacia_leaves_button"
        with self.assertRaisesRegex(ValueError, "Changed recipe IDs"):
            resources({**self.raw, key: self.raw[key] + b" "}, self.hashes)

    def test_wrong_output_count(self):
        key = MOD + "raw_iron_button"
        data = parse(self.raw[key])
        data["result"]["count"] = 1
        with self.assertRaisesRegex(ValueError, "Replacement definitions"):
            resources({**self.raw, key: json_bytes(data)}, self.hashes)

    def test_cycle_without_seed(self):
        key = MOD + "cobblestone_button"
        cycle = {**self.rows, key: dict(self.rows[key], ingredients=[[key]])}
        with self.assertRaisesRegex(ValueError, "unreachable items"):
            reachability(self.old, cycle, self.items, self.fabric, None)

    def test_blocked_vanilla_result(self):
        key = MOD + "stone_button_from_smelting"
        blocked = {**self.rows, key: dict(self.rows[key], ingredients=[[MOD + "log_def"]])}
        with self.assertRaisesRegex(ValueError, "Unreachable ingredient choices"):
            reachability(self.old, blocked, self.items, self.fabric, None)

    def test_each_witness_uses_only_earlier_items(self):
        summary, proof = closure(self.rows, self.items)
        self.assertEqual(set(summary["unreachable"]), HIDDEN)
        for target, record in proof.items():
            row = self.rows[record["recipe"]]
            self.assertEqual(target, row["item"])
            for value, options in zip(record["inputs"], filter(bool, row["ingredients"]), strict=True):
                self.assertIn(value, options)
                if not value.startswith(MC):
                    self.assertLess(proof[value]["depth"], record["depth"])

    def test_mixed_options_horizontal_mirror_and_shapeless(self):
        # Neither parallel sample (a,c), (b,d) of p sees (a,d). Mirrored q and unordered r do.
        a, b, c, d = (MC + x for x in ("clay", "iron_ingot", "cobblestone", "glass"))
        p, q, r = (MOD + x for x in ("p", "q", "r"))
        rows = {
            p: dict(type=SHAPED, width=2, height=1, ingredients=[[a,b], [c,d]]),
            q: dict(type=SHAPED, width=2, height=1, ingredients=[[d], [a]]),
            r: dict(type=SHAPELESS, ingredients=[[d], [a]]),
        }
        self.assertEqual(intersections(rows), {(p,q), (p,r), (q,r)})
        rows[q].update(width=1, height=2)
        self.assertEqual(intersections(rows), {(p,r), (q,r)})

    def test_shapeless_requires_distinct_slots(self):
        a, b = MC + "clay", MC + "glass"
        p, q = MOD + "p", MOD + "q"
        rows = {p: dict(type=SHAPELESS, ingredients=[[a,b], [a]]),
                q: dict(type=SHAPELESS, ingredients=[[a], [b]])}
        self.assertEqual(intersections(rows), {(p,q)})
        rows[q]["ingredients"] = [[b], [b]]
        self.assertEqual(intersections(rows), set())


if __name__ == "__main__":
    unittest.main()
