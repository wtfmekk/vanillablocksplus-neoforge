#!/usr/bin/env python3
"""Verify seven observed client snapshots from the disposable server arena, including the actual placed cells."""
import argparse
from pathlib import Path
import re
import sys

from check import audit
from common import EXPECTED, NAMESPACE, ROOT, json_bytes, read_json, sha256
from compare import diff
sys.path.insert(0, str(ROOT / "tools/qa"))
import fixture

# Each phase sees a 33 x 17 x 33 area around the player. The independent server fixture supplies its expectations.
CAMERA_X = {"initial": 0, "creative": 0, "acted": 6, "desert": 14, "jungle": 14, "reloaded": 14, "synced": 6}
TINTED = {(x, -60, 0): "foliage" if x < 15 else "grass" for x in range(12, 17)}


def parse(source, observed):
    pattern = r"Block\{([^}]+)\}" if observed else r"([^\[]+)"
    match = re.fullmatch(pattern + r"(?:\[([^]]*)\])?", source)
    if not match:
        raise ValueError(f"Invalid block description {source}")
    identifier, props = match.groups()
    return identifier, dict(pair.split("=", 1) for pair in props.split(",")) if props else {}


def check_cells(phase, sample, errors):
    changed = phase not in {"initial", "creative"}
    expected = fixture.expected(stripped=changed, interacted=changed)
    center = sample["biomes"]["registry/minecraft:plains"]["position"]
    diff(phase + ".cameraX", CAMERA_X[phase], center[0], errors)
    in_range = {
        pos: parse(fixture.id_of(source), False)
        for pos, source in expected.items() if fixture.id_of(source).startswith(NAMESPACE)
        and all(abs(origin - cell) <= limit for origin, cell, limit in zip(center, pos, (16, 8, 16)))
    }
    found = {tuple(record["position"]): record for record in sample["nearby"]}
    diff(phase + ".uniquePositions", len(sample["nearby"]), len(found), errors)
    for pos in sorted(found.keys() | in_range.keys()):
        route = phase + ".cell." + ",".join(map(str, pos))
        if pos not in found:
            errors.append({"path": route, "missing": in_range[pos]})
        elif pos not in in_range:
            errors.append({"path": route, "extra": found[pos]})
        else:
            wanted_id, wanted_fields = in_range[pos]
            item = found[pos]
            name, fields = parse(item["state"], True)
            diff(route + ".id", wanted_id, item["id"], errors)
            diff(route + ".state", wanted_id, name, errors)
            for key, value in wanted_fields.items():
                diff(route + "." + key, value, fields.get(key), errors)
    observed_tints = {}
    biome = "desert" if phase == "desert" else "jungle" if phase in {"jungle", "reloaded", "synced"} else "plains"
    key = "minecraft:" + biome
    colors = sample["biomes"].get("loaded/" + key, {})
    for pos, kind in TINTED.items():
        item = found.get(pos, {})
        label = item.get("id", str(pos))
        diff(phase + "." + label + ".biome", key, item.get("biome"), errors)
        diff(phase + "." + label + ".tint", colors.get(kind), item.get("tint"), errors)
        observed_tints[label] = item.get("tint")
    return {"camera": center, "expected": len(in_range), "observed": len(found), "biome": key,
            "tints": observed_tints, "propertiesChecked": sum(len(fields) for _, fields in in_range.values())}


def sequence(directory):
    expected = read_json(EXPECTED)
    errors = []
    phases = {}
    last = None
    for phase in CAMERA_X:
        file = directory / f"client-{phase}.json"
        sample = read_json(file)
        result = audit(sample, expected, creative=phase != "initial", multiplayer=True,
                       loaded_biomes=2 if phase in {"desert", "jungle", "reloaded"} else 1)
        result["sha256"] = sha256(file.read_bytes())
        result["world"] = check_cells(phase, sample, errors)
        if not result["matches"]:
            errors.append({"path": phase, "sampleErrors": len(result["errors"])})
        if phase == "creative":
            ui = sample["creative"]
            for key in ("screenOpen", "pageContainsVbp"):
                diff(phase + "." + key, True, ui.get(key), errors)
            diff("creative.visibleItems", expected["creative"]["vbp"], ui.get("visibleItems"), errors)
            diff("creative.visibleSlots", expected["creative"]["vbp"][:45], ui.get("visibleSlots"), errors)
        if last:
            diff(phase + ".newSample", True, sample["sequence"] > last["sequence"], errors)
            if phase == "reloaded":
                diff("resourceReload.newBake", True, sample["modelGeneration"] > last["modelGeneration"], errors)
            for key in ("blocks", "items", "dataMaps", "blockFallbacks", "itemColors", "adjacency"):
                if sample[key] != last[key]:
                    diff(phase + ".unchanged." + key, last[key], sample[key], errors)
        phases[phase] = result
        last = sample
    desert, jungle = (phases[phase]["world"]["tints"] for phase in ("desert", "jungle"))
    for name in sorted(desert):
        diff("twoBiomes." + name, True, desert[name] != jungle.get(name), errors)
    return {"matches": not errors, "errors": errors, "samples": phases,
            "fixtureSha256": sha256(Path(fixture.__file__).read_bytes()),
            "cellComparisons": sum(sample["world"]["expected"] for sample in phases.values()),
            "propertyComparisons": sum(sample["world"]["propertiesChecked"] for sample in phases.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = sequence(args.directory)
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_bytes(json_bytes(result))
        print(f"matches={result['matches']}, cells={result['cellComparisons']}, properties={result['propertyComparisons']}, "
              f"differences={len(result['errors'])}, report={args.out}")
    else:
        sys.stdout.buffer.write(json_bytes(result))
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
