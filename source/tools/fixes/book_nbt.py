"""Read the complete recipeBook list from one isolated Java 1.21.1 player's saved NBT.

For local QA only. The vanilla chat rendering of "data get" folds lists above 128 entries.
No files are changed and no player metadata other than the recipe identifiers is exported.
"""
from __future__ import annotations

import gzip
from pathlib import Path
import struct


def recipe_book(playerdata: Path) -> list[str]:
    (player,) = playerdata.glob("*.dat")
    with gzip.open(player, "rb") as stream:
        def take(count):
            if count < 0 or count > 16_777_216:
                raise ValueError(f"Unexpected NBT size {count}")
            chunk = stream.read(count)
            if len(chunk) != count:
                raise EOFError("Truncated player NBT")
            return chunk

        def number(fmt):
            return struct.unpack(">" + fmt, take(struct.calcsize(">" + fmt)))[0]

        def text():
            # Unrelated string tags can contain Java modified UTF-8. Recipe IDs are ASCII.
            return take(number("H")).decode("utf-8", "surrogateescape")

        def read(kind, depth=0):
            if depth > 64:
                raise ValueError("Unexpected NBT depth")
            if 1 <= kind <= 6:
                return number("bhiqfd"[kind - 1])
            if kind in (7, 11, 12):
                return take(number("i") * {7: 1, 11: 4, 12: 8}[kind])
            if kind == 8:
                return text()
            if kind == 9:
                member_type, size = number("B"), number("i")
                if not 0 <= size <= 1_000_000:
                    raise ValueError("Unexpected list size")
                return [read(member_type, depth + 1) for _ in range(size)]
            if kind == 10:
                values = {}
                while child := number("B"):
                    name = text()
                    if name in values:
                        raise ValueError("Duplicate NBT key")
                    values[name] = read(child, depth + 1)
                return values
            raise ValueError(f"Unexpected NBT type {kind}")

        if number("B") != 10 or text():
            raise ValueError("Expected unnamed root compound")
        recipes = read(10)["recipeBook"]["recipes"]
        if stream.read(1) or not isinstance(recipes, list) or not all(isinstance(k, str) and k.isascii() for k in recipes):
            raise ValueError("Malformed player NBT or recipe list")
        if len(set(recipes)) != len(recipes):
            raise ValueError("Duplicate recipe discovery")
        return recipes
