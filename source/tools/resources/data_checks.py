"""Link and schema checks for all active 2.1.0 server data."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from packs import MOD, Pack, asset, require


class DataChecks:
    def __init__(self, merged: Pack, expected: dict):
        self.files = merged
        self.blocks = expected["blocks"]
        self.items = set(expected["items"])
        self.recipes = set()
        self.rewards = Counter()
        self.unresolved = {}
        self.results = set()
        self.loot_ids = set()
        self.loot_exceptions = {}
        self.tag_counts = {}
        self.stats = Counter()

    def item(self, rid: str):
        require(rid in self.items or
                (rid.startswith("minecraft:") and asset("models", "item/" + rid[10:]) in self.files),
                f"unknown item {rid}")

    def ingredient(self, value):
        options = value if isinstance(value, list) else [value]
        require(options, "empty ingredient")
        for op in options:
            require(set(op) == {"item"}, "unknown ingredient type")
            self.item(op["item"])
            self.stats["ingredient_options"] += 1

    def recipe(self, rid: str, data: dict):
        kind = data["type"]
        self.recipes.add(rid)
        result = data["result"]
        self.item(result["id"])
        count = result.get("count", 1)
        require(type(count) is int and 1 <= count <= 64, "invalid result count")
        self.results.add(result["id"])
        if kind == "minecraft:crafting_shaped":
            rows = data["pattern"]
            key = data["key"]
            require(1 <= len(rows) <= 3 and 1 <= len(rows[0]) <= 3 and
                    all(len(row) == len(rows[0]) for row in rows), "invalid crafting pattern")
            require(set("".join(rows)) - {" "} == set(key) and key, "pattern key mismatch")
            for ingredient in key.values():
                self.ingredient(ingredient)
        elif kind == "minecraft:crafting_shapeless":
            require(1 <= len(data["ingredients"]) <= 9, "invalid ingredient count")
            for ingredient in data["ingredients"]:
                self.ingredient(ingredient)
        elif kind in ("minecraft:smelting", "minecraft:blasting"):
            self.ingredient(data["ingredient"])
            require(data["cookingtime"] > 0 and data["experience"] >= 0, "bad smelting settings")
        else:
            raise ValueError(f"unknown recipe type {kind}")
        self.stats[kind] += 1

    def advancement(self, name: str, data: dict):
        require(data["parent"] == "minecraft:recipes/root" and
                "data/minecraft/advancement/recipes/root.json" in self.files, "advancement parent")
        requirements = data["requirements"]
        require(requirements and all(requirements) and
                {k for row in requirements for k in row} == set(data["criteria"]), "unknown criterion")
        recipes = set()
        for criterion in data["criteria"].values():
            trigger = criterion["trigger"]
            if trigger == "minecraft:inventory_changed":
                for condition in criterion["conditions"]["items"]:
                    self.item(condition["items"])
            elif trigger == "minecraft:recipe_unlocked":
                recipes.add(criterion["conditions"]["recipe"])
            else:
                raise ValueError(f"unknown trigger {trigger}")
        rewards = data["rewards"]["recipes"]
        require(len(rewards) == 1 and set(rewards) == recipes, "invalid recipe reward")
        rid = MOD + ":" + Path(name).stem
        if rewards != [rid]:
            self.unresolved[name] = rewards[0]
            raise ValueError(f"unresolved recipe reward {rewards[0]}")
        self.rewards.update(rewards)
        self.stats["advancements"] += 1

    def tag(self, name: str, data: dict):
        require(set(data) == {"values"}, "unexpected tag layout")
        counts = Counter(data["values"])
        for key in counts:
            if "/tags/block/" in name:
                require(key in self.blocks or (key.startswith("minecraft:") and
                        asset("blockstates", key) in self.files), f"unknown block tag member {key}")
            elif "/tags/item/" in name:
                self.item(key)
            else:
                raise ValueError("unexpected tag registry")
        self.tag_counts[name] = {
            "raw": sum(counts.values()), "unique": len(counts),
            "duplicates": {k: v for k, v in counts.items() if v > 1},
        }
        self.stats["tags"] += 1
        self.stats["tag_values"] += sum(counts.values())
        self.stats["distinct_tag_memberships"] += len(counts)

    def loot(self, block: str, data: dict):
        require(data["type"] == "minecraft:block" and len(data["pools"]) == 1, "loot pool")
        require(block in self.blocks, f"loot for unknown block {block}")
        self.loot_ids.add(block)
        pool = data["pools"][0]
        require(pool["rolls"] == 1 and len(pool["entries"]) == 1, "unexpected drop count")
        entry = pool["entries"][0]
        require(entry["type"] == "minecraft:item", "unexpected loot type")
        item = entry["name"]
        self.item(item)
        if item != block:
            self.loot_exceptions[block] = item
            raise ValueError(f"unexpected loot item {item}")
        if block.endswith("_slab"):
            count, decay = entry["functions"]
            require(count["function"] == "minecraft:set_count" and count["count"] == 2 and
                    not count["add"] and decay["function"] == "minecraft:explosion_decay", "slab count")
            condition, = count["conditions"]
            expected = {"type": "double"}
            self.stats["slab_loot"] += 1
        elif block.endswith("_door"):
            condition, = entry["conditions"]
            expected = {"half": "lower"}
            self.stats["door_loot"] += 1
        else:
            require(pool["conditions"] == [{"condition": "minecraft:survives_explosion"}], "drop condition")
            self.stats["other_loot"] += 1
            return
        require(condition["condition"] == "minecraft:block_state_property" and
                condition["block"] == item and condition["properties"] == expected, "loot state predicate")
        require(all(v in self.blocks[item]["properties"][k] for k, v in expected.items()),
                "unknown loot property value")
