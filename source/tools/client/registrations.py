#!/usr/bin/env python3
"""Cross-check the expansion of the client families with the independent, pinned release tables."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "parity"))
from common import EXPECTED, NAMESPACE, ROOT, read_json, require


def main():
    src = (ROOT / "port/src/main/java/vanillablocksplus/client/VanillaBlocksPlusClient.java").read_text()
    groups = {key: re.findall(r'"([a-z_]+)"', body) for key, body in
              re.findall(r"private static final String\[\] (\w+) = \{([^}]+)\};", src)}
    shapes = groups.pop("SHAPES")
    def expand(*names):
        return [NAMESPACE + material + "_" + shape for name in names for material in groups[name] for shape in shapes]
    data = {
        "cutout": expand("GRASS", "FOLIAGE", "OTHER_CUTOUTS"),
        "translucent": expand("TRANSLUCENT"),
        "grass": expand("GRASS"),
        "foliage": expand("FOLIAGE"),
        "item": [k for k in expand("GRASS", "FOLIAGE") if k != NAMESPACE + "grass_door"],
    }
    frozen = read_json(EXPECTED)["client"]
    require(data.keys() == frozen.keys(), "Unexpected release client group")
    for k, names in data.items():
        require(sorted(names) == sorted(frozen[k]), f"Mismatch in {k}: {set(names) ^ set(frozen[k])}")
    print("Client family tables match release bytecode and pinned source:", {k: len(v) for k, v in data.items()})


if __name__ == "__main__":
    main()
