#!/usr/bin/env python3
"""Check or regenerate four native NeoForge data maps from pinned Fabric registration calls."""

import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REV = "5e2ed75b9176745abc337834a3c69971212fcac9"
MOD = "vanillablocksplus"
SPECS = {
    "block/strippables": ("StrippableBlocksRegistry", "register", "stripped_block", 189),
    "block/oxidizables": ("OxidizableBlockRegistry", "registerOxidizableBlockPair", "next_oxidation_stage", 96),
    "block/waxables": ("OxidizableBlockRegistry", "registerWaxableBlockPair", "waxed", 128),
    "item/furnace_fuels": ("FuelRegistry", "add", "burn_time", 9),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def calls(root, registry, method, count):
    source = (root / "registry" / (registry + ".java")).read_text(encoding="utf-8")
    # Method declarations end in '{' and are deliberately excluded here.
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", source, flags=re.S)
    rows = re.findall(r"\b" + method + r"\(([^();]*)\)\s*;", text)
    require(len(rows) == count, f"Malformed or missing {registry}.{method} calls ({len(rows)} vs {count})")
    for row in rows:
        yield [field.strip() for field in row.split(",")]


def names(root):
    blocks = {}
    for owner in ("ModBlocks", "ModBlocks2"):
        text = (root / "block" / (owner + ".java")).read_text(encoding="utf-8")
        for field, path in re.findall(r'\bBlock\s+(\w+)\s*=\s*registerBlock\("([a-z_0-9]+)"', text):
            key = owner + "." + field
            require(key not in blocks, f"Duplicate declaration {key}")
            blocks[key] = MOD + ":" + path
    require(len(blocks) == len(set(blocks.values())) == 2810, "Unexpected block inventory")
    return blocks


def verify_fire(root, blocks, main):
    source = (main / "java/vanillablocksplus/material/Materials.java").read_text(encoding="utf-8")

    def constants(name):
        section = re.search(r"\b" + name + r"\s*=\s*\{([^}]*)\}", source)
        return re.findall(r'"([a-z_]+)"', section.group(1))

    expanded = {f"{MOD}:{prefix}{material}_{shape}": [5, 5] for prefix in ("", "str_")
                for material in constants("FLAMMABLE_MATERIALS") for shape in constants("FLAMMABLE_SHAPES")}
    original = {blocks[field]: [int(first), int(second)]
                for field, first, second in calls(root, "FlammableBlocksRegistry", "add", 176)}
    require(len(original) == 176 and expanded == original, "Fire families differ from explicit upstream registrations")
    print(f"Fire coverage {len(expanded)} entries. Runtime checks verify the actual FireBlock values.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / "reference/upstream")
    parser.add_argument("--project", type=Path, default=ROOT / "port")
    parser.add_argument("--write", action="store_true", help="regenerate the four map files, default is bytewise check")
    args = parser.parse_args()
    git = ["git", "-C", str(args.upstream)]
    require(subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() == REV,
            f"Expected pinned upstream {REV}")
    require(not subprocess.check_output(git + ["status", "--porcelain", "--", "src/main/java"]),
            "Upstream Java has local changes")
    root = args.upstream / "src/main/java/net/fellter/vanillablocksplus"
    main_dir = args.project / "src/main"
    blocks = names(root)
    verify_fire(root, blocks, main_dir)
    for name, (registry, method, field, count) in SPECS.items():
        values = {}
        for source, target in calls(root, registry, method, count):
            key = blocks[source]
            require(key not in values, f"Repeated {name} input {key}")
            values[key] = {field: int(target) if field == "burn_time" else blocks[target]}
        if field != "burn_time":
            require(len({entry[field] for entry in values.values()}) == count, f"Duplicate {name} target")
        file = main_dir / "resources/data/neoforge/data_maps" / (name + ".json")
        payload = (json.dumps({"values": values}, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("ascii")
        if args.write:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(payload)
        require(file.read_bytes() == payload, f"Unexpected generated content in {file}")
        print(f"{name} {len(values)} entries")


if __name__ == "__main__":
    main()
