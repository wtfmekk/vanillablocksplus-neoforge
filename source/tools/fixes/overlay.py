"""The deliberate, bounded server-data differences for the fixes build."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from .recipes import digest, recipe_patch, require
from .loot.loot import fixed_tables

HERE = Path(__file__).resolve().parent
DELTA = HERE / "fixed-data.sha256"
PINNED = "8748b8e620442a9d5616805aa3521dff2f2b03b2e09125dc772a87d83d38edf1"


def overlay(original: dict[str, bytes]) -> dict[str, bytes]:
    changes = recipe_patch(original) | fixed_tables()
    delta = {k: raw for k, raw in changes.items() if original.get(k) != raw}
    types = Counter((p.split("/")[2], "changed" if p in original else "added") for p in delta)
    require(types == {("recipe", "changed"): 47, ("recipe", "added"): 2,
                      ("advancement", "changed"): 568, ("advancement", "added"): 2,
                      ("function", "added"): 1, ("loot_table", "changed"): 1,
                      ("loot_table", "added"): 193}, f"Unexpected overlay {types}")
    return delta


def manifest(delta):
    return "".join(digest(b) + "  " + n + "\n" for n, b in sorted(delta.items())).encode("ascii")


def pins():
    raw = DELTA.read_bytes()
    require(digest(raw) == PINNED, "Damaged fixed-data manifest")
    return {n: h for h, n in (line.split("  ", 1) for line in raw.decode("ascii").splitlines())}


def apply(original):
    delta = overlay(original)
    require(manifest(delta) == DELTA.read_bytes() and {n: digest(b) for n, b in delta.items()} == pins(),
            "Generated data differs from the reviewed fixes manifest")
    return original | delta
