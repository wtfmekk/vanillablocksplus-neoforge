#!/usr/bin/env python3
"""Freeze recipe, loot and direct + transitive tag expectations independently from the port."""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixes.overlay import apply as apply_fixes

from packs import (EXPECTED, MOD, RELEASE, RELEASE_SHA512, VANILLA, VANILLA_SHA1,
                   Pack, emit, parse, read_jar, require)


def ids(files: Pack, domain: str, namespace: str = MOD) -> list[str]:
    prefix = f"data/{namespace}/{domain}/"
    return sorted(namespace + ":" + name.removeprefix(prefix).removesuffix(".json")
                  for name in files if name.startswith(prefix) and name.endswith(".json"))


def tag_expectations(release: Pack, vanilla: Pack, kind: str) -> dict:
    """Expand nested vanilla references after adding mod tag contributions, e.g. walls -> pickaxe."""
    tags = {}
    direct = {}
    for pack in (vanilla, release):
        for name, raw in sorted(pack.items()):
            if not name.startswith("data/") or f"/tags/{kind}/" not in name:
                continue
            _, namespace, domain, resource, path = name.split("/", 4)
            if namespace not in ("minecraft", MOD) or domain != "tags" or resource != kind:
                continue
            key = namespace + ":" + path.removesuffix(".json")
            data = parse(raw)
            if data.get("replace"):
                tags[key] = []
            tags.setdefault(key, []).extend(data["values"])
            if pack is release:
                direct[key] = sorted(set(data["values"]))

    @lru_cache(None)
    def expand(key: str) -> set:
        out = set()
        for value in tags[key]:
            if isinstance(value, dict):
                value = value["id"]
            if value.startswith("#"):
                out.update(expand(value[1:]))
            elif value.startswith(MOD + ":"):
                out.add(value)
        return out

    merged = {key: sorted(expand(key)) for key in sorted(tags) if expand(key)}
    return {"direct_additions": direct, "effective_mod_members": merged}


def inventory(release: Pack, vanilla: Pack, expected: dict) -> dict:
    recipes = ids(release, "recipe")
    drops = ids(release, "loot_table/blocks")
    results = set()
    types = Counter()
    for name, raw in sorted(release.items()):
        if name.startswith(f"data/{MOD}/recipe/"):
            d = parse(raw)
            results.add(d["result"]["id"])
            types[d["type"]] += 1
    require(len(recipes) == 3383 and len(drops) == 2810, "unexpected fixes inventory")
    return {
        "release_sha512": RELEASE_SHA512,
        "vanilla_sha1": VANILLA_SHA1,
        "expected_recipe_ids": recipes,
        "expected_tag_members": {kind: tag_expectations(release, vanilla, kind) for kind in ("block", "item")},
        "expected_block_loot_ids": drops,
        "recipe_types": dict(sorted(types.items())),
        "blocks_without_own_loot_table": sorted(set(expected["blocks"]) - set(drops)),
        "items_without_recipe_result": sorted(set(expected["items"]) - results),
    }


def stale_rewards(release: Pack, vanilla: Pack) -> dict:
    """Only accept the specific missing namespace bug in the digest-verified release."""
    missing = {}
    for name, raw in sorted(release.items()):
        if not name.startswith(f"data/{MOD}/advancement/"):
            continue
        advancement = parse(raw)
        key, = advancement["rewards"]["recipes"]
        trigger = advancement["criteria"]["has_the_recipe"]["conditions"]["recipe"]
        require(key == trigger, f"inconsistent reward {name}")
        path = Path(name).stem
        require(f"data/{MOD}/recipe/{path}.json" in release, f"orphan advancement {name}")
        if key == "minecraft:" + path:
            require(f"data/minecraft/recipe/{path}.json" not in vanilla, f"real vanilla target {key}")
            missing[name] = key
        else:
            require(key == MOD + ":" + path, f"unrecognized reward {key} in {name}")
    require(len(missing) == 567, f"unexpected release issue count {len(missing)}")
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=RELEASE)
    parser.add_argument("--vanilla", type=Path, default=VANILLA)
    parser.add_argument("--expected", type=Path, default=EXPECTED)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--stale-rewards", type=Path)
    args = parser.parse_args()
    release = read_jar(args.release, RELEASE_SHA512)
    vanilla = read_jar(args.vanilla, VANILLA_SHA1)
    require(len(ids(release, "recipe")) == 3381 and len(ids(release, "loot_table/blocks")) == 2617,
            "release inventory changed")
    manifest = inventory(apply_fixes(release), vanilla, parse(args.expected.read_bytes()))
    emit(args.report, manifest)
    omissions = stale_rewards(release, vanilla)
    emit(args.stale_rewards, omissions)
    print("Unresolved release advancement rewards:", len(omissions))
    print("Verified fixes recipe types:", manifest["recipe_types"])
    for kind, section in manifest["expected_tag_members"].items():
        for key, members in section["direct_additions"].items():
            print(kind, key, "direct unique", len(members),
                  "effective mod members", len(section["effective_mod_members"].get(key, ())))
    print("No own loot table:", len(manifest["blocks_without_own_loot_table"]))
    print("No recipe result:", len(manifest["items_without_recipe_result"]))


if __name__ == "__main__":
    main()
