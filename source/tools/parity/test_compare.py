"""Checker regression tests. Every corruption is in memory or a temporary directory."""

from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from common import EXPECTED, HERE, NAMESPACE, json_bytes, read_json
from compare import OBSERVED, compare


class CompareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = read_json(EXPECTED)
        cls.observed = read_json(OBSERVED)

    def setUp(self):
        # A synthetic control exercises diagnostics even without a server JAR.
        # This fixture is never the evidence of runtime parity.
        self.data = deepcopy({key: self.source[key] for key in ("blocks", "items", "mappings", "creative")})
        for key, block in self.data["blocks"].items():
            block.update(deepcopy(self.observed[key]))

    def check_corruption(self, expected_path):
        report = compare(self.data, self.source, self.observed)
        self.assertFalse(report["matches"])
        self.assertIn(expected_path, [d["path"] for d in report["differences"]])

    def test_control(self):
        self.data["blocks"][NAMESPACE + "oak_log_stairs"]["family"] = "StairBlock"
        self.data["blocks"][NAMESPACE + "oak_log_stairs"]["properties"]["facing"].reverse()
        self.assertTrue(compare(self.data, self.source, self.observed)["matches"])

    def test_real_cli_missing_block_keeps_item(self):
        key = NAMESPACE + "leaves_def"
        del self.data["blocks"][key]
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "fault.json"
            out = manifest.with_name("changes.json")
            manifest.write_bytes(json_bytes(self.data, compact=True))
            result = subprocess.run([sys.executable, "-B", str(HERE / "compare.py"), str(manifest),
                                     "--settings", "--out", str(out)], check=False)
            self.assertEqual(result.returncode, 1)
            report = read_json(out)
            self.assertFalse(report["matches"])
            self.assertEqual(report["checks"]["blocks"]["missing"], [key])
            self.assertEqual(report["checks"]["items"]["missing"], [])

    def test_hidden_extra_item_and_duplicate(self):
        extra = NAMESPACE + "fault"
        self.data["items"].extend([extra, extra])
        report = compare(self.data, self.source)
        self.assertFalse(report["matches"])
        self.assertEqual(report["checks"]["items"]["extra"], [extra])
        self.assertEqual(report["checks"]["items"]["duplicates"], [extra])

    def test_proven_rename(self):
        old, new = NAMESPACE + "log_def", NAMESPACE + "renamed"
        self.data["blocks"][new] = self.data["blocks"].pop(old)
        report = compare(self.data, self.source)
        self.assertFalse(report["matches"])
        self.assertEqual(report["renames_by_symbol"], {old: new})

    def test_wrong_item(self):
        key = NAMESPACE + "oak_log_slab"
        self.data["blocks"][key]["item"] = "minecraft:air"
        self.check_corruption("blocks." + key + ".item")

    def test_wrong_family(self):
        key = NAMESPACE + "slime_stairs"
        self.data["blocks"][key]["family"] = "StairBlock"
        self.check_corruption("blocks." + key + ".family")

    def test_wrong_schema(self):
        key = NAMESPACE + "redstone_ore_button"
        self.data["blocks"][key]["properties"]["lit"] = ["true"]
        self.check_corruption("blocks." + key + ".properties.lit.length")

    def test_wrong_defaults(self):
        key = NAMESPACE + "redstone_ore_button"
        self.data["blocks"][key]["defaults"]["lit"] = "false"
        self.check_corruption("blocks." + key + ".defaults.lit")

    def test_wrong_sound(self):
        key = NAMESPACE + "oak_wall"
        self.data["blocks"][key]["settings"]["sound"]["place"] = "minecraft:block.stone.place"
        self.check_corruption("blocks." + key + ".settings.sound.place")

    def test_wrong_tab_order(self):
        entries = self.data["creative"]["vbp"]
        entries[5], entries[6] = entries[6], entries[5]
        self.check_corruption("creative.vbp[5]")

    def test_wrong_vanilla_anchor(self):
        key = NAMESPACE + "coal_bit"
        self.data["creative"]["ingredients"][key] = "minecraft:iron_ingot"
        self.check_corruption("creative.ingredients." + key)

    def test_deleted_mapping(self):
        key = NAMESPACE + "coal_button"
        del self.data["mappings"]["fuel"][key]
        self.check_corruption("mappings.fuel." + key)


if __name__ == "__main__":
    unittest.main(verbosity=2)
