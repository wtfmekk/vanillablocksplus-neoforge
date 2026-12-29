#!/usr/bin/env python3
"""Extract a frozen, source-only oracle from the exact Fabric upstream revision."""

import argparse
from collections import Counter
from pathlib import Path
import re
import subprocess

from common import COMMIT, HASHES, HERE, JAVA_ROOT, NAMESPACE, UPSTREAM, id_bytes, json_bytes, require, save_or_check, sha256

# Minecraft 1.21.1 state definition contracts in serialized form, not model
# selectors. Models typically omit waterlogged, powered and other properties.
BOOL = ["false", "true"]
FACING = ["east", "north", "south", "west"]
HALF = ["bottom", "top"]
SIDES = ("north", "east", "south", "west")
SCHEMAS = {
    "Block": {},
    "StairsBlock": {"facing": FACING, "half": HALF, "waterlogged": BOOL,
                    "shape": ["inner_left", "inner_right", "outer_left", "outer_right", "straight"]},
    "SlabBlock": {"type": ["bottom", "double", "top"], "waterlogged": BOOL},
    "WallBlock": {**dict.fromkeys(SIDES, ["low", "none", "tall"]), "up": BOOL, "waterlogged": BOOL},
    "FenceBlock": {**dict.fromkeys(SIDES, BOOL), "waterlogged": BOOL},
    "FenceGateBlock": {"facing": FACING, "in_wall": BOOL, "open": BOOL, "powered": BOOL},
    "DoorBlock": {"facing": FACING, "half": ["lower", "upper"], "hinge": ["left", "right"],
                  "open": BOOL, "powered": BOOL},
    "TrapdoorBlock": {"facing": FACING, "half": HALF, "open": BOOL, "powered": BOOL, "waterlogged": BOOL},
    "ButtonBlock": {"face": ["ceiling", "floor", "wall"], "facing": FACING, "powered": BOOL},
    "PressurePlateBlock": {"powered": BOOL},
}
COPPER = {f"Oxidizable{name}": name for name in ("StairsBlock", "SlabBlock", "DoorBlock", "TrapdoorBlock")}
MAPPING_SPECS = {
    "stripping": ("StrippableBlocksRegistry", "register", 189),
    "oxidation": ("OxidizableBlockRegistry", "registerOxidizableBlockPair", 96),
    "waxing": ("OxidizableBlockRegistry", "registerWaxableBlockPair", 128),
    "flammability": ("FlammableBlocksRegistry", "add", 176),
    "fuel": ("FuelRegistry", "add", 9),
}


def source(root, name):
    # This upstream uses no comments inside strings in any of these files.
    text = (root / (name + ".java")).read_text(encoding="utf-8")
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)


def split_arguments(text):
    result, depth, start = [], 0, 0
    for pos, char in enumerate(text):
        if char == "(":
            depth += 1
        if char == ")":
            depth -= 1
        if char == "," and depth == 0:
            result.append(text[start:pos].strip())
            start = pos + 1
        require(depth >= 0, "Unexpected closing parenthesis")
    require(depth == 0, f"Unbalanced arguments in {text}")
    result.append(text[start:].strip())
    return result


def schemas(root):
    known = dict(SCHEMAS)
    known.update({name: SCHEMAS[base] for name, base in COPPER.items()})
    custom = {}
    for path in sorted((root / "custom_blocks").glob("*/*.java")):
        text = source(root, str(path.relative_to(root).with_suffix("")))
        name, base = re.search(r"class (\w+) extends (\w+)", text).groups()
        require(path.stem == name and name not in custom, f"Unexpected custom class {name}")
        custom[name] = base, text
    for name, (parent, text) in custom.items():
        base = parent
        if base in custom:
            base = custom[base][0]
        require(base in SCHEMAS, f"Unknown parent {parent} of {name}")
        props = dict(SCHEMAS[base])
        if "appendProperties(" in text:
            require(name.startswith("RedstoneOre"), f"Unexpected custom state schema in {name}")
            fields = re.search(r"builder\.add\(([^)]*)\)", text).group(1)
            props["lit"] = BOOL
            serialized = {part.lower().removesuffix("_shape") for part in split_arguments(fields)}
            require(serialized == set(props), f"Missing or unexpected properties in {name}: {fields}")
        known[name] = props
    return known


def registrations(root):
    states = schemas(root)
    blocks, symbols, standalone = {}, {}, {}
    for owner, count in (("ModBlocks", 2607), ("ModBlocks2", 203)):
        text = source(root, "block/" + owner)
        body = re.sub(r"\s+", " ", text)
        require("registerBlockItem(name, block);" in body and
                "Registries.BLOCK, Identifier.of(VanillaBlocksPlus.MOD_ID, name), block" in body and
                "Registries.ITEM, Identifier.of(VanillaBlocksPlus.MOD_ID, name), new BlockItem(block, new Item.Settings())" in body,
                f"Block/item helper changed in {owner}")
        hits = re.findall(r'(?:public|private) static final Block (\w+) = registerBlock\("([a-z0-9_]+)", new (\w+)\(([^;]*)\)\);', body)
        require(len(hits) == body.count("registerBlock(") - 1 == count,
                f"Unconsumed or unexpected registrations in {owner}, extracted {len(hits)}")
        for field, path, family, args in hits:
            key, symbol = NAMESPACE + path, owner + "." + field
            require(key not in blocks and symbol not in symbols, f"Duplicate block {symbol}, {key}")
            require(family in states, f"Missing schema for {family}")
            arguments = split_arguments(args)
            settings = [arg for arg in arguments if re.match(r"(?:AbstractBlock\.)?Settings\.(?:create|copy)\(", arg)]
            require(len(settings) == 1, f"Missing settings for {symbol}")
            symbols[symbol] = key
            blocks[key] = {
                "item": key, "symbol": symbol, "family": family, "arguments": arguments,
                "properties": states[family],
            }

    text = re.sub(r"\s+", " ", source(root, "item/ModItems"))
    hits = re.findall(r'public static final Item (\w+) = registerItem\("(\w+)", new Item\(new Item.Settings\(\)\)\);', text)
    require("Registries.ITEM, Identifier.of(VanillaBlocksPlus.MOD_ID, name), item" in text, "Item helper changed")
    require(len(hits) == text.count("registerItem(") - 1 == 10, "Unconsumed standalone item registration")
    for field, path in hits:
        key, symbol = NAMESPACE + path, "ModItems." + field
        require(key not in blocks and key not in standalone and symbol not in symbols, f"Duplicate item {symbol}, {key}")
        standalone[key] = symbol
        symbols[symbol] = key

    items = sorted(set(blocks) | set(standalone))
    for kind, ids in (("blocks", blocks), ("items", items)):
        actual = sha256(id_bytes(ids))
        require(actual == HASHES[kind], f"Unexpected {kind} digest {actual}")
    return blocks, standalone, items, symbols


def types(root):
    result = {}
    for key, owner, call in (("block_set", "ModBlockSetType", "registerModBlockSetType"),
                             ("wood", "ModWoodType", "registerModWoodTypes")):
        text = re.sub(r"\s+", " ", source(root, "block/" + owner))
        constructor = re.search(r"return new \w+\(([^;]*)\);", text).group(1)
        hits = re.findall(r"public static final \w+ (\w+) = " + call + r"\(([^;]*)\);", text)
        entries = {name: split_arguments(args) for name, args in hits}
        require(len(entries) == len(hits) == text.count(call + "(") - 1, f"Unexpected type definitions in {owner}")
        result[key] = {"constructor": split_arguments(constructor), "definitions": entries}
    return result


def creative(root, symbols):
    text = source(root, "item/ModItemGroups")
    vbp = [symbols[name] for name in re.findall(r"entries\.add\((\w+\.\w+)\);", text)]
    require(len(vbp) == text.count("entries.add("), "Unconsumed creative entry")
    result = {"vbp": vbp}
    for tab, registry in (("building_blocks", "Blocks"), ("ingredients", "Items")):
        entries = re.findall(r"entries\.addAfter\(" + registry + r"\.(\w+), (\w+\.\w+)\);", text)
        result[tab] = {symbols[added]: "minecraft:" + anchor.lower() for anchor, added in entries}
        require(len(result[tab]) == len(entries), f"Duplicate entries in {tab}")
    require(len(result["building_blocks"]) + len(result["ingredients"]) == text.count("entries.addAfter("),
            "Unconsumed vanilla creative entry")
    require('Identifier.of(VanillaBlocksPlus.MOD_ID, "vbp")' in text and
            'Text.translatable("itemgroup.vanillablocksplus")' in text and "new ItemStack(ModItems.VBP_TITLE)" in text,
            "Unexpected creative tab id, title or icon")
    return result


def mappings(root, symbols):
    tables, audit = {}, {}
    for key, (owner, method, count) in MAPPING_SPECS.items():
        text = source(root, "registry/" + owner)
        hits = re.findall(r"\b" + method + r"\((ModBlocks2?\.\w+), ([^;]+)\);", text)
        require(len(hits) == count, f"Expected {count} calls for {key}, found {len(hits)}")
        table, duplicate_keys = {}, []
        for symbol, value in hits:
            block = symbols[symbol]
            if key == "flammability":
                value = [int(n) for n in split_arguments(value)]
                require(len(value) == 2, f"Invalid fire mapping for {block}")
            elif key == "fuel":
                value = int(value)
            else:
                value = symbols[value]
            if block in table:
                duplicate_keys.append({"id": block, "old": table[block], "new": value})
            table[block] = value
        tables[key] = table
        reverse = Counter(table.values()) if key not in {"flammability", "fuel"} else {}
        audit[key] = {"calls": len(hits), "effective": len(table), "duplicate_keys": duplicate_keys,
                      "duplicate_targets": {k: n for k, n in reverse.items() if n > 1}}
    return tables, audit


def client_mappings(root, symbols):
    text = source(root, "registry/TransparentBlocksRegistry")
    result = {}
    for layer, fields in re.findall(r"putBlocks\(RenderLayer.get(\w+)\(\),([^;]+)\);", text):
        result[layer.lower()] = [symbols[name] for name in split_arguments(fields)]
    require(set(result) == {"cutout", "translucent"} and text.count("putBlocks(") == 2, "Unexpected layer assignment")
    text = source(root, "registry/FoliageBlocksRegistry")
    # A callback can contain return statements ending in ');', so delimit
    # registrations by the next ColorProviderRegistry invocation instead.
    entries = re.split(r"ColorProviderRegistry\.(?:BLOCK|ITEM)\.register\(", text)[1:]
    require(len(entries) == 3, "Unexpected foliage providers")
    for body in entries:
        require("FoliageColors.getDefaultColor()" in body, "Unknown foliage colour fallback")
        name = "grass" if "getGrassColor" in body else "foliage" if "getFoliageColor" in body else "item"
        result[name] = [symbols[ref] for ref in re.findall(r"ModBlocks2?\.\w+", body)]
    require(len(result) == 5, "Missing client map")
    return result


def extract(upstream):
    head = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    require(head == COMMIT, f"Unexpected upstream {head}")
    changed = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain", "--",
                                       "src/main", "gradle.properties", "LICENSE"], text=True)
    require(not changed, "Source has local changes:\n" + changed)
    props = (upstream / "gradle.properties").read_text(encoding="utf-8").splitlines()
    require("minecraft_version=1.21.1" in props and "mod_version=2.1.0" in props, "Unexpected Minecraft or mod version")
    root = upstream / "src/main/java" / JAVA_ROOT
    require('MOD_ID = "vanillablocksplus"' in source(root, "VanillaBlocksPlus"), "Unexpected namespace")
    blocks, standalone, items, symbols = registrations(root)
    tabs = creative(root, symbols)
    tables, audit = mappings(root, symbols)
    return {
        "source": {"revision": COMMIT, "minecraft": "1.21.1", "version": "2.1.0", "sha256": HASHES},
        "blocks": blocks, "items": items, "standalone": standalone, "types": types(root),
        "mappings": tables, "mapping_audit": audit, "creative": tabs,
        "creative_tab": {"id": NAMESPACE + "vbp", "title": "itemgroup.vanillablocksplus", "icon": symbols["ModItems.VBP_TITLE"]},
        "client": client_mappings(root, symbols),
    }


def summary(data):
    blocks, tabs = data["blocks"], data["creative"]
    return {
        "source": data["source"],
        "counts": {"blocks": len(blocks), "items": len(data["items"]), "standalone": len(data["standalone"])},
        "families": Counter(block["family"] for block in blocks.values()),
        "schemas": len({json_bytes(block["properties"]) for block in blocks.values()}),
        "mappings": data["mapping_audit"],
        "client": {k: {"calls": len(v), "unique": len(set(v))} for k, v in data["client"].items()},
        "creative": {k: {"calls": len(v), "unique": len(set(v))} for k, v in tabs.items()},
        "outside_vbp": sorted(set(data["items"]) - set(tabs["vbp"])),
        "outside_all_tabs": sorted(set(data["items"]).difference(*tabs.values())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=UPSTREAM)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--write", action="store_true", help="write manifests; default verifies the existing freeze")
    args = parser.parse_args()
    data = extract(args.upstream)
    report = summary(data)
    save_or_check(args.out / "expected.json", json_bytes(data, compact=True), args.write)
    save_or_check(args.out / "summary.json", json_bytes(report), args.write)
    for group in ("blocks", "items"):
        save_or_check(args.out / (group + ".txt"), id_bytes(data[group]), args.write)
    print(json_bytes(report).decode(), end="")


if __name__ == "__main__":
    main()
