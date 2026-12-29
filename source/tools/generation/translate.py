"""Translate the pinned registry expressions from Yarn 1.21.1+build.3 to Mojang names."""

from __future__ import annotations

import re
from dataclasses import dataclass

from source import Block, Catalog, TypeTable, require

SOUNDS = {
    "AMETHYST_BLOCK": "AMETHYST",
    "BONE": "BONE_BLOCK",
    "CORAL": "CORAL_BLOCK",
    "HONEY": "HONEY_BLOCK",
    "MOSS_BLOCK": "MOSS",
    "NETHERITE": "NETHERITE_BLOCK",
    "NETHER_STEM": "STEM",
    "SLIME": "SLIME_BLOCK",
}
COLORS = {"PALE_GREEN": "GRASS", "RED": "COLOR_RED"}
METHODS = {
    "create": "of",
    "copy": "ofFullCopy",
    "mapColor": "mapColor",
    "instrument": "instrument",
    "sounds": "sound",
    "strength": "strength",
    "burnable": "ignitedByLava",
    "requiresTool": "requiresCorrectToolForDrops",
    "ticksRandomly": "randomTicks",
    "nonOpaque": "noOcclusion",
    "allowsSpawning": "isValidSpawn",
    "suffocates": "isSuffocating",
    "blockVision": "isViewBlocking",
    "pistonBehavior": "pushReaction",
    "solidBlock": "isRedstoneConductor",
}
# These are the complete signatures before adding oxidation level or hardened target.
SHAPES = {
    "StairsBlock": ("state", "properties"),
    "SlabBlock": ("properties",),
    "ButtonBlock": ("set", "ticks", "properties"),
    "PressurePlateBlock": ("set", "properties"),
    "FenceBlock": ("properties",),
    "FenceGateBlock": ("wood", "properties"),
    "DoorBlock": ("set", "properties"),
    "TrapdoorBlock": ("set", "properties"),
    "WallBlock": ("properties",),
}
NATIVE = {
    "Block": "Block",
    "StairsBlock": "StairBlock",
    "SlabBlock": "SlabBlock",
    "ButtonBlock": "ButtonBlock",
    "PressurePlateBlock": "PressurePlateBlock",
    "FenceBlock": "FenceBlock",
    "FenceGateBlock": "FenceGateBlock",
    "DoorBlock": "DoorBlock",
    "TrapdoorBlock": "TrapDoorBlock",
    "WallBlock": "WallBlock",
    "OxidizableStairsBlock": "WeatheringCopperStairBlock",
    "OxidizableSlabBlock": "WeatheringCopperSlabBlock",
    "OxidizableDoorBlock": "WeatheringCopperDoorBlock",
    "OxidizableTrapdoorBlock": "WeatheringCopperTrapDoorBlock",
}
PHYSICS = ("Falling", "ConcretePowder", "Sponge", "WetSponge", "Slime")
INTERACTIONS = ("Oxidizable", "Glass", "Redstone", "RedstoneOre")
CUSTOM = {
    prefix + shape: "physics" if prefix in PHYSICS else "interaction"
    for prefix in PHYSICS + INTERACTIONS for shape in SHAPES
    if prefix + shape not in NATIVE and prefix + shape not in
    ("SpongeDoorBlock", "WetSpongeDoorBlock", "RedstoneOreWallBlock")
}


def signature(block: Block) -> tuple[str, ...]:
    name = block.family
    require(name in NATIVE or name in CUSTOM, f"Unknown constructor {name}")
    if name == "Block":
        require(block.path in ("leaves_def", "log_def", "nether_def"), f"Unexpected raw Block {block.path}")
        return ("properties",)
    shape, = [s for s in SHAPES if name.endswith(s)]
    args = SHAPES[shape]
    if name.startswith("ConcretePowder"):
        return (*args, "hardened")
    if name.startswith("Oxidizable"):
        if shape in ("DoorBlock", "TrapdoorBlock"):
            return ("set", "weather", "properties")
        return ("weather", *args)
    return args


def sound(value: str) -> str:
    match = re.fullmatch(r"BlockSoundGroup\.([A-Z_]+)", value)
    require(match is not None, f"Unknown sound expression {value}")
    return "SoundType." + SOUNDS.get(match[1], match[1])


def type_name(value: str, table: TypeTable, name: str) -> str:
    owner, _, field = value.partition(".")
    require(re.fullmatch("[A-Z_]+", field) is not None, f"Invalid {name} field {field}")
    if owner == name:
        return value
    require(owner == "Mod" + name and field in table.rows, f"Unknown {name} reference {value}")
    return f"Generated{name}s.{field}"


def type_constructor(table: TypeTable, name: str) -> list[str]:
    # Keep all flags, activation rules and individual open/close/click sounds in source order.
    args = table.args
    expected = (
        ["name", "canOpenByHand", "true", "true", "BlockSetType.ActivationRule.EVERYTHING", "sounds"]
        if name == "BlockSetType" else
        ["name", "blockSetType", "blockSoundGroup", "BlockSoundGroup.HANGING_SIGN"]
    )
    require(args[:len(expected)] == expected, f"Unknown {name} factory {args!r}")
    prefix = [v.replace("ActivationRule", "PressurePlateSensitivity").replace("BlockSoundGroup.", "SoundType.")
              for v in expected]
    events = args[len(prefix):]
    require(len(events) == (8 if name == "BlockSetType" else 2), f"Wrong number of {name} events")
    for event in events:
        require(re.fullmatch(r"SoundEvents\.BLOCK_[A-Z_]+", event) is not None, f"Invalid {event}")
    return prefix + [event.replace(".BLOCK_", ".") for event in events]


@dataclass(frozen=True)
class Factory:
    block: Block
    target: str
    args: list[str]


class Translator:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog
        self.previous: dict[str, str] = {}

    def reference(self, value: str, owner: str) -> str:
        if re.fullmatch(r"Blocks\.[A-Z0-9_]+", value):
            return value
        symbol = value if "." in value else f"{owner}.{value}"
        require(symbol in self.previous, f"Unknown or forward block reference {symbol}")
        return f'block("{self.previous[symbol]}")'

    def properties(self, value: str, owner: str) -> str:
        value = value.replace(" ", "")
        base = re.match(r"(?:AbstractBlock\.)?Settings\.(create|copy)\(([^()]*)\)", value)
        require(base is not None, f"Unsupported properties {value}")
        method, arg = base.groups()
        require(bool(arg) == (method == "copy"), f"Incorrect argument for {method}")
        ref = self.reference(arg, owner) if arg else ""
        result = f"Properties.{METHODS[method]}({ref})"
        # Full copying vanilla bedrock also copies its EMPTY loot key.
        if ref == "Blocks.BEDROCK":
            result = "bedrockProperties()"
        tail = value[base.end():]
        while tail:
            call = re.match(r"\.(\w+)\(([^()]*)\)", tail)
            require(call is not None, f"Invalid settings chain near {tail}")
            name, arg = call.groups()
            if name == "sounds":
                arg = sound(arg)
            elif name == "mapColor":
                arg = "MapColor." + COLORS[arg.removeprefix("MapColor.")]
            elif name == "instrument":
                require(arg in ("NoteBlockInstrument.BASS", "NoteBlockInstrument.BASEDRUM"), f"Unexpected {arg}")
            elif name == "strength":
                require(re.fullmatch(r"\d+\.\d+[fF](?:,\d+\.\d+[fF])?", arg) is not None, f"Bad strength {arg}")
                arg = arg.replace(",", ", ")
            elif name == "allowsSpawning" and arg == "Blocks::canSpawnOnLeaves":
                arg = "Blocks::ocelotOrParrot"
            elif name in ("suffocates", "blockVision", "solidBlock") and arg == "Blocks::never":
                # The three-argument Blocks.never is private in 1.21.1.
                arg = "(state, level, pos) -> false"
            elif name == "pistonBehavior" and arg == "PistonBehavior.DESTROY":
                arg = "PushReaction.DESTROY"
            elif arg or name not in ("burnable", "requiresTool", "ticksRandomly", "nonOpaque"):
                raise ValueError(f"Unsupported settings call {call[0]}")
            result += f".{METHODS[name]}({arg})"
            tail = tail[call.end():]
        return result

    def convert(self, kind: str, value: str, owner: str) -> str:
        if kind == "properties":
            return self.properties(value, owner)
        if kind == "state" and value.endswith(".getDefaultState()"):
            return self.reference(value.removesuffix(".getDefaultState()"), owner) + ".defaultBlockState()"
        if kind == "set":
            return type_name(value, self.catalog.sets, "BlockSetType")
        if kind == "wood":
            return type_name(value, self.catalog.woods, "WoodType")
        if kind == "ticks" and value.isdecimal():
            return value
        if kind == "weather" and re.fullmatch(r"Oxidizable\.OxidationLevel\.(UNAFFECTED|EXPOSED|WEATHERED|OXIDIZED)", value):
            return value.replace("Oxidizable.OxidationLevel.", "WeatherState.")
        if kind == "hardened":
            require(not value.startswith("Blocks."), f"Unexpected concrete target {value}")
            return self.reference(value, owner)
        raise ValueError(f"Unknown {kind} argument {value!r}")

    def factories(self) -> list[Factory]:
        result = []
        for block in self.catalog.blocks:
            owner = block.symbol.split(".")[0]
            try:
                kinds = signature(block)
                args = [self.convert(kind, arg, owner) for kind, arg in zip(kinds, block.args, strict=True)]
            except (ValueError, KeyError) as e:
                raise ValueError(f"{owner}.java:{block.line} {block.path} {e}") from e
            target = block.family if block.family in CUSTOM else NATIVE[block.family]
            result.append(Factory(block, target, args))
            self.previous[block.symbol] = block.path
        require(set(CUSTOM) == {f.target for f in result if f.target in CUSTOM}, "Unconsumed custom classes")
        return result
