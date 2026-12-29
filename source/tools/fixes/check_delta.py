"""Compare packaged changes against immutable inputs, including all 567 originally broken links."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixes.overlay import apply, pins
from fixes.recipes import (ADV, BASE, RECIPES, RECOVERY, NS, ORIGINAL_SHA, digest, original_inventory,
                           recovery, require, stale)

BEDROCK_CLASS = NS + "/registry/GeneratedMiscellaneousBlocks.class"
METADATA = {"META-INF/neoforge.mods.toml", "NOTICE.md", "pack.mcmeta"}
PRESERVED = {
    "assets/": "be1e9c28a1d18d1e5268eeb3317f326d1f25c864751266e54c95ad273eec7954",
    "data/neoforge/": "f3e2473afe6390c970fc8d6045b37093612e5c4271b7fac79108fcdd2dbd22ab",
    "data/minecraft/": "710dda54a553de3c41ded78c548aa99d4907e29981be80a2ec5e6dfdcbebb820",
}


def archive(path):
    with ZipFile(path) as f:
        require(len(set(f.namelist())) == len(f.namelist()), "Duplicate JAR entry")
        return {n: f.read(n) for n in sorted(f.namelist()) if not n.endswith("/")}


def namespace(data):
    return {n: raw for n, raw in data.items()
            if n.startswith((RECIPES, ADV, BASE + "loot_table/", BASE + "function/"))}


def compare(previous, current):
    require(digest(previous.read_bytes()) == ORIGINAL_SHA, "Incorrect original 2.1.0 JAR")
    before = archive(previous)
    expected = apply(before)
    prior = {n for n in before if n.startswith(ADV)}
    require(len(prior) == 3381, "Wrong original advancement count")
    for name in sorted(prior):
        a, b = (json.loads(files[name]) for files in (before, current))
        require(a["requirements"] == b["requirements"] and a["criteria"].keys() == b["criteria"].keys(),
                f"Changed an existing player's progress keys in {name}")
    added = sorted(current.keys() - before.keys())
    changed = sorted(n for n in before.keys() & current.keys() if before[n] != current[n])
    missing = sorted(before.keys() - current.keys())
    require(not missing and current.keys() == expected.keys(), "Unexpected file additions or removals")
    allowed = METADATA | {BEDROCK_CLASS}
    extra = {n for n in expected if expected[n] != current[n]}
    require(extra == allowed, f"Unexpected changes outside of the reviewed data patch {sorted(extra ^ allowed)[:10]}")
    require(set(added + changed) == pins().keys() | allowed, "Different repair scope")
    return dict(progress_preserved=len(prior), original_sha256=ORIGINAL_SHA, added=added, changed=changed, removed=missing,
                byte_identical=len(before) - len(changed), changed_classes=[BEDROCK_CLASS])


def audit(current):
    original = original_inventory()
    manifest = namespace(original) | pins()
    actual = {name: digest(b) for name, b in namespace(current).items()}
    changes = sorted(k for k in manifest.keys() | actual.keys() if manifest.get(k) != actual.get(k))
    require(not changes, f"Unexpected data or missing repair {changes[:8]}")
    for prefix, checksum in PRESERVED.items():
        payload = "".join(digest(b) + "  " + n + "\n" for n, b in sorted(current.items()) if n.startswith(prefix))
        require(digest(payload.encode()) == checksum, f"Unrelated edits under {prefix}")
    recipes = {NS + ":" + Path(n).stem: json.loads(b) for n, b in current.items() if n.startswith(RECIPES)}
    advancements = {n: json.loads(b) for n, b in current.items() if n.startswith(ADV)}
    old = stale()
    require(len(recipes) == len(advancements) == 3383 and old.keys() <= advancements.keys(),
            "Missing recipes or advancements")
    seen = set()
    corrected = Counter()
    for path, adv in advancements.items():
        key = NS + ":" + Path(path).stem
        require(key in recipes and key not in seen, f"Missing or duplicate advancement target {key}")
        seen.add(key)
        require(adv["rewards"]["recipes"] == [key] and adv["criteria"]["has_the_recipe"] == {
            "conditions": {"recipe": key}, "trigger": "minecraft:recipe_unlocked"}, f"Broken link {key}")
        if path in old:
            reverted = current[path].replace(json.dumps(key).encode(), json.dumps(old[path]).encode())
            require(digest(reverted) == original[path], "Unrelated changes to advancement " + path)
            corrected[recipes[key]["type"]] += 1
    require(corrected == {"minecraft:crafting_shaped": 144, "minecraft:crafting_shapeless": 144,
                          "minecraft:smelting": 261, "minecraft:blasting": 18}, f"Incomplete fixes {corrected}")
    require(current[RECOVERY] == recovery(), "Wrong recovery function")
    return dict(linked=len(seen), repaired_by_type=dict(corrected), repaired=len(old),
                fixed_ids=sorted(NS + ":" + Path(p).stem for p in old), outstanding=0,
                unchanged_namespaces=PRESERVED, recovery_commands=len(current[RECOVERY].splitlines()) - 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    current = archive(args.jar)
    summary = audit(current)
    if args.original:
        summary["delta"] = compare(args.original, current)
    summary.update(matches=True, sha256=digest(args.jar.read_bytes()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print("Linked", summary["linked"], "repaired", summary["repaired"], "unresolved", summary["outstanding"])
    print("Repaired by type", summary["repaired_by_type"])
    if args.original:
        print("Full original comparison", {k: len(v) for k, v in summary["delta"].items() if isinstance(v, list)})


if __name__ == "__main__":
    main()
