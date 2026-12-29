#!/usr/bin/env python3
"""Check live registry and reload snapshots against the release archive and independent source oracles."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha512
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/parity"))
from common import (EXPECTED, HASHES, NAMESPACE, RELEASE, id_bytes, json_bytes, read_json,
                    require, sha256, unique_pairs)
from compare import OBSERVED, compare, diff
sys.path.insert(0, str(ROOT / "tools"))
from fixes.overlay import apply as apply_fixes

ORACLE = ROOT / "evidence/resources/server_data.json"


def alternatives(slot):
    if slot is None:
        return []
    options = slot if isinstance(slot, list) else [slot]
    require(all(set(entry) == {"item"} for entry in options), f"Unknown ingredient {slot}")
    return sorted({entry["item"] for entry in options})


def product(data):
    result = {"type": data["type"], "item": data["result"]["id"], "count": data["result"].get("count", 1)}
    if data["type"] == "minecraft:crafting_shaped":
        # Minecraft trims blank rows and columns around a shaped pattern before matching.
        pattern = data["pattern"]
        filled = [(x, y) for y, row in enumerate(pattern) for x, char in enumerate(row) if char != " "]
        xs, ys = zip(*filled)
        result["width"], result["height"] = max(xs) + 1 - min(xs), max(ys) + 1 - min(ys)
        key = {**data["key"], " ": None}
        slots = [key[pattern[y][x]] for y in range(min(ys), max(ys) + 1) for x in range(min(xs), max(xs) + 1)]
    elif data["type"] == "minecraft:crafting_shapeless":
        slots = data["ingredients"]
    elif data["type"] in {"minecraft:blasting", "minecraft:smelting"}:
        result["experience"] = data["experience"]
        result["cookingTime"] = data["cookingtime"]
        slots = [data["ingredient"]]
    else:
        raise ValueError(f"Unexpected recipe {data['type']}")
    result["ingredients"] = [alternatives(slot) for slot in slots]
    return result


def release_data(path, oracle):
    digest = sha512(path.read_bytes()).hexdigest()
    require(digest == oracle["release_sha512"], "Release SHA-512 differs from the independently frozen inventory")
    tables = {"recipe": {}, "advancement": {}}
    with ZipFile(path) as archive:
        raw = {k: archive.read(k) for k in archive.namelist()
               if k.startswith("data/vanillablocksplus/") and not k.endswith("/")}
        for name, content in apply_fixes(raw).items():
            for kind, entries in tables.items():
                prefix = f"data/vanillablocksplus/{kind}/"
                if not (name.startswith(prefix) and name.endswith(".json")):
                    continue
                key = NAMESPACE + name.removeprefix(prefix).removesuffix(".json")
                require(key not in entries, f"Duplicate data file {name}")
                data = json.loads(content, object_pairs_hook=unique_pairs)
                entries[key] = product(data) if kind == "recipe" else data["rewards"]["recipes"]
    require(sorted(tables["recipe"]) == oracle["expected_recipe_ids"], "Release recipe IDs differ from static oracle")
    require(len(tables["advancement"]) == 3383, "Unexpected fixes advancement count")
    return tables


def compare_tags(observed, expected, errors):
    stats = {}
    diff("tags.registries", sorted(expected), sorted(observed), errors)
    for kind, shapes in expected.items():
        tags = observed.get(kind, {})
        missing = {}
        for key, values in shapes["direct_additions"].items():
            absent = set(values) - set(tags.get(key, []))
            if absent:
                missing[key] = sorted(absent)
        if missing:
            errors.append({"path": f"tags.{kind}.direct", "missing": missing})

        target = dict(shapes["effective_mod_members"])
        # NeoForge 21.1.269 data/c/tags/block/fences/wooden.json includes #minecraft:wooden_fences.
        # data/c/tags/block/fences.json includes #c:fences/wooden. Require their exact inherited sets.
        loader_tags = {}
        if kind == "block":
            loader_tags = {name: target["minecraft:wooden_fences"] for name in ("c:fences", "c:fences/wooden")}
        current = {}
        for key, entries in tags.items():
            members = sorted(item for item in entries if item.startswith(NAMESPACE))
            if members or key.startswith(NAMESPACE):
                current[key] = members
        diff(f"tags.{kind}.effective", {**target, **loader_tags}, current, errors)
        stats[kind] = {
            "direct_tags": len(shapes["direct_additions"]),
            "direct_members": sum(map(len, shapes["direct_additions"].values())),
            "transitive_and_direct_tags": len(target),
            "transitive_and_direct_mod_members": sum(map(len, target.values())),
            "loader_inherited": {key: len(current.get(key, [])) for key in loader_tags},
            "actual_nonempty_mod_tags": len(current),
        }
    return stats


def compare_data(data, registry, oracle, release, errors):
    recipes = data["recipes"]
    types = dict(Counter(info["type"] for info in recipes.values()))
    diff("recipes", release["recipe"], recipes, errors)
    diff("recipe_types", oracle["recipe_types"], types, errors)
    diff("advancement_rewards", release["advancement"], data["advancementRewards"], errors)
    loot = [name.replace(NAMESPACE + "blocks/", NAMESPACE, 1) for name in data["loot"]]
    diff("loot_table_ids", [name.replace(NAMESPACE, NAMESPACE + "blocks/", 1)
                           for name in oracle["expected_block_loot_ids"]], data["loot"], errors)
    omitted = sorted(set(registry["blocks"]) - set(loot))
    missing_outputs = sorted(set(registry["items"]) - {recipe["item"] for recipe in recipes.values()})
    diff("blocks_without_own_loot_table", oracle["blocks_without_own_loot_table"], omitted, errors)
    diff("items_without_recipe_result", oracle["items_without_recipe_result"], missing_outputs, errors)
    stale = sum(value.startswith("minecraft:") for values in data["advancementRewards"].values() for value in values)
    diff("unresolved_advancement_rewards", 0, stale, errors)
    return {"recipes": len(recipes), "recipe_types": types, "loot_tables": len(data["loot"]),
            "advancements": len(data["advancementRewards"]),
            "tags": compare_tags(data["tags"], oracle["expected_tag_members"], errors),
            "remaining_omissions": {"blocks_without_own_loot_table": len(omitted),
                                   "items_without_recipe_result": len(missing_outputs),
                                   "stale_advancement_rewards": stale}}


def check_phase(folder, phase, expected, observed, oracle, release):
    require(re.fullmatch(r"[A-Za-z0-9_-]+", phase), "Invalid phase")
    errors, hashes = [], {}
    for key, suffix in (("runtime", "json"), ("server_data", "json"), ("blocks", "txt"), ("items", "txt")):
        name = f"{key}-{phase}.{suffix}"
        hashes[name] = sha256((folder / name).read_bytes())
    diff("complete.digests", hashes, read_json(folder / f"complete-{phase}.json"), errors)
    runtime = read_json(folder / f"runtime-{phase}.json")
    for kind, digest in HASHES.items():
        file = folder / f"{kind}-{phase}.txt"
        diff(f"{kind}.sha256", digest, hashes[file.name], errors)
        if file.read_bytes() != id_bytes(runtime[kind]):
            errors.append({"path": f"{kind}.dump", "error": "dump differs from ASCII-sorted registry plus final LF"})
    parity = compare(runtime, expected, observed)
    diff("reverseBlockItems", {v["item"]: k for k, v in expected["blocks"].items()}, runtime["reverseBlockItems"], errors)
    diff("creativeSearch", expected["creative"], runtime["creativeSearch"], errors)
    server = compare_data(read_json(folder / f"server_data-{phase}.json"), runtime, oracle, release, errors)
    return {"matches": parity["matches"] and not errors, "phase": phase, "sha256": hashes, "registry": parity,
            "server": server, "differences": errors}


def check_fixture(directory, expected):
    errors, digests = [], {}
    phases = ("initial", "reload", "restart")
    observations = []
    for phase in phases:
        path = directory / f"fixture-{phase}.json"
        digests[phase] = sha256(path.read_bytes())
        observed = read_json(path)
        observations.append(observed)
        diff(f"fixture.{phase}.cells", 37, len(observed["blocks"]), errors)
        diff(f"fixture.{phase}.stacks", 14, len(observed["inventory"]), errors)
        blocks = [value for value in observed["blocks"].values() if value.startswith(NAMESPACE)]
        diff(f"fixture.{phase}.mod_cells", 17, len(blocks), errors)
        for block in blocks:
            name, _, settings = block.partition("[")
            schema = expected["blocks"].get(name, {}).get("properties")
            properties = dict(entry.split("=") for entry in settings.removesuffix("]").split(",") if entry)
            if schema is None or set(properties) != set(schema) or any(v not in schema[k] for k, v in properties.items()):
                errors.append({"path": f"fixture.{phase}.blocks", "invalid_state": block})
        stacks = observed["inventory"]
        standalone = set(expected["items"]) - set(expected["blocks"])
        for slot, stack in stacks.items():
            item, _, count = stack.partition(" x ")
            if item not in expected["items"] or str(int(slot) + 1) != count:
                errors.append({"path": f"fixture.{phase}.inventory.{slot}", "invalid_stack": stack})
            standalone.discard(item)
        if standalone:
            errors.append({"path": f"fixture.{phase}.inventory", "missing_standalone": sorted(standalone)})
        if phase != "initial":
            diff(f"fixture.{phase}", observations[0], observed, errors)
    return {"matches": not errors and len(set(digests.values())) == 1, "sha256": digests,
            "cells": len(observations[0]["blocks"]), "mod_cells": 17,
            "inventory_stacks": len(observations[0]["inventory"]), "differences": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="vbpqa output directory")
    parser.add_argument("phases", nargs="+", help="e.g. gametest gametest-reload, or startup reload-1 restart-startup")
    parser.add_argument("--server-data", type=Path, default=ORACLE)
    parser.add_argument("--release", type=Path, default=RELEASE)
    parser.add_argument("--fixture", action="store_true", help="also check initial, reload and restart barrel + block states")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    expected, observed, oracle = map(read_json, (EXPECTED, OBSERVED, args.server_data))
    release = release_data(args.release, oracle)
    require(len(args.phases) == len(set(args.phases)), "Duplicate phase")
    phases = [check_phase(args.directory, phase, expected, observed, oracle, release) for phase in args.phases]
    same = {}
    for kind in ("runtime", "server_data"):
        hashes = [p["sha256"][f"{kind}-{p['phase']}.json"] for p in phases]
        same[kind] = len(set(hashes)) == 1
    report = {
        "matches": all(p["matches"] for p in phases) and all(same.values()),
        "identical_across_phases": same,
        "oracle_sha256": {path.name: sha256(path.read_bytes()) for path in (EXPECTED, OBSERVED, args.server_data)},
        "release_sha512": oracle["release_sha512"],
        "phases": phases
    }
    if args.fixture:
        report["persistence"] = check_fixture(args.directory, expected)
        report["matches"] &= report["persistence"]["matches"]
        print(f"persistence={report['persistence']['matches']}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(json_bytes(report))
    for phase in phases:
        print(f"{phase['phase']} matches={phase['matches']} registry={phase['registry']['matches']} "
              f"other_differences={len(phase['differences'])} recipes={phase['server']['recipes']} "
              f"loot={phase['server']['loot_tables']} advancements={phase['server']['advancements']}")
    print(f"matches={report['matches']} identical_snapshots={all(same.values())} report={args.out}")
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
