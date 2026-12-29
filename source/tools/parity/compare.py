#!/usr/bin/env python3
"""Diff a registry export against the frozen Fabric 2.1.0 source and optional runtime defaults."""

import argparse
from collections import Counter
import math
from pathlib import Path

from common import EXPECTED, HASHES, HERE, id_bytes, json_bytes, read_json, require, sha256

OBSERVED = HERE / "fabric/observed.json"
# Only rename vanilla classes. All custom classes keep their original names.
FAMILIES = {
    "StairBlock": "StairsBlock", "TrapDoorBlock": "TrapdoorBlock",
    "WeatheringCopperStairBlock": "OxidizableStairsBlock", "WeatheringCopperSlabBlock": "OxidizableSlabBlock",
    "WeatheringCopperDoorBlock": "OxidizableDoorBlock", "WeatheringCopperTrapDoorBlock": "OxidizableTrapdoorBlock",
    # Fabric 1.21.1 intermediary -> Yarn 1.21.1+build.3
    "class_2482": "SlabBlock", "class_2440": "PressurePlateBlock", "class_2354": "FenceBlock",
    "class_2349": "FenceGateBlock", "class_2323": "DoorBlock", "class_2510": "StairsBlock",
    "class_2533": "TrapdoorBlock", "class_2544": "WallBlock", "class_5814": "OxidizableStairsBlock",
    "class_5813": "OxidizableSlabBlock", "class_8927": "OxidizableTrapdoorBlock",
    "class_8925": "OxidizableDoorBlock", "class_2248": "Block", "class_2269": "ButtonBlock",
}


def registry(expected, actual):
    missing, extra = set(expected) - set(actual), set(actual) - set(expected)
    duplicates = sorted(key for key, count in Counter(list(actual)).items() if count > 1)
    return {"expected": len(expected), "actual": len(set(actual)), "sha256": sha256(id_bytes(actual)),
            "missing": sorted(missing), "extra": sorted(extra), "duplicates": duplicates}


def diff(path, expected, actual, errors):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(expected.keys() | actual.keys()):
            name = path + "." + key
            if key not in expected:
                errors.append({"path": name, "extra": actual[key]})
            elif key not in actual:
                errors.append({"path": name, "missing": expected[key]})
            else:
                diff(name, expected[key], actual[key], errors)
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            errors.append({"path": path + ".length", "expected": len(expected), "actual": len(actual)})
        for i, (e, a) in enumerate(zip(expected, actual)):
            diff(f"{path}[{i}]", e, a, errors)
        for i in range(len(actual), len(expected)):
            errors.append({"path": f"{path}[{i}]", "missing": expected[i]})
        for i in range(len(expected), len(actual)):
            errors.append({"path": f"{path}[{i}]", "extra": actual[i]})
    elif isinstance(expected, float) and type(actual) in (int, float):
        if not math.isclose(expected, actual, rel_tol=1e-7, abs_tol=1e-8):
            errors.append({"path": path, "expected": expected, "actual": actual})
    elif type(expected) is not type(actual) or expected != actual:
        errors.append({"path": path, "expected": expected, "actual": actual})


def compare(actual, expected, observed=None):
    require(isinstance(actual.get("blocks"), dict), "Expected blocks object")
    require(isinstance(actual.get("items"), list), "Expected items array")
    require(all(isinstance(key, str) for key in actual["items"]), "Invalid item key")
    checks = {"blocks": registry(expected["blocks"], actual["blocks"]),
              "items": registry(expected["items"], actual["items"])}
    errors = []
    for category, table in checks.items():
        table["expected_sha256"] = HASHES[category]
        require(sha256(id_bytes(expected[category])) == HASHES[category], f"Damaged source oracle for {category}")
    common = sorted(expected["blocks"].keys() & actual["blocks"].keys())
    combinations = 0
    for key in common:
        source = expected["blocks"][key]
        entry = actual["blocks"][key]
        require(isinstance(entry, dict), f"Invalid entry for {key}")
        family = entry.get("family")
        path = "blocks." + key
        diff(path + ".family", source["family"], FAMILIES.get(family, family), errors)
        diff(path + ".item", source["item"], entry.get("item"), errors)
        properties = entry.get("properties")
        if isinstance(properties, dict):
            properties = {k: sorted(v) if isinstance(v, list) and all(type(x) is str for x in v) else v
                          for k, v in properties.items()}
        diff(path + ".properties", source["properties"], properties, errors)
        combinations += math.prod(map(len, source["properties"].values()))
        if observed is not None:
            for field in ("defaults", "settings"):
                diff(path + "." + field, observed[key][field], entry.get(field), errors)

    for category in ("mappings", "creative"):
        diff(category, expected[category], actual.get(category), errors)
    # A rename is provable only if the exporter supplies a stable symbol for
    # the unexpected ID. Never guess by spelling or similarity of shapes.
    symbols = {entry["symbol"]: key for key, entry in expected["blocks"].items()}
    renamed = {}
    for key in checks["blocks"]["extra"]:
        symbol = actual["blocks"][key].get("symbol")
        old = symbols.get(symbol)
        if old in checks["blocks"]["missing"]:
            renamed[old] = key
    for category in ("mappings", "creative"):
        entries = actual.get(category, {})
        checks[category] = {
            k: {"expected": len(v), "actual": len(entries[k]) if isinstance(entries, dict)
                and isinstance(entries.get(k), (list, dict)) else None}
            for k, v in expected[category].items()
        }
    passed = all(not checks[k][flag] for k in ("blocks", "items") for flag in ("missing", "extra", "duplicates"))
    return {
        "matches": passed and not errors,
        "checks": checks, "blocks_compared": len(common),
        "source_state_combinations_for_compared_blocks": combinations,
        "runtime_settings_compared": len(common) if observed is not None else 0,
        "renames_by_symbol": renamed,
        "differences": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("--settings", action="store_true", help="also require all Fabric default values and settings")
    parser.add_argument("--out", type=Path, help="write full machine-readable difference report")
    args = parser.parse_args()
    snapshot = read_json(OBSERVED) if args.settings else None
    report = compare(read_json(args.runtime), read_json(EXPECTED), snapshot)
    report["runtime_sha256"] = sha256(args.runtime.read_bytes())
    report["source_manifest_sha256"] = sha256(EXPECTED.read_bytes())
    if snapshot:
        report["settings_manifest_sha256"] = sha256(OBSERVED.read_bytes())
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(json_bytes(report))
        print(f"matches={report['matches']}, blocks={report['checks']['blocks']['actual']}, "
              f"items={report['checks']['items']['actual']}, field differences={len(report['differences'])}, "
              f"report={args.out}")
    else:
        print(json_bytes(report).decode(), end="")
    raise SystemExit(0 if report["matches"] else 1)


if __name__ == "__main__":
    main()
