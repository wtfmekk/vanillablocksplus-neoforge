#!/usr/bin/env python3
"""Check a live QA client sample against the frozen Fabric 2.1.0 inventory."""
import argparse
from collections import Counter
from math import prod
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "parity"))
from common import EXPECTED, HASHES, json_bytes, read_json, sha256
from compare import diff, registry

DEFAULT = -12012264  # 1.21.1 FoliageColors.getDefaultColor, intermediary class_1926.method_8341()
ISSUES = ("missingModels", "missingParticles", "missingSprites", "emptyGeometry", "untranslated",
          "inconsistentColors")
DATA_MAPS = ("stripping", "oxidation", "waxing", "fuel")


def layers(expected):
    return {name: set(expected["client"][name]) for name in ("cutout", "translucent")}


def layer(identifier, sets):
    return next((name for name, ids in sets.items() if identifier in ids), "solid")


def shape(schema):
    return prod(map(len, schema.values()))


def audit(actual, expected, *, creative=False, multiplayer=False, loaded_biomes=1):
    errors = []
    def check(path, want, found):
        diff(path, want, found, errors)

    client = expected["client"]
    sets = layers(expected)
    counts = {key: registry(expected[key], actual[key]) for key in ("blocks", "items")}
    for key, report in counts.items():
        check(key + ".sha256", HASHES[key], report["sha256"])
    for key in ISSUES:
        check(key, [], actual.get(key))
    if multiplayer:
        check("multiplayer", True, actual.get("multiplayer"))
    check("positive model generation", True, actual.get("modelGeneration", 0) >= 1)
    check("positive sample sequence", True, actual.get("sequence", 0) >= 1)
    check("dataMaps", {k: expected["mappings"][k] for k in DATA_MAPS}, actual.get("dataMaps"))
    totals = Counter()
    rendered = Counter()
    for identifier, block in expected["blocks"].items():
        schema = block["properties"]
        variants = shape(schema)
        totals["states"] += variants
        if "waterlogged" in schema:
            totals["waterlogged"] += variants // 2
        if schema.get("half") == ["lower", "upper"]:
            totals["doorHalves"] += variants
        blank = 2 if "up" in schema else 0  # no wall post, no sides, wet and dry
        totals["noPostOrSides"] += blank
        record = actual["blocks"].get(identifier)
        if record is None:
            continue
        label = "blocks." + identifier
        check(label + ".variants", variants, record["variants"])
        expected_layers = {layer(identifier, sets): variants - blank}
        if blank:
            expected_layers["empty"] = blank
        check(label + ".layers", expected_layers, record["layers"])
        for key, value in record["layers"].items():
            if value:
                rendered[key] += 1
    for name, value in totals.items():
        check(name, value, actual.get(name))
    for identifier, record in actual["items"].items():
        translucent = identifier in sets["translucent"] or identifier in expected["standalone"]
        label = "items." + identifier
        check(label + ".variants", 1, record["variants"])
        check(label + ".layers", {"translucentItem" if translucent else "cutoutItem": 1}, record["layers"])
    quads = {}
    for category in ("blocks", "items"):
        quads[category] = sum(entry["quads"] for entry in actual[category].values())
        for identifier, record in actual[category].items():
            check(category + "." + identifier + ".geometry", True, bool(record["sprites"]) and
                  0 <= record["tintedQuads"] <= record["quads"] and record["quads"] > 0)
        tinted = client["grass"] + client["foliage"] if category == "blocks" else client["item"]
        for key in tinted:
            check(category + "." + key + ".tinted", True, actual[category].get(key, {}).get("tintedQuads", 0) > 0)

    check("defaultFoliage", DEFAULT, actual["defaultFoliage"])
    check("itemColors", dict.fromkeys(client["item"], DEFAULT), actual["itemColors"])
    check("blockFallbacks", dict.fromkeys(client["grass"] + client["foliage"], DEFAULT), actual["blockFallbacks"])
    biome_colors = {}
    for name, sample in actual["biomes"].items():
        want = {identifier: sample[category] for category in ("grass", "foliage") for identifier in client[category]}
        check("biomes." + name, want, sample["tints"])
        biome_colors[name] = [sample["grass"], sample["foliage"]]
    registry_keys = {"registry/minecraft:" + k for k in ("plains", "swamp", "badlands", "jungle")}
    check("registry biome fixtures", [], sorted(registry_keys - set(biome_colors)))
    check("distinct grass colors", True, len({colors[0] for colors in biome_colors.values()}) > 1)
    check("distinct foliage colors", True, len({colors[1] for colors in biome_colors.values()}) > 1)
    places = sorted(k for k in biome_colors if k.startswith("loaded/"))
    check("minimum loaded biomes", True, len(places) >= loaded_biomes)

    # Lower red glass slab's east face plus the opposite face of each neighbour.
    east = {"same": False, "different": False, "top": True, "wet": False,
            "stairs": False, "air": True, "door": True, "vanilla": False}
    west = {**east, "stairs": True, "vanilla": True}
    check("adjacency", {"slabTo/" + k: v for k, v in east.items()} |
          {k + "/toSlab": v for k, v in west.items()}, actual["adjacency"])

    ui = actual["creative"]
    check("creative.icon", expected["creative_tab"]["icon"], ui["icon"])
    check("creative.title", True, bool(ui["title"]) and ui["title"] != expected["creative_tab"]["title"])
    # Before the player opens the creative UI its lists may be unpopulated.
    if creative or ui["namespaceSearch"] or ui["screenOpen"]:
        check("creative.vbp", expected["creative"]["vbp"], ui["vbp"])
        check("creative.vbpSearch", expected["creative"]["vbp"], ui["vbpSearch"])
        for name in ("ingredients", "building_blocks"):
            check("creative." + name, sorted(expected["creative"][name]), sorted(ui[name]))
        searchable = set().union(*expected["creative"].values())
        for name in ("searchTab", "namespaceSearch"):
            check("creative." + name, sorted(searchable), sorted(ui[name]))
        check("creative.singleSearch", sorted(i for i in searchable if "oak_leaves_stairs" in i), sorted(ui["singleSearch"]))
    summary = {
        "blocks": counts["blocks"], "items": counts["items"], "states": actual["states"],
        "waterlogged": actual["waterlogged"], "doorHalves": actual["doorHalves"],
        "noPostOrSides": actual["noPostOrSides"], "layersByBlock": dict(rendered), "quads": quads,
        "modelGeneration": actual["modelGeneration"], "sequence": actual["sequence"],
        "issues": {k: len(actual[k]) for k in ISSUES}, "dataMaps": {k: len(v) for k, v in actual["dataMaps"].items()},
        "creative": {k: (len(v) if isinstance(v, list) else v) for k, v in ui.items()},
        "searchChecked": bool(creative or ui["namespaceSearch"] or ui["screenOpen"]),
        "blockTints": len(actual["blockFallbacks"]), "itemTints": len(actual["itemColors"]),
        "biomeColors": biome_colors, "loadedBiomes": places, "adjacentFaces": len(actual["adjacency"]),
        "nearbyBlocks": len(actual["nearby"]), "multiplayer": actual["multiplayer"],
        "errors": errors, "matches": not errors,
    }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--creative", action="store_true", help="require populated client tab and live search indexes")
    parser.add_argument("--multiplayer", action="store_true", help="require non-integrated server observations")
    parser.add_argument("--loaded-biomes", type=int, default=1, help="require at least this many distinct loaded biomes")
    parser.add_argument("--before", type=Path, help="also verify an earlier sample and require a later model bake")
    args = parser.parse_args()
    expected = read_json(EXPECTED)
    sample = read_json(args.sample)
    result = audit(sample, expected, creative=args.creative, multiplayer=args.multiplayer, loaded_biomes=args.loaded_biomes)
    result["sampleSha256"] = sha256(args.sample.read_bytes())
    if args.before:
        before = read_json(args.before)
        previous = audit(before, expected, multiplayer=args.multiplayer)
        result["previous"] = {"sha256": sha256(args.before.read_bytes()), "sequence": before["sequence"],
                              "modelGeneration": before["modelGeneration"], "errors": previous["errors"]}
        for key in ("modelGeneration", "sequence"):
            if before[key] >= sample[key]:
                result["errors"].append({"path": key, "expected": f"> {before[key]}", "actual": sample[key]})
        for key in ("blocks", "items", "blockFallbacks", "itemColors", "dataMaps", "adjacency"):
            diff("reload." + key, before[key], sample[key], result["errors"])
        result["matches"] = not result["errors"] and previous["matches"]
    data = json_bytes(result)
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_bytes(data)
        print(f"matches={result['matches']}, states={result['states']}, search={result['searchChecked']}, "
              f"differences={len(result['errors'])}, report={args.out}")
    else:
        sys.stdout.buffer.write(data)
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
