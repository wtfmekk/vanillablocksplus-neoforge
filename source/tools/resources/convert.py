#!/usr/bin/env python3
"""Rebuild local resources from the pinned release, accounting for every source file."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

from packs import (HERE, LANG, MOD, RELEASE, RELEASE_SHA512, SOURCE, TARGET, VANILLA,
                   VANILLA_SHA1, Pack, asset, emit, encode, fingerprint, parse,
                   read_folder, read_jar, require, target_files, texture_id)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixes.overlay import apply as apply_fixes

# Minecraft 1.21.1 only loads the singular data directories. Do not activate obsolete
# vanilla replacements, a zero-count copper recipe, or two sample stripping tags.
LEGACY = {
    "data/minecraft/advancements/recipes/misc/copper_ingot_from_waxed_copper_block.json",
    "data/minecraft/recipes/copper_ingot_from_waxed_copper_block.json",
    "data/minecraft/recipes/iron_bars.json",
    "data/minecraft/recipes/iron_trapdoor.json",
    "data/minecraft/recipes/nether_brick_fence.json",
    "data/minecraft/recipes/red_sandstone_stairs.json",
    "data/minecraft/recipes/sandstone_stairs.json",
    f"data/{MOD}/tags/blocks/strippable_blocks.json",
    f"data/{MOD}/tags/blocks/stripped_blocks.json",
}
EMPTY_FABRIC = "data/fabric/tags/block/needs_tool_level_4.json"
# Static copies of the first frame of animated stems. All affected models already
# reference the stem sprites. A hyphae *model* ID is distinct from a texture ID.
UNUSED_FRAMES = {"assets/minecraft/textures/block/" + kind + "_hyphae.png"
                 for kind in ("crimson", "warped")}
HELPERS = {
    "leaves_def": ("minecraft:block/azalea_leaves", "Leaves Template"),
    "log_def": ("minecraft:block/oak_log", "Log Template"),
    "nether_def": ("minecraft:block/crimson_stem", "Nether Stem Template"),
}
PROVIDERS = {
    "Tags for minecraft:block": "ModBlockTagProvider",
    "Tags for minecraft:item": "ModItemTagProvider",
    "Block Loot Tables": "ModLootTableProvider",
    "Model Definitions": "ModModelProvider",
    "Recipes": "ModRecipeProvider",
}


def audit_source(root: Path, release: Pack) -> dict:
    base = root / "src/main"
    static = read_folder(base / "resources")
    generated = read_folder(base / "generated")
    require(not (static.keys() & generated.keys()), "overlap between static and generated files")
    combined = static | generated
    require(combined.keys() == release.keys(), "source / release resource paths differ")
    line_endings = []
    for name, raw in sorted(combined.items()):
        if raw != release[name]:
            require(name.endswith(".json") and raw.replace(b"\r\n", b"\n") ==
                    release[name].replace(b"\r\n", b"\n"), f"source / release differ: {name}")
            line_endings.append(name)
    java = base / "java/net/fellter/vanillablocksplus"
    bootstrap = (java / "VanillaBlocksPlusDataGenerator.java").read_text(encoding="utf-8")
    require(re.findall(r"pack\.addProvider\((\w+)::new\)", bootstrap) == list(PROVIDERS.values()),
            "upstream data generator changed")
    providers = {}
    seen = set()
    stale = {}
    for cache in sorted((base / "generated/.cache").glob("*")):
        header, *entries = cache.read_text(encoding="utf-8").splitlines()
        require(header.startswith("// 1.21.1\t"), f"unexpected cache version in {cache}")
        provider = PROVIDERS[header.split("Vanilla+ Blocks/")[1]]
        require(provider not in providers, f"duplicate provider {provider}")
        require((java / "datagen" / (provider + ".java")).is_file(), f"missing {provider}")
        providers[provider] = len(entries)
        for entry in entries:
            digest, path = entry.replace("\\", "/").split(" ", 1)
            require(path not in seen, f"duplicate provider entry for {path}")
            seen.add(path)
            raw = release[path]
            actual = hashlib.sha1(raw).hexdigest()
            if actual != digest:
                stale[path] = {"provider": provider, "cache_sha1": digest, "release_sha1": actual}
    require(seen == generated.keys(), "provider manifests differ from generated resources")
    return {
        "static": len(static), "generated": len(generated), "providers": providers,
        "line_endings_only": line_endings, "stale_cache_entries": dict(sorted(stale.items())),
    }


def helper_resources(files: Pack, vanilla: Pack) -> dict:
    labels = {}
    for key, (model, label) in HELPERS.items():
        require(asset("models", model) in vanilla, f"missing helper parent {model}")
        state = f"assets/{MOD}/blockstates/{key}.json"
        item = f"assets/{MOD}/models/item/{key}.json"
        require(state not in files and item not in files, f"unexpected existing helper assets: {key}")
        files[state] = encode({"variants": {"": {"model": model}}})
        files[item] = encode({"parent": model})
        labels[f"block.{MOD}.{key}"] = label
    labels[f"item.{MOD}.vbp_title"] = "Vanilla+ Blocks"
    raw = files[LANG]
    existing = parse(raw)
    require(existing.keys().isdisjoint(labels), "unexpected helper translations")
    # Preserve the existing file's order, grouping, and line endings.
    delta = encode(labels).decode("utf-8").removeprefix("{\n").removesuffix("\n}\n")
    files[LANG] = (raw.removesuffix(b"\r\n}") + b",\r\n" +
                   delta.replace("\n", "\r\n").encode("utf-8") + b"\r\n}")
    require(parse(files[LANG]) == existing | labels, "translation edit changed existing keys")
    return labels


def convert(release: Pack, vanilla: Pack) -> tuple[Pack, dict]:
    aliases = parse((HERE / "vanilla-textures.json").read_bytes())
    require(LEGACY | UNUSED_FRAMES <= release.keys(), "obsolete resource inventory changed")
    require(parse(release[EMPTY_FABRIC]) == {"values": []}, "Fabric tool tag has members")
    skip = LEGACY | UNUSED_FRAMES | {EMPTY_FABRIC}
    redirect = {}
    for old, new in aliases.items():
        require(old in release and new in vanilla, f"unresolved texture substitution {old} -> {new}")
        require(release.get(old + ".mcmeta") == vanilla.get(new + ".mcmeta"),
                f"animation metadata mismatch for {old}")
        skip.add(old)
        if old + ".mcmeta" in release:
            skip.add(old + ".mcmeta")
        redirect[texture_id(old)] = texture_id(new)
    files = {}
    inherited = []
    overrides = []
    used = Counter()
    for name, raw in sorted(release.items()):
        if name in skip:
            continue
        if "/models/" in name and name.endswith(".json"):
            model = parse(raw)
            for field, rid in model.get("textures", {}).items():
                if rid.startswith("#"):
                    continue
                require(asset("textures", rid, ".png") not in UNUSED_FRAMES, f"referenced {rid}")
                if rid in redirect:
                    replacement = redirect[rid]
                    used[rid] += 1
                    model["textures"][field] = replacement
                    # Verify that only a texture value changed, never a parent or model reference.
                    raw = raw.replace(f'"{rid}"'.encode(), f'"{replacement}"'.encode())
            require(parse(raw) == model, f"unsafe model substitution {name}")
        if name.startswith("assets/minecraft/") and name in vanilla:
            if raw == vanilla[name]:
                inherited.append(name)
                continue
            overrides.append(name)
        files[name] = raw
    require(len(files) + len(inherited) + len(skip) == len(release), "unaccounted resource")
    labels = helper_resources(files, vanilla)
    files = apply_fixes(files)
    changes = {
        "release": {"files": len(release), "fingerprint": fingerprint(release)},
        "output": {"files": len(files), "fingerprint": fingerprint(files)},
        "omitted_legacy": sorted(LEGACY),
        "omitted_empty_fabric_tag": EMPTY_FABRIC,
        "omitted_unused_static_frames": sorted(UNUSED_FRAMES),
        "inherited_vanilla_json": inherited,
        "upstream_vanilla_overrides_preserved": overrides,
        "inherited_textures": {old: {"target": new, "fields": used[old]}
                               for old, new in sorted(redirect.items())},
        "added_labels": labels,
        "added": sorted(files.keys() - release.keys()),
        "changed": sorted(n for n in files.keys() & release.keys() if files[n] != release[n]),
        "removed": sorted(release.keys() - files.keys()),
    }
    return files, changes


def compare(expected: Pack, actual: Pack) -> dict:
    return {
        "missing": sorted(expected.keys() - actual.keys()),
        "unexpected": sorted(actual.keys() - expected.keys()),
        "different": sorted(n for n in actual.keys() & expected.keys() if actual[n] != expected[n]),
    }


def populate(target: Path, files: Pack) -> None:
    """Create only absent outputs. Require a fresh staging tree if any content would change."""
    existing = target_files(target) if target.exists() else {}
    delta = compare(files, existing)
    conflicts = delta["unexpected"] + delta["different"]
    require(not conflicts, f"would replace existing resources, use a clean staging directory: {conflicts[:8]}")
    for name in delta["missing"]:
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(files[name])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--release", type=Path, default=RELEASE)
    parser.add_argument("--vanilla", type=Path, default=VANILLA)
    parser.add_argument("--target", type=Path, default=TARGET, help="resource root or a packaged JAR")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--write", action="store_true", help="create missing files in a clean target")
    args = parser.parse_args()
    release = read_jar(args.release, RELEASE_SHA512)
    vanilla = read_jar(args.vanilla, VANILLA_SHA1)
    source = audit_source(args.source, release)
    files, changes = convert(release, vanilla)
    if args.write:
        require(not args.target.is_file(), "cannot write to an archive")
        populate(args.target, files)
    actual = target_files(args.target)
    delta = compare(files, actual)
    emit(args.report, {"source": source, "conversion": changes, "mismatches": delta})
    print(f"Source: {source['static']} static + {source['generated']} generated from {len(source['providers'])} providers")
    print(f"Release: {len(release)} files, {len(source['line_endings_only'])} line-ending differences, "
          f"{len(source['stale_cache_entries'])} stale provider hashes")
    print(f"Converted: {len(files)} files, {len(changes['added'])} added, "
          f"{len(changes['changed'])} changed, {len(changes['removed'])} omitted")
    print(f"Expected: {fingerprint(files)}\nActual:   {fingerprint(actual)}")
    for kind, names in delta.items():
        print(f"{kind}: {len(names)} {names[:8]}")
    if any(delta.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
