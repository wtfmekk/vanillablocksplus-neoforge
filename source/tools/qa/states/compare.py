"""Merge the two sorted observations, reporting precise states and differing fields."""
import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path

EXPECTED = Path(__file__).with_name("fabric-states.tsv.gz")
COLUMNS = ["id", "state", "outline", "collision", "occlusion", "support", "interaction", "visual",
           "fluid", "emission", "light_block", "skylight", "shade", "conductor", "solid_render",
           "random_tick", "signal_source"]
COLUMNS += [f"{kind}.{face}" for face in ("down", "up", "north", "south", "west", "east")
            for kind in ("signal", "direct", "sturdy", "cull_identical")]


def rows(path, digest):
    previous = None
    with gzip.open(path, "rb") as data:
        for index, line in enumerate(data, 1):
            digest.update(line)
            values = line[:-1].decode().split("\t")
            if not line.endswith(b"\n") or len(values) != len(COLUMNS):
                raise ValueError(f"Invalid row {index} in {path}")
            if previous is not None and previous >= values[:2]:
                raise ValueError(f"Duplicate or unordered row {index} in {path}")
            previous = values[:2]
            yield values


def compare(expected, actual):
    ref_hash = hashlib.sha256()
    port_hash = hashlib.sha256()
    left, right = rows(expected, ref_hash), rows(actual, port_hash)
    a, b = next(left, None), next(right, None)
    affected = collections.Counter()
    blocks = set()
    missing, extra, mismatches = [], [], []
    checked = 0
    while a is not None or b is not None:
        if b is None or (a is not None and a[:2] < b[:2]):
            missing.append(a[:2])
            a = next(left, None)
        elif a is None or b[:2] < a[:2]:
            extra.append(b[:2])
            b = next(right, None)
        else:
            checked += 1
            blocks.add(a[0])
            if a != b:
                diff = {name: [x, y] for name, x, y in zip(COLUMNS, a, b) if x != y}
                affected.update(diff.keys())
                mismatches.append({"id": a[0], "state": a[1], "fabric_neoforge": diff})
            a, b = next(left, None), next(right, None)
    return {"blocks_compared": len(blocks), "states_compared": checked, "fields_per_state": len(COLUMNS) - 2,
            "in_empty_world": True, "fabric_sha256": ref_hash.hexdigest(), "neoforge_sha256": port_hash.hexdigest(),
            "affected_fields": dict(affected), "missing": missing, "extra": extra, "differences": mismatches,
            "matches": not (missing or extra or mismatches) and checked == 196171 and len(blocks) == 2810}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("actual", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = compare(EXPECTED, args.actual)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print({key: len(value) if isinstance(value, list) else value for key, value in result.items()})
    raise SystemExit(0 if result["matches"] else 1)
