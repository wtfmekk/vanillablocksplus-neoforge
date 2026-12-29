"""Corrupt individual live table copies without using the generator to construct the mutations."""

import json


def exercise(expected: dict, actual: dict, compare) -> list[dict]:
    prefix = "data/vanillablocksplus/loot_table/blocks/"
    results = []

    def check(reason, block, category, mutation=None):
        path = prefix + block + ".json"
        broken = actual.copy()
        if category == "missing":
            del broken[path]
        elif category == "unexpected":
            broken[path] = actual[prefix + "stone_wall.json"]
        else:
            data = json.loads(broken[path])
            pool = data["pools"][0]
            mutation(pool, pool["entries"][0])
            broken[path] = json.dumps(data, indent=2).encode("ascii")
        found = {k: v for k, v in compare(expected, broken).items() if v}
        if found != {category: [path]}:
            raise AssertionError(f"Missed or misclassified {reason} on {path}: {found}")
        results.append({"mutation": reason, "diagnostic": category, "path": path})
        print(f"Detected {reason} ({category} {block})")

    def waxed_door(pool, entry):
        entry["name"] = "vanillablocksplus:waxed_cut_copper_door"
        entry["conditions"][0]["block"] = entry["name"]

    check("missing helper", "nether_def", "missing")
    check("missing bedrock variant", "bedrock_button", "missing")
    check("missing waxed door", "waxed_cut_copper_door", "missing")
    check("extra ID", "unknown_door", "unexpected")
    check("original wrong copper door table", "cut_copper_door", "incorrect", waxed_door)
    check("incorrect door item", "waxed_cut_copper_door", "incorrect",
          lambda pool, entry: entry.update(name="vanillablocksplus:cut_copper_door"))
    check("incorrect door predicate target", "brown_stained_glass_door", "incorrect",
          lambda pool, entry: entry["conditions"][0].update(block="vanillablocksplus:white_wool_door"))
    check("upper half drops", "red_wool_door", "incorrect",
          lambda pool, entry: entry["conditions"][0]["properties"].update(half="upper"))
    check("double door drop", "brown_wool_door", "incorrect", lambda pool, entry: entry.pop("conditions"))
    check("single slab doubles", "brown_stained_glass_slab", "incorrect",
          lambda pool, entry: entry["functions"][0]["conditions"][0]["properties"].update(type="top"))
    check("wrong double count", "blue_wool_slab", "incorrect",
          lambda pool, entry: entry["functions"][0].update(count=1.0))
    check("missing slab explosion decay", "bedrock_slab", "incorrect",
          lambda pool, entry: entry["functions"].pop())
    check("decay applied before slab count", "pink_wool_slab", "incorrect",
          lambda pool, entry: entry["functions"].reverse())
    check("ordinary explosion condition removed", "str_crimson_stem_wall", "incorrect",
          lambda pool, entry: pool.pop("conditions"))
    check("previously valid table altered", "oak_wood_fence", "incorrect",
          lambda pool, entry: pool.update(rolls=2.0))
    print(f"Detected all {len(results)} single-file negative controls")
    return results
