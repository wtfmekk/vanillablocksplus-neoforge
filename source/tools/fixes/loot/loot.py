#!/usr/bin/env python3
"""Check fixed block drops. Rebuild only the 194 repairs from the verified original NeoForge JAR."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
ROOT = TOOLS.parent
PROJECT = ROOT / "port" if (ROOT / "port/src").is_dir() else ROOT
PARITY = TOOLS / "parity"
NS = "vanillablocksplus:"
BASE = "data/vanillablocksplus/loot_table/"
PREFIX = BASE + "blocks/"
DOOR = NS + "cut_copper_door"
WAXED = NS + "waxed_cut_copper_door"
JAR_HASH = "2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8"
BLOCK_HASH = "d8e30d289f7edb8d1c6f248ceb5e6ad70f52449ff40769873773edd2b6ddb2ea"
SCHEMA_HASH = "455dc41ef4ebf239402149afee831038ca8ec2f665d1ecec542aa05cf5677cd1"
MANIFEST_HASH = "fbadc6bc5be686588d4dc4b6db0b31bebe056d8e3d83145875af701d14443ac9"
EXAMPLES = {"ordinary": NS + "oak_wood_fence", "door": NS + "oak_wood_door", "slab": NS + "oak_wood_slab"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verified(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"Unexpected SHA-256 for {path}")
    return data


def filename(key: str) -> str:
    return PREFIX + key.removeprefix(NS) + ".json"


def frozen():
    ids = verified(PARITY / "blocks.txt", BLOCK_HASH).decode("ascii").splitlines()
    schemas = json.loads(verified(PARITY / "expected.json", SCHEMA_HASH))["blocks"]
    require(ids == sorted(schemas) and len(ids) == 2810, "Unexpected block inventory")
    types = {}
    for key in ids:
        require(schemas[key]["item"] == key and key.startswith(NS), f"Unexpected block item {key}")
        props = schemas[key]["properties"]
        if "hinge" in props:
            require(set(props["half"]) == {"lower", "upper"}, f"Unknown door {key}")
            types[key] = "door"
        elif "type" in props:
            require(set(props["type"]) == {"bottom", "top", "double"}, f"Unknown slab {key}")
            types[key] = "slab"
        else:
            types[key] = "ordinary"
    lines = verified(PARITY / "resources.sha256", MANIFEST_HASH).decode("utf-8").splitlines()
    prior = {name: digest for digest, name in (line.split("  ", 1) for line in lines) if name.startswith(BASE)}
    require(len(prior) == 2617 and prior.keys() <= {filename(k) for k in ids}, "Unexpected original tables")
    return types, prior


def canonical(key: str, kind: str) -> bytes:
    """Independent specification of the expected loot, without reading any templates or output files."""
    entry = {"type": "minecraft:item"}
    pool = {"bonus_rolls": 0.0}
    if kind == "slab":
        condition = {"block": key, "condition": "minecraft:block_state_property", "properties": {"type": "double"}}
        entry["functions"] = [
            {"add": False, "conditions": [condition], "count": 2.0, "function": "minecraft:set_count"},
            {"function": "minecraft:explosion_decay"},
        ]
    else:
        pool["conditions"] = [{"condition": "minecraft:survives_explosion"}]
        if kind == "door":
            entry["conditions"] = [
                {"block": key, "condition": "minecraft:block_state_property", "properties": {"half": "lower"}}
            ]
    entry["name"] = key
    pool.update(entries=[entry], rolls=1.0)
    return json.dumps({"type": "minecraft:block", "pools": [pool]}, indent=2).encode("ascii")


def fixed_tables() -> dict[str, bytes]:
    """Return every expected block loot resource, keyed by its JAR path, from the frozen registry alone."""
    types, _ = frozen()
    return {filename(key): canonical(key, kind) for key, kind in types.items()}


def read_tables(target: Path) -> dict[str, bytes]:
    result = {}
    if target.is_file():
        with ZipFile(target) as jar:
            for info in jar.infolist():
                if info.filename.startswith(BASE) and not info.is_dir():
                    require(info.filename not in result, f"Duplicate table {info.filename}")
                    result[info.filename] = jar.read(info)
    else:
        directory = target / BASE
        for path in sorted(directory.rglob("*")):
            require(not path.is_symlink(), f"Unexpected symbolic link {path}")
            if path.is_file():
                result[path.relative_to(target).as_posix()] = path.read_bytes()
    return result


def original_tables(path: Path, prior: dict) -> dict:
    verified(path, JAR_HASH)
    tables = read_tables(path)
    require({k: sha256(v).hexdigest() for k, v in tables.items()} == prior, "Baseline loot checksums differ")
    require(tables[filename(DOOR)] == canonical(WAXED, "door"), "Original door mismatch changed")
    return tables


def repairs(types: dict, original: dict) -> dict:
    """Reuse templates for successful original drops. Preserve their formatting and explosion behavior."""
    changed = {}
    for key, kind in types.items():
        name = filename(key)
        exemplar = EXAMPLES[kind]
        raw = original[filename(exemplar)].replace(exemplar.encode("ascii"), key.encode("ascii"))
        require(raw == canonical(key, kind), f"Template mismatch {name}")
        if name not in original or key == DOOR:
            changed[name] = raw
        else:
            require(original[name] == raw, f"Unexpected upstream exception {name}")
    require(len(changed) == 194, "Unexpected number of repairs")
    return changed


def write_changes(target: Path, original: dict, changed: dict):
    """Check the complete starting inventory before writing only new or known-defective files."""
    require(target.is_dir(), "Pass an unpacked resource directory based on the original project")
    for part in (target / PREFIX).parents:
        if part == target:
            break
        require(not part.is_symlink(), f"Refusing to write through symlink {part}")
    current = read_tables(target)
    require(original.keys() <= current.keys() <= (original | changed).keys(), "Unexpected starting inventory")
    for name, data in current.items():
        require(data in (original.get(name), changed.get(name)), f"Refusing to overwrite modified table {name}")
    writes = 0
    for name, data in sorted(changed.items()):
        if current.get(name) == data:
            continue
        path = target / name
        if name == filename(DOOR):
            require(path.read_bytes() == original[name], "Door table changed during generation")
            temporary = path.with_suffix(".json.pending")
            with temporary.open("xb") as stream:
                stream.write(data)
            temporary.replace(path)
        else:
            with path.open("xb") as stream:
                stream.write(data)
        writes += 1
    print(f"Wrote {writes} tables")


def differences(expected: dict, actual: dict) -> dict:
    return {
        "missing": sorted(expected.keys() - actual.keys()),
        "unexpected": sorted(actual.keys() - expected.keys()),
        "incorrect": sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k]),
    }


def audit(types: dict, prior: dict, expected: dict, actual: dict) -> dict:
    added = [key for key in types if filename(key) not in prior]
    modified = [key for key in types if filename(key) in prior
                and sha256(expected[filename(key)]).hexdigest() != prior[filename(key)]]
    counts = dict(Counter(types.values()))
    additions = dict(Counter(types[k] for k in added))
    require(counts == {"ordinary": 2213, "door": 317, "slab": 280}, "Unexpected family counts")
    require(additions == {"ordinary": 156, "door": 19, "slab": 18} and modified == [DOOR],
            "Unexpected differences versus the original")
    manifest = "".join(sha256(data).hexdigest() + "  " + name + "\n" for name, data in sorted(actual.items()))
    return {
        "block_ids_sha256": BLOCK_HASH, "original_table_count": len(prior),
        "original_unchanged": sum(k in actual and sha256(actual[k]).hexdigest() == h for k, h in prior.items()),
        "expected_additions": added, "expected_addition_counts": additions, "expected_modifications": modified,
        "expected_counts": counts, "actual_table_count": len(actual),
        "actual_manifest_sha256": sha256(manifest.encode("ascii")).hexdigest(),
        "differences": differences(expected, actual),
    }


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=PROJECT / "src/main/resources",
                        help="Fixed project resource root or production JAR")
    parser.add_argument("--original", type=Path, help="Verified unmodified 2.1.0 NeoForge JAR")
    parser.add_argument("--write", action="store_true", help="Apply only the 194 expected repairs")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--negative-tests", action="store_true")
    args = parser.parse_args()
    if args.write and not args.original:
        parser.error("--write requires --original")
    types, prior = frozen()
    expected = {filename(key): canonical(key, kind) for key, kind in types.items()}
    if args.original:
        original = original_tables(args.original, prior)
        changed = repairs(types, original)
        require(original | changed == expected, "Reconstructed tables differ from specification")
        if args.write:
            write_changes(args.target, original, changed)
    actual = read_tables(args.target)
    report = audit(types, prior, expected, actual)
    if args.original:
        report["verified_original_jar_sha256"] = JAR_HASH
    errors = report["differences"]
    if args.negative_tests and not any(errors.values()):
        if __package__:
            from .negative import exercise
        else:
            from negative import exercise
        report["negative_controls"] = exercise(expected, actual, differences)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_bytes((json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print(f"Checked {len(actual)} tables, manifest SHA-256 {report['actual_manifest_sha256']}")
    print("Expected fixed inventory", report["expected_counts"])
    print("Added", report["expected_addition_counts"], "repaired", report["expected_modifications"])
    for reason, names in errors.items():
        print(reason, len(names), names[:5])
    if any(errors.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    run()
