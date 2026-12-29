"""Validate the vanilla + mod model graph and every state in the frozen schema."""

from __future__ import annotations

import math
import struct
import zlib
from collections import Counter
from itertools import product

from packs import MOD, Pack, asset, parse, require


def fully_qualified(rid: str) -> str:
    return rid if ":" in rid else "minecraft:" + rid


def check_png(raw: bytes, meta: bytes | None):
    """Validate PNG chunks, image rows and Minecraft's animation layout."""
    require(raw.startswith(b"\x89PNG\r\n\x1a\n"), "PNG signature")
    pos = 8
    data = bytearray()
    while pos < len(raw):
        length, kind = struct.unpack_from(">I4s", raw, pos)
        content = raw[pos + 8:pos + 8 + length]
        checksum, = struct.unpack_from(">I", raw, pos + 8 + length)
        require(zlib.crc32(kind + content) == checksum, f"invalid {kind} CRC")
        if pos == 8:
            require(kind == b"IHDR", "missing image header")
            width, height, depth, color, compression, filter_type, interlace = struct.unpack(">IIBBBBB", content)
            require(0 < width <= 512 and width <= height <= 512 and depth in (4, 8), "invalid sprite dimensions")
            require(compression == filter_type == interlace == 0, "unexpected PNG format")
        if kind == b"IDAT":
            data.extend(content)
        pos += length + 12
    require(pos == len(raw) and kind == b"IEND", "missing PNG end")
    stride = (width * {2: 3, 3: 1, 6: 4}[color] * depth + 7) // 8 + 1
    pixels = zlib.decompress(data)
    require(len(pixels) == height * stride and max(pixels[::stride]) <= 4, "invalid image rows")
    if meta is None:
        require(width == height, "animation metadata missing")
        return
    animation = parse(meta)["animation"]
    require(height % width == 0, "partial animation frame")
    require(animation.get("frametime", 1) > 0 and isinstance(animation.get("interpolate", False), bool),
            "invalid animation settings")
    require(all(0 <= frame < height // width for frame in animation.get("frames", [])), "invalid frame")


class Models:
    def __init__(self, files: Pack, expected: dict):
        self.files = files
        client = expected["client"]
        self.block_tint = set(client["foliage"] + client["grass"])
        self.item_tint = set(client["item"])
        self.layers = set(client["cutout"] + client["translucent"])
        self.blocks = expected["blocks"]
        self.parents = {}
        self.geometry = {}
        self.textures = set()
        self.stats = Counter()

    def resolve(self, rid: str, stack: tuple = ()):
        """Fold parent dictionaries first. A child's texture assignment can satisfy a parent alias."""
        if rid == "minecraft:builtin/generated":
            return {}, [], True
        if rid in self.parents:
            return self.parents[rid]
        require(rid not in stack and len(stack) < 128, f"model parent cycle: {stack + (rid,)}")
        path = asset("models", rid)
        require(path in self.files, f"missing model {rid}")
        model = parse(self.files[path])
        textures, elements, generated = {}, [], False
        if "parent" in model:
            parent = fully_qualified(model["parent"])
            textures, elements, generated = self.resolve(parent, stack + (rid,))
        current = (textures | model.get("textures", {}), model.get("elements", elements), generated)
        self.parents[rid] = current
        return current

    def check(self, rid: str) -> set[int]:
        if rid in self.geometry:
            return self.geometry[rid]
        textures, elements, generated = self.resolve(rid)
        require(generated or elements, f"{rid} has no geometry")
        refs = {"#layer0" if generated else "#particle"}
        tints = {0} if generated else set()
        for element in elements:
            for face in element["faces"].values():
                refs.add(face["texture"])
                if "tintindex" in face:
                    tints.add(face["tintindex"])
        for key in sorted(refs):
            seen = set()
            value = key
            while value.startswith("#"):
                require(value not in seen and value[1:] in textures, f"{rid} invalid texture alias {value}")
                seen.add(value)
                value = textures[value[1:]]
            path = asset("textures", value, ".png")
            require(path in self.files, f"{rid} missing texture {value}")
            self.textures.add(path)
        self.geometry[rid] = tints
        return tints

    def item(self, rid: str):
        model = rid.replace(":", ":item/")
        tints = self.check(model)
        if rid in self.item_tint:
            require(0 in tints, f"no inventory tint for {rid}")
            self.stats["tinted_items"] += 1
        self.stats["item_models"] += 1

    def selection(self, block: str, value: dict):
        require(set(value) <= {"model", "uvlock", "x", "y", "weight"}, "unknown model option")
        require(all(value.get(key, 0) in {0, 90, 180, 270} for key in ("x", "y")), "invalid rotation")
        require(isinstance(value.get("uvlock", False), bool) and value.get("weight", 1) > 0,
                "invalid UV lock or weight")
        model = fully_qualified(value["model"])
        tints = self.check(model)
        # The grass door's lower half consists of untinted dirt. Only its upper half grows grass.
        if block in self.block_tint and not model.startswith(f"{MOD}:block/grass_door_bottom_"):
            require(0 in tints, f"no block tint for {model}")
            self.stats["tinted_model_selections"] += 1

    def variants(self, block: str, schema: dict, variants: dict):
        signatures = set()
        axes = set()
        for key, value in variants.items():
            pairs = [part.split("=") for part in key.split(",")] if key else []
            terms = dict(pairs)
            require(len(terms) == len(pairs), f"repeated property in {key}")
            require(all(k in schema and v in schema[k] for k, v in terms.items()), f"unknown selector {key}")
            axes.add(tuple(sorted(terms)))
            signatures.add(tuple(terms[k] for k in sorted(terms)))
            self.selection(block, value)
        require(len(axes) == 1, "missing or inconsistent selector axes")
        expected = set(product(*(schema[prop] for prop in axes.pop())))
        require(expected == signatures and len(variants) == len(signatures), "incomplete or overlapping variants")
        self.stats["variant_selectors"] += len(variants)

    def multipart(self, block: str, schema: dict, rules: list):
        """Check side and post coverage for every permitted wall/fence state."""
        dirs = ("east", "north", "south", "west")
        active = ["up"] if "up" in schema else []
        axes = tuple(active) + dirs
        for rule in rules:
            require(set(rule) <= {"apply", "when"}, "unknown multipart key")
            selector = rule.get("when", {})
            require(all(k in axes and v in schema[k] for k, v in selector.items()),
                    f"unknown multipart selector {selector}")
            self.selection(block, rule["apply"])
        # Waterlogging/ore lighting do not affect any selector. Count each equivalent state.
        copies = math.prod(len(values) for name, values in schema.items() if name not in axes)
        tests = [tuple(r.get("when", {}).items()) for r in rules]
        for values in product(*(schema[axis] for axis in axes)):
            state = dict(zip(axes, values))
            selected = sum(all(state[k] == v for k, v in test) for test in tests)
            wanted = int(state.get("up", "true") == "true") + sum(state[k] not in ("false", "none") for k in dirs)
            require(selected == wanted, f"{state} matched {selected} parts, expected {wanted}")
            if not selected:
                self.stats["postless_wall_states_without_sides"] += copies
        self.stats["multipart_rules"] += len(rules)

    def state(self, rid: str, d: dict):
        if rid.startswith("minecraft:"):
            # All retained upstream overrides replace the entire vanilla state space.
            require(set(d) == {"variants"} and set(d["variants"]) == {""}, "unexpected vanilla override")
            self.selection(rid, d["variants"][""])
            self.stats["vanilla_blockstate_overrides"] += 1
            return
        schema = self.blocks[rid]["properties"]
        if set(d) == {"variants"}:
            self.variants(rid, schema, d["variants"])
            self.stats["variant_blocks"] += 1
        else:
            require(set(d) == {"multipart"}, "unknown blockstate format")
            self.multipart(rid, schema, d["multipart"])
            self.stats["multipart_blocks"] += 1
        self.stats["block_states"] += math.prod(len(values) for values in schema.values())
        self.stats["tinted_blocks"] += int(rid in self.block_tint)
        self.stats["layered_blocks"] += int(rid in self.layers)
        self.stats["mod_blockstates"] += 1
