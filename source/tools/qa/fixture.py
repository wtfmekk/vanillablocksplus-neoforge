"""Console fixture for a new, disposable superflat 1.21.1 world. Printing commands does not run them."""
import argparse

NAMESPACE = "vanillablocksplus:"
# Deliberately separate all positions except halves, redstone consumers and matching glass.
# Positions are on a quartz platform at y=-61 in the default superflat overworld.
PLACEMENTS = {
    (0, -60, 0): "oak_log_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]",
    (4, -60, 0): "blue_stained_glass_slab[type=double,waterlogged=false]",
    (4, -59, 0): "blue_stained_glass_door[facing=north,half=lower,hinge=right,open=false,powered=false]",
    (4, -58, 0): "blue_stained_glass_door[facing=north,half=upper,hinge=right,open=false,powered=false]",
    (5, -60, 0): "light_blue_stained_glass_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]",
    (6, -60, 0): "light_blue_stained_glass_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]",
    (7, -60, 0): "blue_stained_glass_wall",
    (8, -60, 0): "cyan_stained_glass_fence",
    (12, -60, 0): "oak_leaves_slab[type=bottom,waterlogged=false]",
    (13, -60, 0): "oak_leaves_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]",
    (14, -60, 0): "oak_leaves_fence",
    (15, -60, 0): "grass_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]",
    (16, -60, 0): "grass_slab[type=bottom,waterlogged=false]",
    (0, -60, 12): "waxed_weathered_copper_fence_gate[facing=east,in_wall=false,open=true,powered=false]",
    (2, -60, 12): "chiseled_copper_fence_gate[facing=west,in_wall=false,open=false,powered=false]",
    (4, -60, 12): "redstone_ore_slab[lit=false,type=top,waterlogged=false]",
    (6, -60, 12): "slime_stairs[facing=south,half=top,shape=straight,waterlogged=false]",
    (8, -60, 12): "wet_sponge_slab[type=double,waterlogged=false]",
    # setblock bypasses item placement. Install the lamp first so its neighbor update triggers.
    (11, -60, 12): "minecraft:redstone_lamp",
    (10, -60, 12): "redstone_wall",
    (13, -60, 12): "minecraft:oak_log[axis=z]",
    (15, -60, 12): "sponge_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]",
    (17, -55, 12): "sand_slab[type=double,waterlogged=false]",
    (19, -60, 12): "blue_concrete_powder_slab[type=bottom,waterlogged=false]",
    (20, -60, 12): "minecraft:water",
    (23, -60, 12): "oak_wood_door[facing=west,half=lower,hinge=left,open=true,powered=false]",
    (23, -59, 12): "oak_wood_door[facing=west,half=upper,hinge=left,open=true,powered=false]",
    (23, -60, 0): "oak_wood_stairs[facing=north,half=bottom,shape=straight,waterlogged=true]",
    (24, -60, 0): "blue_stained_glass_slab[type=bottom,waterlogged=true]",
    (25, -60, 0): "light_blue_stained_glass_stairs[facing=north,half=bottom,shape=straight,waterlogged=true]",
}


def id_of(block):
    return block if ":" in block else NAMESPACE + block


def coordinates(pos):
    return " ".join(map(str, pos))


def setup():
    yield from [
        "forceload add -16 -16 31 31", "gamerule doDaylightCycle false",
        "gamerule doWeatherCycle false", "gamerule doMobSpawning false", "gamerule randomTickSpeed 0",
        "time set noon", "weather clear", "scoreboard objectives add vbpqa dummy",
        "fill -6 -61 -3 30 -61 16 minecraft:quartz_block", "setworldspawn 0 -60 5",
        "gamerule spawnRadius 0", "fill 18 -60 11 21 -60 13 minecraft:glass",
        "fill 22 -60 -1 26 -60 1 minecraft:quartz_block"
    ]
    for pos, block in PLACEMENTS.items():
        yield f"setblock {coordinates(pos)} {id_of(block)}"


def expected(stripped=False, interacted=False):
    result = dict(PLACEMENTS)
    result[(17, -60, 12)] = result.pop((17, -55, 12))
    result[(19, -60, 12)] = "blue_concrete_slab[type=bottom,waterlogged=false]"
    result[(11, -60, 12)] = "minecraft:redstone_lamp[lit=true]"
    if stripped:
        result[(0, -60, 0)] = "str_" + result[(0, -60, 0)]
    if interacted:
        result[(-4, -60, 0)] = "copper_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]"
        for y in (-59, -58):
            result[(4, y, 0)] = result[(4, y, 0)].replace("open=false", "open=true")
    return result


def checks(phase, stripped=False, interacted=False):
    for i, (pos, state) in enumerate(expected(stripped, interacted).items()):
        marker = f"verified_{phase}_{i:02}"
        command = f"execute if block {coordinates(pos)} {id_of(state)} run scoreboard players set {marker} vbpqa 1"
        yield marker, command


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["place", "initial", "stripped", "acted", "reload", "restart"])
    args = parser.parse_args()
    if args.phase == "place":
        print(*setup(), sep="\n")
    else:
        for _, command in checks(args.phase, args.phase != "initial", args.phase in ("acted", "reload", "restart")):
            print(command)
