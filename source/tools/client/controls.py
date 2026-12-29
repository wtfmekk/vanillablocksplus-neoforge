#!/usr/bin/env python3
"""Exercise client checker failures on temporary observations. Never touch a running game."""
import argparse
from copy import deepcopy
from pathlib import Path
import sys

from check import audit
from common import EXPECTED, NAMESPACE, read_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="a passing creative UI observation")
    args = parser.parse_args()
    base = read_json(args.sample)
    frozen = read_json(EXPECTED)
    clean = audit(base, frozen, creative=True)
    if not clean["matches"]:
        print("The unaltered sample must pass first", clean["errors"][:5], file=sys.stderr)
        return 1
    key = NAMESPACE + "oak_leaves_stairs"
    door = NAMESPACE + "grass_door"
    edits = {
        "blocks.sha256": lambda s: s["blocks"].pop(NAMESPACE + "log_def"),
        "items.sha256": lambda s: s["items"].pop(NAMESPACE + "coal_bit"),
        "missingModels": lambda s: s["missingModels"].append(door),
        "missingSprites": lambda s: s["missingSprites"].append(key),
        "blocks." + key + ".layers": lambda s: s["blocks"][key]["layers"].clear(),
        "blocks." + door + ".tinted": lambda s: s["blocks"][door].update({"tintedQuads": 0}),
        "itemColors." + door: lambda s: s["itemColors"].update({door: -12012264}),
        "biomes.registry/minecraft:plains": lambda s: s["biomes"]["registry/minecraft:plains"]["tints"].pop(key),
        "adjacency": lambda s: s["adjacency"].update({"slabTo/same": True}),
        "dataMaps.stripping": lambda s: s["dataMaps"]["stripping"].popitem(),
        "creative.namespaceSearch": lambda s: s["creative"]["namespaceSearch"].pop(),
        "creative.vbp": lambda s: s["creative"]["vbp"].reverse(),
    }
    for path, mutate in edits.items():
        test = deepcopy(base)
        mutate(test)
        report = audit(test, frozen, creative=True)
        routes = [issue["path"] for issue in report["errors"]]
        if report["matches"] or not any(tag.startswith(path) for tag in routes):
            print(f"Missed corruption at {path}", routes[:5], file=sys.stderr)
            return 1
        print("Detected", path)
    print("Unmodified creative observation passed and all", len(edits), "corruptions were detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
