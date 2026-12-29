#!/usr/bin/env python3
"""Optional read-only Pillow verification of the pinned vanilla texture references."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image

from packs import (HERE, RELEASE, RELEASE_SHA512, VANILLA, VANILLA_SHA1, Pack, emit,
                   parse, read_jar, require)


def pixel_key(raw: bytes) -> tuple:
    with Image.open(BytesIO(raw)) as image:
        return image.size, sha256(image.convert("RGBA").tobytes()).digest()


def find_aliases(upstream: Pack, vanilla: Pack) -> dict:
    index = defaultdict(list)
    for name, raw in sorted(vanilla.items()):
        if name.startswith("assets/minecraft/textures/") and name.endswith(".png"):
            index[pixel_key(raw)].append(name)
    matches = {}
    for name, raw in sorted(upstream.items()):
        if name.endswith(".png"):
            options = index.get(pixel_key(raw), [])
            if options:
                # Quartz top and side have identical pixels. Match the top of a trapdoor.
                target = next((m for m in options if m.endswith("/quartz_block_top.png")), options[0])
                require(upstream.get(name + ".mcmeta") == vanilla.get(target + ".mcmeta"),
                        f"texture animation mismatch {name} -> {target}")
                matches[name] = target
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=RELEASE)
    parser.add_argument("--vanilla", type=Path, default=VANILLA)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    upstream = read_jar(args.release, RELEASE_SHA512)
    vanilla = read_jar(args.vanilla, VANILLA_SHA1)
    aliases = find_aliases(upstream, vanilla)
    emit(args.report, aliases)
    require(aliases == parse((HERE / "vanilla-textures.json").read_bytes()),
            "reference texture inventory differs")
    print(f"Verified {len(aliases)} vanilla texture aliases, all RGBA pixels, dimensions and animation metadata agree")


if __name__ == "__main__":
    main()
