#!/usr/bin/env python3
"""Validate loose resources or a production JAR using frozen IDs and a verified vanilla client."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import zlib
from pathlib import Path

from convert import EMPTY_FABRIC, LEGACY
from data_checks import DataChecks
from fixes.overlay import pins
from fixes.recipes import RECOVERY, recovery
from models import Models, check_png
from packs import (EXPECTED, LANG, MOD, TARGET, VANILLA, VANILLA_SHA1, Pack, asset,
                   emit, encode, fingerprint, parse, read_jar, require, target_files)

MANIFEST_SHA256 = "fbadc6bc5be686588d4dc4b6db0b31bebe056d8e3d83145875af701d14443ac9"


def frozen_data(expected: Path) -> dict:
    manifest = expected.with_name("resources.sha256").read_bytes()
    require(hashlib.sha256(manifest).hexdigest() == MANIFEST_SHA256, "upstream inventory hash changed")
    pairs = (line.split("  ", 1) for line in manifest.decode("utf-8").splitlines())
    return {path: sha for sha, path in pairs
            if path.startswith("data/") and path not in LEGACY and path != EMPTY_FABRIC} | pins()


def validate(pack: Pack, vanilla: Pack, expected: dict, baseline: dict) -> dict:
    merged = vanilla | pack
    models = Models(merged, expected)
    data = DataChecks(merged, expected)
    errors = []
    blocks = set(expected["blocks"])
    items = set(expected["items"])
    labels = {"block." + b.replace(":", ".") for b in blocks}
    labels.update("item." + i.replace(":", ".") for i in items - blocks)
    labels.add("itemgroup." + MOD)
    required = {asset("blockstates", b) for b in blocks}
    required.update(asset("models", i.replace(":", ":item/")) for i in items)
    required.update({LANG, f"assets/{MOD}/icon.png", *baseline})
    for name in sorted(required - pack.keys()):
        errors.append(f"{name}: missing resource")

    assets = {}
    for name, raw in sorted(pack.items()):
        try:
            namespace = name.split("/")[1]
            rid = namespace + ":" + Path(name).stem
            if name.startswith("data/"):
                require(name in baseline, "unexpected data path")
                unchanged = hashlib.sha256(raw).hexdigest() == baseline[name]
                if not unchanged:
                    errors.append(f"{name}: differs from the exact release plus fixes inventory")
                if name == RECOVERY:
                    require(raw == recovery(), "incorrect player recovery commands")
                    continue
                d = parse(raw)
                if "/recipe/" in name:
                    data.recipe(rid, d)
                elif "/advancement/" in name:
                    data.advancement(name, d)
                elif "/loot_table/blocks/" in name:
                    data.loot(rid, d)
                elif "/tags/" in name:
                    data.tag(name, d)
                else:
                    raise ValueError("unknown data type")
            elif name.endswith(".png"):
                check_png(raw, pack.get(name + ".mcmeta"))
                models.stats["png_files"] += 1
            elif name.endswith(".png.mcmeta"):
                require(name.removesuffix(".mcmeta") in pack, "unknown animated texture")
                models.stats["animations"] += 1
            elif "/blockstates/" in name:
                models.state(rid, parse(raw))
            elif "/models/item/" in name:
                require(rid in items, "unknown item model")
                models.item(rid)
            elif "/models/" in name:
                parse(raw)
            elif name == LANG:
                lang = parse(raw)
                require(not labels - lang.keys(), f"missing translations {sorted(labels - lang.keys())}")
                require(all(v.strip() for v in lang.values()), "empty translation")
                assets["extra_translations"] = sorted(lang.keys() - labels)
                models.stats["translations"] += len(lang)
            else:
                raise ValueError("unexpected resource type")
        except (ValueError, KeyError, IndexError, AttributeError, TypeError, struct.error, zlib.error) as error:
            errors.append(f"{name}: {error}")

    reached = {asset("models", name) for name in models.parents}
    for name in sorted(pack):
        if "/models/" in name and name not in reached:
            errors.append(f"{name}: model outside the reachable graph")
    assets["unused_sprites"] = sorted(n for n in pack if "/textures/" in n and n.endswith(".png")
                                     and n not in models.textures)
    assets["counts"] = dict(sorted(models.stats.items()))
    assets["resolved_models_including_parents"] = len(models.parents)
    assets["rendered_models"] = len(models.geometry)
    assets["resolved_sprites"] = len(models.textures)

    rewards = {r for r, count in data.rewards.items() if count == 1}
    for rid in sorted(rewards ^ data.recipes):
        errors.append(f"{rid}: missing, duplicate or orphan advancement reward")
    if data.unresolved or len(rewards) != 3383 or data.stats["advancements"] != 3383:
        errors.append("expected all 3,383 recipe rewards to resolve exactly once")
    if data.loot_ids != blocks or data.loot_exceptions:
        errors.append("expected a correctly linked loot table for every block")
    hidden = {MOD + ":" + item for item in ("leaves_def", "log_def", "nether_def", "vbp_title")}
    if items - data.results != hidden:
        errors.append("unexpected items without a recipe result")
    server = {
        "counts": dict(sorted(data.stats.items())),
        "tags": data.tag_counts, "release_loot_mismatches": data.loot_exceptions,
        "linked_recipes": len(rewards), "unresolved_upstream_rewards": data.unresolved,
        "blocks_without_own_loot_table": sorted(blocks - data.loot_ids),
        "items_without_recipe_result": sorted(items - data.results),
    }
    return {"files": len(pack), "fingerprint": fingerprint(pack), "assets": assets, "data": server,
            "errors": errors}


def negative_tests(pack: Pack, vanilla: Pack, expected: dict, baseline: dict) -> list:
    """Use an isolated copy in memory. Exercise the same validator without touching a game."""
    altered = pack.copy()
    tests = []

    def damage(path, token, change):
        data = parse(altered[path])
        change(data)
        altered[path] = encode(data)
        tests.append((path, token))

    block = f"assets/{MOD}/models/block/"
    states = f"assets/{MOD}/blockstates/"
    recipe = f"data/{MOD}/recipe/"
    damage(block + "sand_slab.json", "missing texture", lambda d: d["textures"].update(side="minecraft:block/missing"))
    damage(block + "sand_stairs.json", "texture alias", lambda d: d["textures"].update(side="#side"))
    damage(block + "oak_wood_stairs.json", "missing model", lambda d: d.update(parent=MOD + ":block/missing"))
    damage(block + "oak_wood_slab.json", "parent cycle", lambda d: d.update(parent=MOD + ":block/oak_wood_slab"))
    damage(states + "redstone_ore_slab.json", "incomplete", lambda d: d["variants"].pop("type=top"))
    damage(states + "oak_wood_fence.json", "parts", lambda d: d["multipart"].pop())
    damage(recipe + "sand_stairs.json", "unknown item", lambda d: d["result"].update(id=MOD + ":no_item"))
    damage(recipe + "sand_slab.json", "invalid result count", lambda d: d["result"].update(count=0))
    damage(f"data/{MOD}/loot_table/blocks/stone_door.json", "loot state predicate",
           lambda d: d["pools"][0]["entries"][0]["conditions"][0]["properties"].update(half="upper"))
    damage("data/minecraft/tags/block/walls.json", "unknown block tag member",
           lambda d: d["values"].append(MOD + ":no_block"))
    damage(f"data/{MOD}/advancement/recipes/decorations/sand_slab.json", "invalid recipe reward",
           lambda d: d["rewards"].update(recipes=[]))
    old_bug = next(k for k in pack if "/advancement/" in k and k.endswith("black_glazed_terracotta_button_from_smelting.json"))

    def corrupt_reward(d):
        d["criteria"]["has_the_recipe"]["conditions"]["recipe"] = "minecraft:missing"
        d["rewards"]["recipes"] = ["minecraft:missing"]

    damage(old_bug, "unresolved recipe reward", corrupt_reward)
    damage(f"data/{MOD}/loot_table/blocks/cut_copper_door.json", "unexpected loot item",
           lambda d: d["pools"][0]["entries"][0].update(name=MOD + ":waxed_cut_copper_door"))
    altered[RECOVERY] = altered[RECOVERY].replace(b"run recipe give @s ", b"run recipe give @a ", 1)
    tests.append((RECOVERY, "incorrect player recovery commands"))
    damage(f"assets/{MOD}/textures/block/magma_trapdoor.png.mcmeta", "invalid frame",
           lambda d: d["animation"].update(frames=[4]))
    damage(LANG, "missing translations", lambda d: d.pop(f"block.{MOD}.sand_slab"))
    missing = f"assets/{MOD}/models/item/oak_wood_stairs.json"
    del altered[missing]
    tests.append((missing, "missing resource"))
    errors = validate(altered, vanilla, expected, baseline)["errors"]
    results = []
    for path, needle in tests:
        hits = [error for error in errors if needle in error]
        if "/models/block/" in path:
            # The root reference to a failed model may be its blockstate or inventory model.
            hits = [error for error in hits if Path(path).stem in error]
        else:
            # Frame bounds are checked against the associated PNG's dimensions.
            hits = [error for error in hits if path.removesuffix(".mcmeta") in error]
        results.append({"mutation": path, "expected": needle, "caught": bool(hits),
                        "diagnostic": hits[0] if hits else None})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=TARGET)
    parser.add_argument("--vanilla", type=Path, default=VANILLA)
    parser.add_argument("--expected", type=Path, default=EXPECTED)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--negative-tests", action="store_true")
    parser.add_argument("--strict-upstream", action="store_true", help="compatibility flag, unresolved rewards always fail")
    args = parser.parse_args()
    inputs = (target_files(args.target), read_jar(args.vanilla, VANILLA_SHA1),
              parse(args.expected.read_bytes()), frozen_data(args.expected))
    report = validate(*inputs)
    errors = report["errors"]
    if args.negative_tests and not errors:
        results = negative_tests(*inputs)
        report["negative_tests"] = results
        errors.extend(f"missed mutation: {r}" for r in results if not r["caught"])
        print(f"Detected {sum(r['caught'] for r in results)} of {len(results)} negative controls")
    emit(args.report, report)
    print(f"Checked {report['files']} ordinary resource files ({report['fingerprint']})")
    unresolved = len(report["data"]["unresolved_upstream_rewards"])
    print(f"Recipe rewards: {report['data']['linked_recipes']} linked, {unresolved} unresolved in the fixes build")
    for group in ("assets", "data"):
        print(group, json.dumps(report[group]["counts"], sort_keys=True))
    print(f"{len(errors)} errors")
    for message in errors[:25]:
        print(message)
    if errors:
        raise SystemExit(1)
    if args.strict_upstream and unresolved:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
