"""Deterministic repairs for Vanilla+ Blocks 2.1.0. All inputs are pinned to the original release."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
NS = "vanillablocksplus"
BASE = "data/" + NS + "/"
RECIPES = BASE + "recipe/"
ADV = BASE + "advancement/recipes/"
RECOVERY = BASE + "function/recover_recipes.mcfunction"
ORIGINAL_SHA = "2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8"
INVENTORY_SHA = "fbadc6bc5be686588d4dc4b6db0b31bebe056d8e3d83145875af701d14443ac9"
STALE_SHA = "166a243117ad1e100e3292ebaef8b5c9891accdbbaf7c30c64b96f622574322e"
COLORS = "black blue brown cyan gray green light_blue light_gray lime magenta orange pink purple red white yellow".split()
TERRACOTTA = "button door fence slab stairs trapdoor".split()
BUTTONS = ["raw_copper", "raw_iron", "raw_gold", "waxed_copper"]
EXTRA = {"cobblestone_button", "cobblestone_pressure_plate"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def original_inventory():
    raw = (TOOLS / "parity/resources.sha256").read_bytes()
    require(digest(raw) == INVENTORY_SHA, "Original file inventory changed")
    return {path: value for value, path in (line.split("  ", 1) for line in raw.decode().splitlines())}


def stale():
    raw = (TOOLS / "resources/stale-rewards.json").read_bytes()
    require(digest(raw) == STALE_SHA, "Unrecognized list of upstream unlock defects")
    entries = json.loads(raw)
    require(len(entries) == 567 and all(p.startswith(ADV) and v == "minecraft:" + Path(p).stem
                                        for p, v in entries.items()), "Changed broken advancements")
    return entries


def recovery():
    # Only an explicit operator command as the affected player can invoke this function.
    # Retain completed advancements and never award a recipe without its original completion.
    lines = ["# Once per affected player, as that player. Never run on a tick or load tag."]
    for path in sorted(stale()):
        advancement = NS + ":" + path.removeprefix(BASE + "advancement/").removesuffix(".json")
        lines.append(f"execute if entity @s[advancements={{{advancement}=true}}] run recipe give @s {NS}:{Path(path).stem}")
    return ("\n".join(lines) + "\n").encode()


def encode(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False).encode()


def recipe_patch(original: dict[str, bytes]) -> dict[str, bytes]:
    """Take active resources from the verified port or the original Fabric pack. Never infer from a live run."""
    hashes = original_inventory()
    patch = {}

    def read(name):
        raw = original[name]
        require(digest(raw) == hashes[name], "Unexpected original bytes in " + name)
        return raw

    def alter(name, pattern, count=None):
        path = RECIPES + name + ".json"
        recipe = json.loads(read(path))
        require(recipe["type"] == "minecraft:crafting_shaped" and set(recipe["key"]) == {"#"}
                and recipe["result"]["id"] == NS + ":" + name, "Unexpected template " + name)
        before = sum(row.count("#") for row in recipe["pattern"])
        after = sum(row.count("#") for row in pattern)
        if count is not None:
            recipe["result"]["count"] = count
        require(before * recipe["result"]["count"] == after * json.loads(original[path])["result"]["count"],
                "Ingredient cost changed " + name)
        recipe["pattern"] = pattern
        patch[path] = encode(recipe)

    # The two rows no longer compete with panes or iron bars. All 25 retain the ratio per item.
    for name in ["iron_wall"] + [c + "_stained_glass_wall" for c in COLORS]:
        alter(name, ["###", "   ", "###"])
    alter("iron_bit", [" # ", "# #", " # "])
    alter("snow_slab", ["#", "#", "#"])
    for name in ("cut_sandstone_stairs", "cut_red_sandstone_stairs"):
        alter(name, ["###", "## ", "#  "])
    for material in BUTTONS:
        alter(material + "_button", ["#", "#"], 2)

    # The base IDs were overwritten with their own _from_dyeing and _from_smelting recipes.
    # Reconstruct the intended shaped recipes from adjacent working variants, retaining both paths.
    for color in COLORS:
        name = color + "_stained_glass_button"
        path = RECIPES + name + ".json"
        dye = json.loads(read(RECIPES + name + "_from_dyeing.json"))
        dye["group"] = "stairs"  # Original base ID has the wrong group as well.
        require(json.loads(read(path)) == dye, "Unexpected duplicate dye recipe " + name)
        patch[path] = read(RECIPES + "blue_terracotta_button.json").replace(
            b"blue_terracotta", (color + "_stained_glass").encode())
    for part in TERRACOTTA:
        name = "terracotta_" + part
        path = RECIPES + name + ".json"
        require(json.loads(read(path)) == json.loads(read(RECIPES + name + "_from_smelting.json")),
                "Unexpected duplicate smelt " + name)
        patch[path] = read(RECIPES + "red_" + name + ".json").replace(b"red_terracotta", b"terracotta")
    stairs = ADV + "building_blocks/terracotta_stairs.json"
    # Criteria IDs are keys in saved player progress. Preserve the historic key even though
    # the new crafting trigger is a terracotta block. The smelting trigger still uses clay stairs.
    raw = read(stairs)
    require(raw.count(b'"vanillablocksplus:clay_stairs"') == 1, "Changed stairs ingredient")
    patch[stairs] = raw.replace(b'"vanillablocksplus:clay_stairs"', b'"minecraft:terracotta"')

    # These two missing inputs otherwise make stone button / plate smelting unlocks unobtainable.
    for name in sorted(EXTRA):
        for prefix in (RECIPES, ADV + "decorations/"):
            path = prefix + name + ".json"
            require(path not in original and path not in hashes, "Unexpected original file " + path)
            patch[path] = read(prefix + "mossy_" + name + ".json").replace(b"mossy_cobblestone", b"cobblestone")

    # Substitute only the two references, leaving inventory predicates, requirements and inputs intact.
    for path, old in stale().items():
        raw = read(path)
        data = json.loads(raw)
        criterion = data["criteria"]["has_the_recipe"]
        require(criterion == {"trigger": "minecraft:recipe_unlocked", "conditions": {"recipe": old}}
                and data["rewards"]["recipes"] == [old], "Unrecognized reward " + path)
        linked = NS + ":" + Path(path).stem
        read(RECIPES + Path(path).name)
        token = json.dumps(old).encode()
        require(raw.count(token) == 2, "Unexpected namespace references " + path)
        patch[path] = raw.replace(token, json.dumps(linked).encode())
    patch[RECOVERY] = recovery()
    counts = Counter(k.split("/")[2] for k in patch)
    require(counts == {"recipe": 49, "advancement": 570, "function": 1}, f"Unexpected changes {counts}")
    return patch


def original_jar(path):
    require(digest(path.read_bytes()) == ORIGINAL_SHA, "Expected the verified NeoForge 2.1.0 JAR")
    with ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist() if n.startswith(BASE) and not n.endswith("/")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original", type=Path, required=True, help="checksum-verified original NeoForge 2.1.0 JAR")
    p.add_argument("--write", action="store_true", help="apply changes to this fixes project's checked-in data")
    p.add_argument("--report", type=Path)
    args = p.parse_args()
    source = original_jar(args.original)
    patch = recipe_patch(source)
    resources = ROOT / "port/src/main/resources"
    require("mod_version=2.1.0-fixed.1" in (ROOT / "port/gradle.properties").read_text().splitlines(),
            "Refusing to modify a different project")
    changes = {}
    for name, raw in sorted(patch.items()):
        path = resources / name
        require(path.resolve() == path, "No linked files accepted " + name)
        existing = path.read_bytes() if path.exists() else None
        require(existing in (source.get(name), raw), "Would replace a local change in " + name)
        if existing != raw:
            changes[name] = raw
    if args.write:
        for name, raw in changes.items():
            dest = resources / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    diff = [n for n, b in patch.items() if not (resources / n).is_file() or (resources / n).read_bytes() != b]
    summary = dict(matches=not diff, differences=diff, target_files=len(patch), written=len(changes) if args.write else 0,
                   fixed_links=len(stale()), replaced_recipes=47, added_recipes=sorted(EXTRA),
                   files={n: digest(b) for n, b in sorted(patch.items())})
    if args.report:
        args.report.write_bytes(encode(summary) + b"\n")
    print("Recipe and unlock patch", len(patch), "files,", summary["written"], "written,", len(diff), "differences")
    return int(bool(diff))


if __name__ == "__main__":
    raise SystemExit(main())
