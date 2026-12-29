"""Existence of a shared input, including unobserved mixtures of alternative ingredients."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from zipfile import ZipFile

from recipe_facts import COOKING, MC, MOD, SHAPED, SHAPELESS, parse, product, require, sha256

MINECRAFT = "499f6897d1837516680f3114072d8106e11c9adcd933fe5cf051b551089b0c99"
NEOFORGE = "a7414b8a50c3c6890a21794010a2154af15d6f89eab292a79f2966ce8c418c75"


def external(minecraft, neoforge, observed_tags=None):
    """Read the two local, pinned data packs. NeoForge replaces 190 vanilla recipe definitions."""
    rows, definitions = {}, {}
    for jar, digest in ((minecraft, MINECRAFT), (neoforge, NEOFORGE)):
        require(sha256(jar.read_bytes()) == digest, f"Unexpected digest for {jar}")
        with ZipFile(jar) as archive:
            for path in archive.namelist():
                if not path.startswith("data/") or not path.endswith(".json"):
                    continue
                _, namespace, local = path[:-5].split("/", 2)
                if local.startswith("recipe/"):
                    rows[namespace + ":" + local[7:]] = parse(archive.read(path))
                elif local.startswith("tags/item/"):
                    key = namespace + ":" + local[10:]
                    require(key not in definitions, f"Unexpected tag merge {key}")
                    definitions[key] = parse(archive.read(path))["values"]

    @lru_cache(maxsize=None)
    def tag(key):
        values = set()
        for ref in definitions[key]:
            if isinstance(ref, dict):
                if not ref.get("required", True) and ref["id"].startswith("#") and ref["id"][1:] not in definitions:
                    continue
                ref = ref["id"]
            if ref.startswith("#"):
                values.update(tag(ref[1:]))
            else:
                values.add(ref)
        if observed_tags is not None:
            require(sorted(values) == observed_tags.get(key), f"Loaded ingredient tag differs for {key}")
        return values

    def resolve(slot):
        if isinstance(slot, list):
            return set().union(*(resolve(choice) for choice in slot))
        if set(slot) == {"item"}:
            return {slot["item"]}
        if set(slot) == {"tag"}:
            return tag(slot["tag"])
        if slot.get("type") == "neoforge:difference":
            return resolve(slot["base"]) - resolve(slot["subtracted"])
        raise ValueError(f"Unknown external ingredient {slot}")

    ordinary = {key: product(data, resolve) for key, data in rows.items()
                if data["type"] in (SHAPED, SHAPELESS, *COOKING)}
    require(len(ordinary) == 981 and all(k.startswith(MC) for k in ordinary), "External recipe coverage changed")
    return ordinary


def unordered(a, b):
    """An augmenting path pairs one compatible slot on each side for each consumed item."""
    owner = {}

    def place(i, seen):
        for j, right in enumerate(b):
            if j in seen or a[i].isdisjoint(right):
                continue
            seen.add(j)
            if j not in owner or place(owner[j], seen):
                owner[j] = i
                return True
        return False

    return len(a) == len(b) and all(place(i, set()) for i in range(len(a)))


def compatible(a, b, left, right):
    if SHAPELESS in (a["type"], b["type"]):
        return unordered(list(filter(bool, left)), list(filter(bool, right)))
    if (a.get("width"), a.get("height")) != (b.get("width"), b.get("height")):
        return False

    def aligned(slots):
        return all((not x and not y) or not x.isdisjoint(y) for x, y in zip(left, slots, strict=True))

    width = a.get("width", 1)
    return aligned(right) or (width > 1 and aligned(
        [v for offset in range(0, len(right), width) for v in reversed(right[offset:offset+width])]))


def intersections(recipes, vanilla=None):
    """A common input needs some item accepted by the first occupied VBP slot, in the same station."""
    all_rows = {**(vanilla or {}), **recipes}
    sets = {k: [frozenset(slot) for slot in r["ingredients"]] for k, r in all_rows.items()}
    by_item = defaultdict(set)
    buckets = {}
    for key, row in all_rows.items():
        station = row["type"] if row["type"] in COOKING else "crafting"
        buckets[key] = station, sum(map(bool, sets[key]))
        for item in set().union(*sets[key]):
            by_item[buckets[key], item].add(key)
    found = set()
    for key, row in recipes.items():
        required = next(slot for slot in sets[key] if slot)
        candidates = set().union(*(by_item[buckets[key], item] for item in required))
        for other in candidates:
            if other.startswith(MOD) and other <= key:
                continue
            if compatible(row, all_rows[other], sets[key], sets[other]):
                found.add(tuple(sorted((key, other))))
    return found
