package vbpqa.physics;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.FenceBlock;
import net.minecraft.world.level.block.WallBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.block.state.properties.WallSide;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import vanillablocksplus.registry.ModContent;

import static net.minecraft.world.level.block.state.properties.BlockStateProperties.*;
import static vbpqa.physics.ShapeFixtures.*;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class FallingTests {
    @GameTest(template = "arena")
    public static void sandShapesFallAndReconnect(GameTestHelper test) {
        dropAll(test, "sand", false);
    }

    @GameTest(template = "arena")
    public static void dryPowderShapesFallWithoutHardening(GameTestHelper test) {
        dropAll(test, "red_concrete_powder", false);
    }

    @GameTest(template = "arena")
    public static void powderShapesHardenOnWetLanding(GameTestHelper test) {
        dropAll(test, "white_concrete_powder", true);
    }

    private static void dropAll(GameTestHelper test, String material, boolean wet) {
        for (var shape : SHAPES) {
            var pos = base(shape);
            for (Direction side : Direction.Plane.HORIZONTAL) {
                if (wet || side == Direction.EAST) test.setBlock(pos.relative(side), Blocks.STONE);
            }
            if (wet) test.setBlock(pos, Blocks.WATER);
            // Use an isolated lower half for door entity physics. Its normal support check runs on landing.
            test.setBlock(pos.above(5), shaped(material, shape));
        }
        test.runAtTickTime(5, () -> test.assertEntitiesPresent(EntityType.FALLING_BLOCK, SHAPES.size()));
        test.succeedWhen(() -> {
            for (var shape : SHAPES) {
                var pos = base(shape);
                test.assertBlockPresent(Blocks.AIR, pos.above(5));
                var expected = wet ? concrete("white", shape, true) : shaped(material, shape);
                if (wet && expected.hasProperty(WATERLOGGED)) expected = expected.setValue(WATERLOGGED, true);
                if (shape.equals("fence")) {
                    expected = expected.setValue(FenceBlock.EAST, true).setValue(FenceBlock.WEST, wet)
                            .setValue(FenceBlock.NORTH, wet).setValue(FenceBlock.SOUTH, wet);
                }
                if (shape.equals("wall")) {
                    var other = wet ? WallSide.LOW : WallSide.NONE;
                    expected = expected.setValue(WallBlock.EAST_WALL, WallSide.LOW).setValue(WallBlock.WEST_WALL, other)
                            .setValue(WallBlock.NORTH_WALL, other).setValue(WallBlock.SOUTH_WALL, other);
                }
                expect(test, pos, expected);
            }
            test.assertEntitiesPresent(EntityType.FALLING_BLOCK, 0);
        });
    }

    private static BlockState concrete(String color, String shape, boolean landed) {
        var material = color + "_concrete";
        // Source 2.1.0 leaves these properties at defaults in its conversion code.
        return switch (shape) {
            case "slab" -> shaped(material, shape).setValue(SLAB_TYPE, SlabType.BOTTOM);
            case "trapdoor" -> shaped(material, shape).setValue(HALF, Half.BOTTOM);
            case "door" -> landed ? ModContent.block(material + "_door").defaultBlockState() : shaped(material, shape);
            default -> shaped(material, shape);
        };
    }

    @GameTest(template = "arena")
    public static void powderShapesHardenOnNeighborWater(GameTestHelper test) {
        for (var shape : SHAPES) {
            var pos = base(shape);
            test.setBlock(pos, shaped("blue_concrete_powder", shape));
            test.setBlock(pos.east(), Blocks.WATER);
            expect(test, pos, concrete("blue", shape, false));
        }
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void waterBelowDryPowderOnlyTriggersGravity(GameTestHelper test) {
        var pos = new BlockPos(5, 4, 5);
        var powder = shaped("purple_concrete_powder", "slab");
        test.setBlock(pos, powder);
        test.setBlock(pos.below(), Blocks.WATER);
        expect(test, pos, powder);
        test.setBlock(pos.above(), Blocks.WATER);
        expect(test, pos, concrete("purple", "slab", false));
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void everyPowderColorUsesItsOwnConcreteOnPlacement(GameTestHelper test) {
        var player = test.makeMockPlayer(GameType.CREATIVE);
        var site = new BlockPos(4, 2, 4);
        var floor = test.absolutePos(site.below());
        test.setBlock(site.east(), Blocks.WATER);
        var hit = new BlockHitResult(Vec3.atCenterOf(floor).add(0, 0.5, 0), Direction.UP, floor, false);
        for (var dye : DyeColor.values()) {
            for (var shape : SHAPES) {
                String id = dye.getName() + "_concrete_powder_" + shape;
                var stack = new ItemStack(ModContent.item(id));
                player.setItemInHand(InteractionHand.MAIN_HAND, stack);
                var context = new BlockPlaceContext(player, InteractionHand.MAIN_HAND, stack, hit);
                var state = ModContent.block(id).getStateForPlacement(context);
                var expected = ModContent.block(dye.getName() + "_concrete_" + shape);
                test.assertTrue(state != null && state.is(expected), id + " mapped to " + state);
            }
        }
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void supportedFallingControlsKeepSourceTickBehavior(GameTestHelper test) {
        for (String shape : new String[]{"button", "pressure_plate"}) {
            var state = shaped("gravel", shape).setValue(POWERED, true);
            test.setBlock(base(shape), state);
        }
        test.runAfterDelay(25, () -> {
            for (String shape : new String[]{"button", "pressure_plate"}) {
                expect(test, base(shape), shaped("gravel", shape).setValue(POWERED, true));
            }
            test.succeed();
        });
    }
}
