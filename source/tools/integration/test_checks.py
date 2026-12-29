#!/usr/bin/env python3
"""Apply controlled corruptions to in-memory copies or temporary files only."""
from __future__ import annotations

import argparse
import copy
from pathlib import Path
import tempfile
import unittest

import check
from check_logs import audit


class Checks(unittest.TestCase):
    def test_shaped_trimming_and_variants(self):
        recipe = check.product({"type": "minecraft:crafting_shaped", "pattern": ["   ", " # ", " # "],
                                "key": {"#": [{"item": "mod:two"}, {"item": "mod:one"}]},
                                "result": {"id": "mod:button"}})
        self.assertEqual((recipe["width"], recipe["height"]), (1, 2))
        self.assertEqual(recipe["ingredients"], [["mod:one", "mod:two"]] * 2)

    def test_detects_reload_drift(self):
        source = check.read_json(args.directory / f"server_data-{args.phase}.json")
        runtime = check.read_json(args.directory / f"runtime-{args.phase}.json")
        oracle = check.read_json(args.server_data)
        release = check.release_data(args.release, oracle)
        errors = []
        check.compare_data(source, runtime, oracle, release, errors)
        self.assertEqual(errors, [])
        data = copy.deepcopy(source)
        recipes = data["recipes"]
        recipes.pop("vanillablocksplus:sand_button")
        recipes["vanillablocksplus:blue_terracotta_button"]["ingredients"][0] = ["minecraft:stone"]
        cooking = recipes["vanillablocksplus:netherite_scrap_from_blasting_ancient_debris_slab"]
        cooking["experience"] += 1
        cooking["cookingTime"] += 1
        data["tags"]["block"]["minecraft:wooden_fences"].remove("minecraft:nether_brick_fence")
        data["tags"]["block"]["c:fences"].append("vanillablocksplus:coal_slab")
        data["loot"].pop()
        data["advancementRewards"].popitem()
        check.compare_data(data, runtime, oracle, release, errors)
        paths = [entry["path"] for entry in errors]
        for prefix in ("recipes.vanillablocksplus:sand_button", "recipes.vanillablocksplus:blue_terracotta_button.ingredients",
                       "recipes.vanillablocksplus:netherite_scrap_from_blasting_ancient_debris_slab.experience",
                       "recipes.vanillablocksplus:netherite_scrap_from_blasting_ancient_debris_slab.cookingTime",
                       "tags.block.direct", "tags.block.effective.c:fences", "loot_table_ids", "advancement_rewards"):
            self.assertTrue(any(path.startswith(prefix) for path in paths), f"Missed {prefix}")

    def test_log_checker(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            output, status = parent / "server-latest.log", parent / "server.exit"
            log = 'Done (0.5s)! For help, type "help"\nStopping server\nThreadedAnvilChunkStorage: All dimensions are saved\n'
            output.write_text(log)
            self.assertFalse(audit(output)["matches"])
            status.write_text("0")
            self.assertTrue(audit(output)["matches"])
            for line in ("[Render thread/WARN] [test]: Missing model vanillablocksplus:oak_slab",
                         "[Server thread/ERROR] [test]: Parsing error loading recipe",
                         "Caused by: java.lang.IllegalStateException: unknown state",
                         "VBPQA_FIXTURE_FAIL action=verify label=reload"):
                output.write_text(log + line + "\n")
                self.assertFalse(audit(output)["matches"])
            returned = parent / "returned-latest.log"
            returned.write_text("Reloading ResourceManager: vanilla, mod/vanillablocksplus\nStopping!\n")
            (parent / "returned.exit").write_text("0")
            self.assertTrue(audit(returned)["matches"])
            output.write_text(log)
            status.write_text("1")
            self.assertFalse(audit(output)["matches"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("phase")
    parser.add_argument("--server-data", type=Path, default=check.ORACLE)
    parser.add_argument("--release", type=Path, default=check.RELEASE)
    args = parser.parse_args()
    unittest.main(argv=["test_checks"], verbosity=2)
