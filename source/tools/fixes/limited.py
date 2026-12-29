"""Model discovery under limited crafting. Read the installed data, never issue game commands."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from recipes import ADV, NS, digest, require, stale

# These three block items are unnecessary for every previously broken unlock.
WITHHELD = {"minecraft:bedrock", "minecraft:dirt_path", "minecraft:farmland"}
SHAPES = "button door fence fence_gate pressure_plate slab stairs trapdoor wall".split()


def triggers(jar: Path):
    events = {}
    with ZipFile(jar) as pack:
        for name in pack.namelist():
            if not name.startswith(ADV) or not name.endswith(".json"):
                continue
            adv = json.loads(pack.read(name))
            recipe = NS + ":" + Path(name).stem
            require(recipe not in events and adv["rewards"]["recipes"] == [recipe], "Unexpected reward " + name)
            require(len(adv["requirements"]) == 1 and set(adv["requirements"][0]) == adv["criteria"].keys(),
                    "Unexpected advancement requirements " + name)
            events[recipe] = {value["conditions"]["items"][0]["items"] for value in adv["criteria"].values()
                              if value["trigger"] == "minecraft:inventory_changed"}
            require(events[recipe], "Missing ingredient trigger " + name)
    return events


def route(rows, events, withheld):
    """Grant input types, then use a product only after its recipe has been discovered and can be made."""
    require(rows.keys() == events.keys(), "Recipe and trigger inventories disagree")
    observed = set().union(*events.values())
    vanilla = {item for row in rows.values() for slot in row["ingredients"]
               for item in slot if item.startswith("minecraft:")}
    stock = vanilla - withheld
    stages, witnesses = [], {}
    before = set()
    while True:
        known = {key for key, required in events.items() if required & stock}
        ready = {}
        for key in sorted(known - witnesses.keys()):
            row = rows[key]
            used = [next((v for v in slot if v in stock), None) for slot in row["ingredients"] if slot]
            if None not in used:
                ready[key] = dict(round=len(stages) + 1, ingredient_slots=used, trigger=min(stock & events[key]),
                                  output=row["item"])
        supply = sorted((stock - before) & observed)
        if supply:
            stages.append(dict(items=supply, expected=sorted(known), newly_feasible=len(ready)))
        if not ready:
            break
        witnesses.update(ready)
        before = stock
        stock = stock | {r["output"] for r in ready.values()}
        if before == stock:
            break
    return stages, witnesses


def audit(jar, server_data):
    events = triggers(jar)
    rows = json.loads(server_data.read_bytes())["recipes"]
    broken = {NS + ":" + Path(k).stem for k in stale()}
    stages, paths = route(rows, events, WITHHELD)
    blocked = {NS + ":" + v.split(":")[1] + "_" + s for v in WITHHELD for s in SHAPES}
    require(len(rows) == 3383 and rows.keys() - paths.keys() == blocked, "Unexplained limited-crafting dependencies")
    require(broken <= paths.keys(), "Formerly broken reward needs exceptional materials or its own output")
    require(set(stages[-1]["expected"]) == paths.keys(), "Unexpected gap between learning and crafting")
    full, all_paths = route(rows, events, set())
    offered = set().union(*(set(r["items"]) for r in stages))
    remaining = []
    for step in full:
        extra = set(step["items"]) - offered
        if not extra:
            continue
        offered.update(extra)
        expected = {k for k, inputs in events.items() if inputs & offered}
        remaining.append(dict(items=sorted(extra), expected=sorted(expected)))
    require(len(remaining) == 2 and set(remaining[0]["items"]) == WITHHELD,
            "Unexpected additional ingredients")
    require(set(remaining[1]["items"]) == {v.replace("minecraft:", NS + ":") + "_slab" for v in WITHHELD},
            "The remaining six recipes require the three new slabs")
    require(set(remaining[-1]["expected"]) == rows.keys(), "Incomplete final stage")
    require(rows.keys() == all_paths.keys(), "Discovery cycle when all vanilla inputs are available")
    repair_routes = {k: paths[k] for k in sorted(broken)}
    return dict(jar_sha256=digest(jar.read_bytes()), loaded_data_sha256=digest(server_data.read_bytes()),
                assume_unlimited_other_minecraft_ingredients=True, withheld=sorted(WITHHELD),
                learned_and_feasible=len(paths), excluded=sorted(blocked), all_inputs=len(all_paths),
                repaired=len(repair_routes), repaired_by_round=[
                    sum(r["round"] == i for r in repair_routes.values()) for i in range(1, len(stages) + 1)],
                stages=stages, supplemental=remaining, repaired_witnesses=repair_routes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jar", type=Path, required=True)
    p.add_argument("--server-data", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    report = audit(args.jar, args.server_data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print("Discoverable with all inputs", report["all_inputs"], "with three inputs withheld",
          report["learned_and_feasible"], "of which repaired", report["repaired"])
    print("Rounds", [(len(r["items"]), len(r["expected"]), r["newly_feasible"]) for r in report["stages"]])
    print("New repaired routes by round", report["repaired_by_round"])


if __name__ == "__main__":
    main()
