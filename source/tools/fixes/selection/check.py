#!/usr/bin/env python3
"""Audit fixed recipe inputs, actual manager choices, reachability and recipe competitions."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
from pathlib import Path
import sys
from zipfile import BadZipFile

from overlap import external, intersections
from recipe_facts import (
    ADDED, CHANGED, FABRIC, GLASS, HIDDEN, MANIFEST, MC, MOD, ORIGINAL, ROOT, SIBLINGS, TERRA,
    VANILLA, compare, files, frozen, json_bytes, original, parse, product, replacements, require, sha256,
)


def resources(raw, hashes, old_jar=None):
    actual = {key: sha256(value) for key, value in raw.items()}
    compare("Recipe IDs", dict.fromkeys(hashes.keys() | ADDED), dict.fromkeys(actual))
    changed = {key for key in hashes if hashes[key] != actual[key]}
    compare("Changed recipe IDs", dict.fromkeys(CHANGED), dict.fromkeys(changed))
    current = {key: parse(value) for key, value in raw.items()}
    old = original(current, hashes, old_jar)
    compare("Replacement definitions", replacements(old), {k: current[k] for k in CHANGED | ADDED})
    return {k: product(v) for k, v in old.items()}, {k: product(v) for k, v in current.items()}


def samples(rows):
    # The probe cycles every slot in parallel. Lengths come from the actual recipe definitions.
    return {f"{key}#{i}": key for key, row in rows.items()
            for i in range(max(map(len, row["ingredients"])))}


def predictions(old, current, fabric):
    before, after = samples(old), samples(current)
    require(before.keys() == fabric.keys(), "Original ingredient variants and Fabric samples disagree")
    require(len(before) == 7797 and len(after) == 7559, "Recipe sample totals changed")
    require({target for k, target in before.items() if len(fabric[k]) > 1} == CHANGED | SIBLINGS,
            "Original competition set changed")
    expected = {}
    counts = Counter()
    for sample, key in after.items():
        if key in ADDED:
            counts["added"] += 1
            expected[sample] = [key]
        elif key in CHANGED:
            counts["replaced"] += 1
            expected[sample] = [key]
        else:
            previous = fabric[sample]
            if key in SIBLINGS:
                counts["unchanged_with_competitor_removed"] += 1
                expected[sample] = [match for match in previous if match not in CHANGED]
            else:
                counts["identical_to_fabric"] += 1
                expected[sample] = previous
        require(expected[sample] == [key], f"Ambiguous expected selection for {sample}")
    return expected, dict(counts)


def check_observations(expected, actual):
    compare("Live manager selections", expected, actual)
    return {row[0] for row in actual.values()}


def closure(rows, items, allowed=None):
    """Least fixed point with unlimited vanilla inputs. Each witness uses strictly earlier outputs."""
    witnesses = {}
    rounds = []
    for key, row in rows.items():
        for item in [row["item"], *(v for slot in row["ingredients"] for v in slot)]:
            require(item.startswith(MC) or item in items, f"Unknown mod item {item} in {key}")
    while True:
        step = {}
        for key in sorted(rows):
            row = rows[key]
            result = row["item"]
            if result.startswith(MC) or result in witnesses or result in step or (allowed is not None and key not in allowed):
                continue
            used = []
            for slot in row["ingredients"]:
                if not slot:
                    continue
                match = next((v for v in slot if v.startswith(MC) or v in witnesses), None)
                if match is None:
                    break
                used.append(match)
            else:
                step[result] = {"depth": len(rounds)+1, "recipe": key, "inputs": used}
        if not step:
            break
        witnesses.update(step)
        rounds.append(len(step))
    return {"reachable": len(witnesses), "unreachable": sorted(items - witnesses.keys()),
            "items_added_per_round": rounds}, witnesses


def reachability(old, current, items, fabric, winners):
    before, old_proof = closure(old, items)
    previous, _ = closure(old, items, {row[0] for row in fabric.values()})
    require(len(before["unreachable"]) == 22 and len(previous["unreachable"]) == 36,
            "Original dependency closure differs")
    now, proof = closure(current, items)
    report = {"fabric_all": before, "fabric_sample_winners": previous, "fixed_all": now}
    if winners is not None:
        selected, _ = closure(current, items, winners)
        require(selected == now, "The live winning recipes lose some dependency chains")
        report["fixed_sample_winners"] = selected
    report["newly_unreachable"] = sorted(set(now["unreachable"]) - set(before["unreachable"]))
    report["newly_reachable"] = sorted(set(before["unreachable"]) - set(now["unreachable"]))
    report["without_producer"] = sorted(items - {row["item"] for row in current.values()})
    require(set(now["unreachable"]) == HIDDEN, f"Unexpected unreachable items {now['unreachable']}")
    require(set(report["without_producer"]) == HIDDEN, "Producer set changed")

    def blocked(rows, reached):
        # Even recipes producing vanilla items need an obtainable input for every occupied slot.
        return sorted(key for key, row in rows.items() if any(
            slot and not any(v.startswith(MC) or v in reached for v in slot)
            for slot in row["ingredients"]))

    report["fabric_blocked_recipes"] = blocked(old, old_proof)
    report["fixed_blocked_recipes"] = blocked(current, proof)
    report["fixed_unavailable_alternatives"] = sorted({
        item for row in current.values() for slot in row["ingredients"] for item in slot
        if not item.startswith(MC) and item not in proof})
    require(not report["fixed_blocked_recipes"] and not report["fixed_unavailable_alternatives"],
            f"Unreachable ingredient choices {report['fixed_unavailable_alternatives']}")
    return report, proof


def competitions(old, current, fabric, others):
    pairs = {tuple(sorted(row)) for row in fabric.values() if len(row) > 1}
    require(len(pairs) == 47, "Expected 47 original competing pairs")
    baseline = pairs if others else {pair for pair in pairs if all(k.startswith(MOD) for k in pair)}
    found = intersections(old, others)
    require(found == baseline, f"Original competition mismatch {sorted(found ^ baseline)}")
    remaining = intersections(current, others)
    require(not remaining, f"New or unresolved recipe competitions {sorted(remaining)}")
    return {"external_standard_recipes_checked": len(others), "original_static_pairs": sorted(found),
            "fixed_static_pairs": sorted(remaining), "new_static_pairs": sorted(remaining - found)}


def audit(args):
    hashes, items, fabric = frozen()
    raw = files(ROOT / "port/src/main/resources")
    old, current = resources(raw, hashes, args.old_jar)
    evidence = {"original_recipe_manifest": MANIFEST, "original_fabric_selections_plaintext": FABRIC,
                "current_recipe_sha256_map": sha256(json_bytes({k: sha256(v) for k, v in raw.items()}, True))}
    if args.old_jar:
        evidence["original_jar"] = ORIGINAL
    if args.jar:
        compare("Packaged recipes", {k: sha256(v) for k, v in raw.items()},
                {k: sha256(v) for k, v in files(args.jar).items()})
        evidence["fixed_jar"] = sha256(args.jar.read_bytes())
    tags = None
    if args.server_data:
        data = args.server_data.read_bytes()
        observed = parse(data)
        compare("Loaded recipe data", current, observed["recipes"])
        tags = observed["tags"]["item"]
        evidence["loaded_server_data"] = sha256(data)
    others = {}
    if args.minecraft:
        others = external(args.minecraft, args.neoforge, tags)
        evidence.update(minecraft=sha256(args.minecraft.read_bytes()), neoforge=sha256(args.neoforge.read_bytes()))
    expected, breakdown = predictions(old, current, fabric)
    winners = None
    if args.selection:
        data = args.selection.read_bytes()
        winners = check_observations(expected, parse(data))
        require(winners == current.keys(), "Sample coverage missed live recipe IDs")
        evidence["live_manager_selections"] = sha256(data)
    symbolic = competitions(old, current, fabric, others)
    graph, proof = reachability(old, current, items, fabric, winners)
    if args.proof:
        encoded = json_bytes(proof, True)
        args.proof.parent.mkdir(parents=True, exist_ok=True)
        args.proof.write_bytes(gzip.compress(encoded, mtime=0))
        evidence["witnesses_plaintext"] = sha256(encoded)
    return {
        "passed": True, "mode": "static" if args.static_only else "runtime",
        "sha256": evidence,
        "recipes": {
            "original": len(old), "fixed": len(current), "byte_identical": len(old.keys() - CHANGED),
            "changed_vanilla_conflicts": sorted(MOD + name for name in VANILLA),
            "changed_direct_glass_buttons": sorted(MOD + name for name in GLASS),
            "changed_direct_terracotta": sorted(MOD + name for name in TERRA), "added": sorted(ADDED),
            "unchanged_lost_competitor": sorted(SIBLINGS),
        },
        "samples": {
            "fabric": len(fabric), "fabric_ambiguous": sum(len(v) > 1 for v in fabric.values()),
            "fabric_replaced_inputs": sum(k.split("#")[0] in CHANGED for k in fabric),
            "fixed_expected": len(expected), "fixed_breakdown": breakdown,
            "live_single_match_rows": None if winners is None else len(expected),
            "live_unique_winners": None if winners is None else len(winners),
            "live_multi_match_rows": None if winners is None else 0,
        },
        "competitions": symbolic, "dependencies": graph,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    run = parser.add_mutually_exclusive_group(required=True)
    run.add_argument("--static-only", action="store_true", help="Skip the live manager comparison")
    run.add_argument("--selection", type=Path, help="vbpqa-selection.json from this build")
    parser.add_argument("--server-data", type=Path, help="Compare all observed recipe products, ingredients and dimensions")
    parser.add_argument("--old-jar", type=Path, help="Additionally check the original NeoForge 2.1.0 JAR")
    parser.add_argument("--jar", type=Path, help="Additionally compare the fixed production JAR")
    parser.add_argument("--minecraft", type=Path, help="Local Minecraft 1.21.1 client JAR for external recipe checks")
    parser.add_argument("--neoforge", type=Path, help="Local NeoForge 21.1.269 universal JAR for external recipe checks")
    parser.add_argument("--proof", type=Path, help="Optional per-item witness map, gzip-compressed JSON")
    parser.add_argument("--out", type=Path, required=True, help="JSON report")
    args = parser.parse_args()
    if bool(args.minecraft) != bool(args.neoforge):
        parser.error("Provide --minecraft and --neoforge together")
    try:
        report = audit(args)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, BadZipFile) as error:
        report = {"passed": False, "error": str(error)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(json_bytes(report))
    if not report["passed"]:
        print(report["error"], file=sys.stderr)
        return 1
    samples = report["samples"]
    reached = report["dependencies"]["fixed_all"]
    live = "no live sample supplied" if args.static_only else f"{samples['live_single_match_rows']} observed single matches"
    print(f"PASS {report['mode']}. {report['recipes']['fixed']} recipes, "
          f"{samples['fixed_expected']} expected samples, {live}, "
          f"{report['competitions']['external_standard_recipes_checked']} external standard recipes checked, "
          f"zero static overlaps, {reached['reachable']} reachable mod items, "
          f"{len(reached['unreachable'])} hidden exceptions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
