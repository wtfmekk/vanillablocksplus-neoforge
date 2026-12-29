"""Pinned 2.1.0 inputs, a separate recipe change specification and normalized recipe facts."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/parity"))
from common import HASHES, NAMESPACE as MOD, json_bytes, require, sha256, unique_pairs

MANIFEST = "fbadc6bc5be686588d4dc4b6db0b31bebe056d8e3d83145875af701d14443ac9"
FABRIC = "df54c951d572c69e72a56e205ccdb2fdb89250fd8cf76b52e540d2135fe48c81"
ORIGINAL = "2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8"
PREFIX = "data/vanillablocksplus/recipe/"
MC = "minecraft:"
SHAPED = MC + "crafting_shaped"
SHAPELESS = MC + "crafting_shapeless"
COOKING = (MC + "smelting", MC + "blasting")
COLORS = ("black blue brown cyan gray green light_blue light_gray lime magenta orange "
          "pink purple red white yellow").split()
WALLS = {"iron_wall", *(color + "_stained_glass_wall" for color in COLORS)}
STAIRS = {"cut_sandstone_stairs", "cut_red_sandstone_stairs"}
DOUBLE = {"raw_iron_button", "raw_gold_button", "raw_copper_button", "waxed_copper_button"}
GLASS = {color + "_stained_glass_button" for color in COLORS}
TERRA = {"terracotta_" + part for part in ("button", "door", "fence", "stairs", "slab", "trapdoor")}
NEW = {"cobblestone_button", "cobblestone_pressure_plate"}
VANILLA = WALLS | STAIRS | DOUBLE | {"iron_bit", "snow_slab"}
CHANGED = {MOD + name for name in VANILLA | GLASS | TERRA}
ADDED = {MOD + name for name in NEW}
HIDDEN = {MOD + name for name in ("leaves_def", "log_def", "nether_def", "vbp_title")}
SIBLINGS = {MOD + name + ("_from_dyeing" if name in GLASS else "_from_smelting")
            for name in GLASS | TERRA}


def parse(raw):
    obj = json.loads(raw, object_pairs_hook=unique_pairs)
    require(isinstance(obj, dict), "Expected a JSON object")
    return obj


def compare(label, expected, actual):
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    bad = sorted(k for k in expected.keys() & actual.keys()
                 if json_bytes(expected[k], True) != json_bytes(actual[k], True))
    if missing or extra or bad:
        detail = f" first difference {bad[0]} expected {expected[bad[0]]} got {actual[bad[0]]}" if bad else ""
        raise ValueError(f"{label}: missing {missing[:10]}, extra {extra[:10]}, changed {bad[:10]}." + detail)


def frozen():
    manifest = (ROOT / "tools/parity/resources.sha256").read_bytes()
    items = (ROOT / "tools/parity/items.txt").read_bytes()
    fabric = gzip.decompress((ROOT / "tools/qa/recipes/fabric.json.gz").read_bytes())
    require(sha256(manifest) == MANIFEST, "Original resource inventory changed")
    require(sha256(items) == HASHES["items"], "Original item IDs changed")
    require(sha256(fabric) == FABRIC, "Original Fabric observation digest changed")
    hashes = {MOD + path[len(PREFIX):-5]: digest
              for line in manifest.decode().splitlines() for digest, path in [line.split("  ", 1)]
              if path.startswith(PREFIX) and path.endswith(".json")}
    require(len(hashes) == 3381, "Wrong original inventory")
    return hashes, set(items.decode().splitlines()), parse(fabric)


def files(path):
    resources = {}

    def add(name, raw):
        require(name.startswith(PREFIX), f"Unexpected recipe override {name}")
        key = MOD + name[len(PREFIX):-5]
        require(key not in resources, f"Duplicate recipe {key}")
        resources[key] = raw

    if path.is_dir():
        for file in sorted(path.glob("data/*/recipe/**/*.json")):
            add(file.relative_to(path).as_posix(), file.read_bytes())
    else:
        with ZipFile(path) as archive:
            for entry in archive.infolist():
                name = entry.filename
                if name.startswith("data/") and name.split("/")[2:3] == ["recipe"] and name.endswith(".json"):
                    add(name, archive.read(entry))
    return resources


def single(name, item, pattern, amount=1, category="misc"):
    return {"type": SHAPED, "category": category, "key": {"#": {"item": MC + item}},
            "pattern": pattern, "result": {"count": amount, "id": MOD + name}}


def original(current, hashes, old_jar=None):
    """Recreate replaced inputs only if every byte matches the immutable Fabric inventory."""
    old = {key: value for key, value in current.items() if key not in ADDED | CHANGED}
    for name in sorted(WALLS):
        item = "iron_ingot" if name == "iron_wall" else name.removesuffix("_wall")
        old[MOD + name] = single(name, item, ["###", "###"], 6)
    old[MOD + "iron_bit"] = single("iron_bit", "iron_ingot", ["##", "##"], 8)
    old[MOD + "snow_slab"] = single("snow_slab", "snow_block", ["###"], 6)
    for name in sorted(STAIRS):
        old[MOD + name] = single(name, name.removesuffix("_stairs"), ["#  ", "## ", "###"], 4, "building")
    for name in sorted(DOUBLE):
        old[MOD + name] = single(name, name.removesuffix("_button") + "_block", [" # "])
    for name in sorted(GLASS):
        old[MOD + name] = dict(old[MOD + name + "_from_dyeing"], group="stairs")
    for name in sorted(TERRA):
        old[MOD + name] = old[MOD + name + "_from_smelting"]
    compare("Original replacement bytes", {k: hashes[k] for k in CHANGED},
            {k: sha256(json.dumps(old[k], indent=2).encode()) for k in CHANGED})
    if old_jar:
        require(sha256(old_jar.read_bytes()) == ORIGINAL, "Original JAR digest mismatch")
        compare("Original JAR recipes", hashes, {k: sha256(raw) for k, raw in files(old_jar).items()})
    return old


def replacements(old):
    """Describe the repair independently of the resource generator."""
    changed = {}
    for name in sorted(WALLS):
        changed[MOD + name] = dict(old[MOD + name], pattern=["###", "   ", "###"])
    changed[MOD + "iron_bit"] = dict(old[MOD + "iron_bit"], pattern=[" # ", "# #", " # "])
    changed[MOD + "snow_slab"] = dict(old[MOD + "snow_slab"], pattern=["#", "#", "#"])
    for name in sorted(STAIRS):
        changed[MOD + name] = dict(old[MOD + name], pattern=["###", "## ", "#  "])
    for name in sorted(DOUBLE):
        changed[MOD + name] = dict(old[MOD + name], pattern=["#", "#"], result={"count": 2, "id": MOD + name})
    for name in sorted(GLASS):
        changed[MOD + name] = single(name, name.removesuffix("_button"), [" # "])
    for name in sorted(TERRA):
        changed[MOD + name] = parse(json.dumps(old[MOD + "red_" + name]).replace("red_terracotta", "terracotta"))
    for name in sorted(NEW):
        changed[MOD + name] = parse(json.dumps(old[MOD + "mossy_" + name]).replace("mossy_cobblestone", "cobblestone"))
    return changed


def product(data, resolve=None):
    """Normalize the manager's trimmed grid, alternatives and output. Optionally resolve external tags."""
    kind = data["type"]
    row = {"type": kind, "item": data["result"]["id"], "count": data["result"].get("count", 1)}
    if kind == SHAPED:
        pattern = data["pattern"]
        require(1 <= len(pattern) <= 3 and 1 <= len(pattern[0]) <= 3 and
                all(len(line) == len(pattern[0]) for line in pattern), "Invalid pattern dimensions")
        occupied = [(i, j) for i, line in enumerate(pattern) for j, char in enumerate(line) if char != " "]
        require(occupied and set("".join(pattern)) - {" "} == set(data["key"]), "Invalid pattern keys")
        ys, xs = zip(*occupied)
        row.update(width=max(xs)-min(xs)+1, height=max(ys)-min(ys)+1)
        slots = [data["key"].get(pattern[i][j]) for i in range(min(ys), max(ys)+1)
                 for j in range(min(xs), max(xs)+1)]
    elif kind == SHAPELESS:
        slots = data["ingredients"]
    elif kind in COOKING:
        slots = [data["ingredient"]]
        row.update(cookingTime=data["cookingtime"], experience=data["experience"])
    else:
        raise ValueError(f"Unknown recipe type {kind}")
    row["ingredients"] = []
    for slot in slots:
        if slot is None:
            row["ingredients"].append([])
            continue
        if resolve:
            options = resolve(slot)
        else:
            values = slot if isinstance(slot, list) else [slot]
            require(all(set(v) == {"item"} for v in values), f"Unknown ingredient {slot}")
            options = [v["item"] for v in values]
            require(len(options) == len(set(options)), f"Duplicate alternative {slot}")
        require(options, f"Empty ingredient {slot}")
        row["ingredients"].append(sorted(options))
    return row
