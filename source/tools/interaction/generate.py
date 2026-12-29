#!/usr/bin/env python3
"""Reproduce 31 interaction block classes from pinned Yarn constructors and shape rules."""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORT = ROOT / "port" if (ROOT / "port").is_dir() else ROOT
PACKAGE = "vanillablocksplus.block.interaction"
INTERACTION = PORT / "src/main/java/vanillablocksplus/block/interaction"
PINNED_CLASSES = "1ff8ca27c624137959cb8aee25661055109df01540184755d3a1c888ebac692a"
FAMILIES = ("copper", "glass", "redstone_block", "redstone_ore")
IMPORTS = {
    "core": "BlockPos Direction",
    "server.level": "ServerLevel",
    "util": "RandomSource",
    "world": "InteractionHand ItemInteractionResult",
    "world.entity": "Entity",
    "world.entity.player": "Player",
    "world.item": "ItemStack",
    "world.level": "BlockGetter Level",
    "world.level.block": ("Block ButtonBlock DoorBlock FenceBlock FenceGateBlock PressurePlateBlock "
                          "SlabBlock StairBlock TransparentBlock TrapDoorBlock WallBlock WeatheringCopper"),
    "world.level.block.state": "BlockBehaviour BlockState StateDefinition",
    "world.level.block.state.properties": ("BlockSetType BlockStateProperties BooleanProperty DoorHingeSide "
                                           "Half SlabType StairsShape WoodType"),
    "world.phys": "BlockHitResult",
    "world.phys.shapes": "CollisionContext Shapes VoxelShape",
}

COPPER = """
    @Override
    public WeatherState getAge() {
        return oxidationLevel;
    }

    @Override
    protected boolean isRandomlyTicking(BlockState state) {
        return WeatheringCopper.getNext(this).isPresent();
    }

    @Override
    protected void randomTick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
        changeOverTime(state, level, pos, random);
    }
"""

POWER = """
    @Override
    protected boolean isSignalSource(BlockState state) {
        return true;
    }

    @Override
    protected int getSignal(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
        return 15;
    }

    @Override
    protected int getDirectSignal(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
        return 15;
    }
"""

GLASS = """
    @Override
    protected VoxelShape getVisualShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        return Shapes.empty();
    }

    @Override
    protected float getShadeBrightness(BlockState state, BlockGetter level, BlockPos pos) {
        return 1.0F;
    }

    @Override
    protected boolean propagatesSkylightDown(BlockState state, BlockGetter level, BlockPos pos) {
        return true;
    }
"""

ORE = """
    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(LIT);
    }

    @Override
    protected void attack(BlockState state, Level level, BlockPos pos, Player player) {
        OreEffects.light(state, level, pos);
        super.attack(state, level, pos, player);
    }

    @Override
    public void stepOn(Level level, BlockPos pos, BlockState state, Entity entity) {
        if (!entity.isSteppingCarefully()) {
            OreEffects.light(state, level, pos);
        }
        super.stepOn(level, pos, state, entity);
    }

    @Override
    protected boolean isRandomlyTicking(BlockState state) {
        return state.getValue(LIT);
    }

    @Override
    protected void randomTick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
        if (state.getValue(LIT)) {
            level.setBlock(pos, state.setValue(LIT, false), Block.UPDATE_ALL);
        }
    }

    @Override
    public void animateTick(BlockState state, Level level, BlockPos pos, RandomSource random) {
        if (state.getValue(LIT)) {
            OreEffects.particles(state, level, pos);
        }
    }
"""

USE_ORE = """
    @Override
    protected ItemInteractionResult useItemOn(ItemStack stack, BlockState state, Level level, BlockPos pos,
                                              Player player, InteractionHand hand, BlockHitResult hit) {
        return OreEffects.use(stack, state, level, pos, player, hand, hit,
                ItemInteractionResult.PLACEMENT_RESULT);
    }
"""


def mojang(source: str) -> str:
    for yarn, official in [
        (r"(?:AbstractBlock\.)?Settings", "BlockBehaviour.Properties"),
        (r"(?:Oxidizable\.)?OxidationLevel", "WeatheringCopper.WeatherState"),
        ("StairsBlock", "StairBlock"), ("TrapdoorBlock", "TrapDoorBlock"),
        ("StairShape", "StairsShape"), ("BlockHalf", "Half"), ("DoorHinge", "DoorHingeSide"),
        ("Boolean", "boolean"), ("isSideInvisible", "skipRendering"),
        ("rotateYClockwise", "getClockWise"), ("rotateYCounterclockwise", "getCounterClockWise"),
    ]:
        source = re.sub(r"\b" + yarn + r"\b", official, source)
    return source.replace(".get(", ".getValue(")


def glass_rules(source: str) -> str:
    if "protected boolean isSideInvisible" not in source:
        return ""
    rules = source[source.index("protected boolean isSideInvisible"):].rstrip().removesuffix("}")
    rules = re.sub(r"^ *//DONE *\n", "", rules, flags=re.MULTILINE)
    rules = re.sub(r"\n\s*\n\s*\n", "\n\n", rules)
    rules = rules.replace("if(", "if (").replace(")\n        {", ") {")
    # In these two helpers the release rotates vertical world faces, throwing an
    # IllegalStateException during meshing. Only horizontal faces can be rotated.
    if "class GlassDoorBlock" in source or "class GlassSlabBlock" in source:
        method = "Slab" if "class GlassDoorBlock" in source else "Door"
        rules = re.sub(r"(private boolean isInvisibleTo" + method + r"\([^)]*\) \{\n)",
                       r"\1        // Rotating a vertical face around Y throws in the Fabric release.\n"
                       r"        if (direction.getAxis().isVertical()) return false;\n", rules)
    return "\n    @Override\n    " + mojang(rules).rstrip() + "\n"


def java_file(name: str, family: str, source: str) -> str:
    parent = mojang(re.search(r"extends (\w+)", source).group(1))
    declaration = re.search("public " + name + r"\((.*?)\)\s*\{\s*super\((.*?)\);", source)
    args, forwarded = declaration.groups()
    field = post = ""
    if family == "glass":
        methods = GLASS + glass_rules(source)
    elif family == "copper":
        parent += " implements WeatheringCopper"
        field = "    private final WeatherState oxidationLevel;\n\n"
        post = "        this.oxidationLevel = oxidationLevel;\n"
        methods = COPPER
    elif family == "redstone_block":
        methods = POWER
    elif family == "redstone_ore":
        field = "    public static final BooleanProperty LIT = BlockStateProperties.LIT;\n\n"
        # The original shape constructors retain the first allowed LIT value, true.
        post = "        registerDefaultState(defaultBlockState().setValue(LIT, true));\n"
        methods = ORE
        if "super.onSteppedOn" not in source:
            methods = methods.replace("        super.stepOn(level, pos, state, entity);\n", "")
        if "onUseWithItem" in source:
            result = re.search(r"\? ItemActionResult\.(\w+) :", source).group(1)
            methods += USE_ORE.replace("PLACEMENT_RESULT", result)
    else:
        raise ValueError(family)
    params = mojang(args)
    if len(name) + len(params) > 103:
        params = params.replace(", BlockBehaviour.Properties", ",\n            BlockBehaviour.Properties")
    body = (f"public final class {name} extends {parent} {{\n{field}"
            f"    public {name}({params}) {{\n        super({forwarded});\n{post}    }}\n{methods}}}\n")
    imports = sorted("import net.minecraft." + domain + "." + symbol + ";"
                     for domain, symbols in IMPORTS.items() for symbol in symbols.split()
                     if re.search(r"\b" + symbol + r"\b", body))
    if name == "GlassStairsBlock":
        imports += ["", "import static net.minecraft.world.level.block.state.properties.StairsShape.*;"]
    return (f"package {PACKAGE};\n\n" + "\n".join(imports) +
            f"\n\n// Ported from Fellter's {family}/{name}.java by tools/interaction/generate.py.\n" + body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "reference/upstream")
    parser.add_argument("--target", type=Path, default=INTERACTION)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    base = args.source / "src/main/java/net/fellter/vanillablocksplus/custom_blocks"
    digest = hashlib.sha256()
    files = {}
    for family in FAMILIES:
        for path in sorted((base / family).glob("*.java")):
            raw = path.read_text(encoding="utf-8")
            digest.update(path.stem.encode())
            digest.update(raw.encode("utf-8"))
            # Neither redstone ore wall registration uses the unused custom wall class.
            if path.stem != "RedstoneOreWallBlock":
                files[path.name] = java_file(path.stem, family, raw)
    if digest.hexdigest() != PINNED_CLASSES or len(files) != 31:
        raise ValueError(f"Unexpected upstream inputs {digest.hexdigest()}, inspect the pinned source")
    if args.write:
        args.target.mkdir(parents=True, exist_ok=True)
    for filename, result in files.items():
        target = args.target / filename
        if args.write and not target.exists():
            target.write_bytes(result.encode("utf-8"))
        if target.read_text(encoding="utf-8") != result:
            raise ValueError(f"{target} differs from reproducible output")
    print(f"Verified {len(files)} interaction classes. Upstream family hash {digest.hexdigest()}")


if __name__ == "__main__":
    main()
