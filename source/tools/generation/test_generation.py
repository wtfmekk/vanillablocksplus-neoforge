#!/usr/bin/env python3
"""Check translation, emitted source, determinism and rejection paths without launching the game."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from generate import OUTPUT, ROOT, generate, verify_or_write
from source import JAVA, parse, read_inputs
from translate import CUSTOM, NATIVE, Translator

SOURCE = ROOT / "reference/upstream"
ORACLE = Path(__file__).resolve().parents[1] / "parity/expected.json"
NS = "vanillablocksplus:"


class Registrations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = read_inputs(SOURCE)
        cls.catalog = parse(cls.inputs)
        cls.expected = json.loads(ORACLE.read_text(encoding="utf-8"))
        cls.files = generate(cls.catalog)
        cls.main = cls.files["GeneratedCatalog.java"]
        cls.ordered = "\n".join(cls.files[name + ".java"]
                                for name in re.findall(r"(Generated\w+)\.declare\(\);", cls.main))
        cls.factories = Translator(cls.catalog).factories()

    def test_oracle_fields_and_constructor_arguments(self):
        actual = {NS + b.path: (b.symbol, b.family, b.args, NS + b.path) for b in self.catalog.blocks}
        oracle = {path: (r["symbol"], r["family"], r["arguments"], r["item"])
                  for path, r in self.expected["blocks"].items()}
        self.assertEqual(actual, oracle)
        self.assertEqual({NS + path: k for k, path in self.catalog.items.items()}, self.expected["standalone"])

    def test_type_descriptors_and_sound_names(self):
        for name, table in (("block_set", self.catalog.sets), ("wood", self.catalog.woods)):
            expected = self.expected["types"][name]
            self.assertEqual(table.args, expected["constructor"])
            self.assertEqual(table.rows, expected["definitions"])
        sets = self.files["GeneratedBlockSetTypes.java"]
        woods = self.files["GeneratedWoodTypes.java"]
        self.assertEqual(sets.count("static final BlockSetType "), 52)
        self.assertEqual(woods.count("static final WoodType "), 53)
        self.assertIn('create("netherite", false, SoundType.NETHERITE_BLOCK)', sets)
        self.assertIn('create("moss", GeneratedBlockSetTypes.MOSS_BLOCK, SoundType.MOSS)', woods)
        self.assertIn('create("copper", BlockSetType.COPPER, SoundType.COPPER)', woods)
        self.assertIn("BlockSetType.PressurePlateSensitivity.EVERYTHING", sets)

    def test_emitted_factories_in_order(self):
        actual = re.findall(r'addBlock\("([a-z0-9_]+)", \(\) -> new (\w+)\(([^;]+)\)\);', self.ordered)
        self.assertEqual(len(actual), 2810)
        for (id, cls, args), f in zip(actual, self.factories, strict=True):
            self.assertEqual(id, f.block.path)
            self.assertEqual(cls, NATIVE.get(f.block.family, f.block.family))
            self.assertEqual("".join(args.split()), "".join(",".join(f.args).split()), id)
        self.assertEqual(set(CUSTOM), {f.target for f in self.factories if f.target in CUSTOM})

    def test_generated_registry_hashes(self):
        paths = re.findall(r'addBlock\("([a-z0-9_]+)"', self.ordered)
        extra = re.findall(r'ModContent.addItem\("([a-z0-9_]+)"', self.main)
        for key, ids in (("blocks", paths), ("items", paths + extra)):
            self.assertEqual(len(ids), len(set(ids)))
            data = "".join(f"{NS}{id}\n" for id in sorted(ids))
            self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), self.expected["source"]["sha256"][key])

    def test_creative_orders_and_anchors(self):
        ids = re.findall(r'"([a-z0-9_]+)"', self.main.split("String[] ORDER = {")[1])
        expected = self.expected["creative"]
        self.assertEqual([NS + path for path in ids], expected["vbp"])
        self.assertEqual(self.expected["creative_tab"], {
            "icon": NS + self.catalog.creative.icon, "id": NS + self.catalog.creative.path,
            "title": self.catalog.creative.title,
        })
        for group, body in re.findall(r"CreativeModeTabs\.(\w+)\) \{([^}]+)\}", self.main):
            entries = re.findall(r'insertAfter\(event, \w+\.(\w+), "(\w+)"\);', body)
            self.assertEqual({NS + id: "minecraft:" + after.lower() for after, id in entries}, expected[group.lower()])
        self.assertEqual(self.main.count("insertAfter(event,"), 20)

    def test_bedrock_inherits_no_empty_loot_key(self):
        special = {f.block.path for f in self.factories if "bedrockProperties()" in f.args}
        self.assertEqual(len(special), 9)
        self.assertEqual(special, {f.block.path for f in self.factories if f.block.material == "bedrock"})
        self.assertNotIn("Properties.ofFullCopy(Blocks.BEDROCK)", self.ordered)

    def test_exceptions_and_dependencies(self):
        rows = {f.block.path: f for f in self.factories}
        self.assertEqual(rows["str_oak_wood_stairs"].args, [
            "Blocks.OAK_WOOD.defaultBlockState()", "Properties.ofFullCopy(Blocks.STRIPPED_OAK_WOOD)"])
        self.assertEqual(rows["chiseled_deepslate_wall"].args, ['Properties.ofFullCopy(block("deepslate_wall"))'])
        self.assertEqual(rows["oak_leaves_stairs"].args[0], "Blocks.AIR.defaultBlockState()")
        self.assertIn("MapColor.COLOR_RED", rows["str_mangrove_wood_wall"].args[0])
        self.assertIn("SoundType.STEM", rows["nether_def"].args[0])
        for id, f in rows.items():
            if f.target.startswith("ConcretePowder"):
                self.assertEqual(f.args[-1], 'block("' + id.replace("_powder_", "_") + '")')
        for id in ("redstone_ore_wall", "deepslate_redstone_ore_wall"):
            self.assertEqual(rows[id].target, "WallBlock")
            self.assertIn(".requiresCorrectToolForDrops().randomTicks()", rows[id].args[0])

    def test_reject_unknown_or_forward_reference(self):
        first = self.catalog.blocks[0]
        for case, pattern in (
            (replace(first, family="ImaginaryBlock"), "Unknown constructor"),
            (replace(first, args=["AbstractBlock.Settings.copy(Blocks.DIRT).unexpected()"]), "Unsupported settings"),
            (replace(first, args=["AbstractBlock.Settings.copy(ModBlocks.SPRUCE_WALL)"]), "forward block"),
            (replace(first, args=[]), "zip"),
        ):
            with self.assertRaisesRegex(ValueError, pattern):
                generate(replace(self.catalog, blocks=[case] + self.catalog.blocks[1:]))

    def test_reject_unconsumed_and_duplicate_calls(self):
        for name, contents in (
            ("ModBlocks", self.inputs["ModBlocks"].replace("registerBlock(", "other(", 1)),
            ("ModItemGroups", self.inputs["ModItemGroups"].replace("ModBlocks2.OAK_LOG_SLAB", "ModBlocks2.OAK_LOG_STAIRS", 1)),
            ("ModItems", self.inputs["ModItems"].replace("new Item.Settings()", "new Item.Settings().maxCount(2)", 1)),
        ):
            with self.assertRaises(ValueError):
                parse(self.inputs | {name: contents})

    def test_reject_helper_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / JAVA / "block/ModBlocks.java"
            first.parent.mkdir(parents=True)
            first.write_text("different helper", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                read_inputs(Path(tmp))

    def test_clean_regeneration_and_modified_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp)
            digest = verify_or_write(self.files, fresh, True)
            self.assertEqual(verify_or_write(generate(parse(read_inputs(SOURCE))), fresh, False), digest)
            self.assertEqual(verify_or_write(self.files, OUTPUT, False), digest)
            file = fresh / "GeneratedCatalog.java"
            file.write_text(self.main.replace("oak_log_stairs", "broken"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "GeneratedCatalog"):
                verify_or_write(self.files, fresh, False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--oracle", type=Path, default=ORACLE)
    args, rest = parser.parse_known_args()
    SOURCE, OUTPUT, ORACLE = args.source, args.output, args.oracle
    unittest.main(argv=[sys.argv[0], *rest], verbosity=2)
