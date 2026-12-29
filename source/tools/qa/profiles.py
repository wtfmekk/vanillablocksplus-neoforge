"""Check interaction descriptors and ordered recipe matches against the published Fabric build."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINNED = {
    "descriptors": "fa08277fac9a7f82547e8a3fe75a21583d058b7c51a3ffaeb8327281c581e5b2",
    "recipes": "df54c951d572c69e72a56e205ccdb2fdb89250fd8cf76b52e540d2135fe48c81",
}


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def audit(sample, actual, fixed=False):
    data = gzip.decompress((HERE / sample / "fabric.json.gz").read_bytes())
    if sha256(data).hexdigest() != PINNED[sample]:
        raise ValueError(f"Damaged {sample} reference")
    reference = json.loads(data)
    if fixed and sample == "recipes":
        # The original fixture is immutable. Apply only the independently specified recipe deltas.
        import sys
        sys.path.insert(0, str(HERE.parent / "fixes/selection"))
        from check import files, frozen, predictions, resources, ROOT
        old, new = resources(files(ROOT / "port/src/main/resources"), frozen()[0])
        reference, _ = predictions(old, new, reference)
    errors = []
    for key in sorted(reference.keys() | actual.keys()):
        if key not in actual or key not in reference or encode(reference[key]) != encode(actual[key]):
            errors.append({"id": key, "fabric": reference.get(key), "observed": actual.get(key)})
    return {"expected": len(reference), "actual": len(actual), "differences": errors,
            "fabric_sha256": PINNED[sample], "expected_sha256": sha256(encode(reference)).hexdigest(), "sha256": sha256(encode(actual)).hexdigest(),
            "matches": not errors and len(reference) == len(actual)}


def reachability(products, recipe_ids, all_items):
    # Grant all vanilla inputs. Ignore loot, commands, quantity, trades and other mods.
    available = set()
    while True:
        before = len(available)
        for key in recipe_ids:
            recipe = products[key]
            slots = recipe["ingredients"]
            if all(not slot or any(item.startswith("minecraft:") or item in available for item in slot) for slot in slots):
                available.add(recipe["item"])
        if len(available) == before:
            return sorted(all_items - available)


def details(descriptors, choices, data):
    inputs = {key.rsplit("#", 1)[0] for key in choices}
    selected = {v[0] for v in choices.values()}
    overlaps = sorted({tuple(v) for v in choices.values() if len(v) > 1})
    versus_vanilla = [pair for pair in overlaps if any(k.startswith("minecraft:") for k in pair)]
    summary = {
        "wood_descriptors": sum("wood" in d for d in descriptors.values()),
        "distinct_block_set_names": len({d["type"] for d in descriptors.values()}),
        "distinct_wood_names": len({d["wood"] for d in descriptors.values() if "wood" in d}),
        "button_durations": dict(Counter(d["ticks"] for d in descriptors.values() if "ticks" in d)),
        "recipes": len(inputs), "samples": len(choices), "overlap_sets": len(overlaps),
        "samples_with_multiple_matches": sum(len(seq) > 1 for seq in choices.values()),
        "target_was_not_first": sum(key.rsplit("#", 1)[0] != seq[0] for key, seq in choices.items()),
        "overlaps_in_first_match_order": overlaps,
        "vanilla_competitions": len(versus_vanilla),
        "vanilla_first": sum(pair[0].startswith("minecraft:") for pair in versus_vanilla),
        "never_first_in_samples": sorted(inputs - selected),
    }
    if data is not None:
        recipes = data["recipes"]
        if set(recipes) != inputs:
            raise ValueError("Selection IDs differ from loaded mod recipes")
        items = set((HERE.parent / "parity/items.txt").read_text().splitlines())
        summary["unreachable_from_recipes_alone"] = reachability(recipes, inputs, items)
        summary["unreachable_using_only_sample_winners"] = reachability(recipes, inputs & selected, items)
        summary["no_product"] = sorted(items - {r["item"] for r in recipes.values()})
        summary["same_result_mod_overlaps"] = sum(
            len({(recipes[key]["item"], recipes[key]["count"]) for key in pair}) == 1
            for pair in overlaps if pair not in versus_vanilla)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--descriptors", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--server-data", type=Path, help="loaded server_data-<phase>.json for additional dependency analysis")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    descriptors, selection = (json.loads(p.read_bytes()) for p in [args.descriptors, args.selection])
    results = {"descriptors": audit("descriptors", descriptors), "recipes": audit("recipes", selection, fixed=True)}
    results["matches"] = all(d["matches"] for d in results.values())
    if results["matches"]:
        results["details"] = details(descriptors, selection,
                                     json.loads(args.server_data.read_bytes()) if args.server_data else None)
    args.out.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print("Matches", results["matches"], "descriptors", len(descriptors), "input samples", len(selection))
    return 0 if results["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
