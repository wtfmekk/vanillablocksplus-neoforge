package vbpqa.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.ItemInteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.WallBlock;
import net.minecraft.world.level.block.WeatheringCopper;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.level.levelgen.LegacyRandomSource;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import vanillablocksplus.registry.ModContent;

import java.util.ArrayList;
import java.util.List;

import static net.minecraft.world.InteractionHand.MAIN_HAND;
import static net.minecraft.world.ItemInteractionResult.PASS_TO_DEFAULT_BLOCK_INTERACTION;
import static net.minecraft.world.ItemInteractionResult.SKIP_DEFAULT_BLOCK_INTERACTION;
import static net.minecraft.world.ItemInteractionResult.SUCCESS;
import static net.minecraft.world.level.block.state.properties.BlockStateProperties.LIT;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class InteractionTests {
    static final List<String> SHAPES = List.of(
            "button", "door", "fence", "fence_gate", "pressure_plate", "slab", "stairs", "trapdoor", "wall");

    private static BlockState place(GameTestHelper test, Player player, String id, BlockPos pos) {
        var level = test.getLevel();
        test.assertTrue(level.getBlockState(pos.below()).is(Blocks.STONE) && level.isEmptyBlock(pos),
                "Expected clear placement above stone for " + id);
        var hit = new BlockHitResult(Vec3.atBottomCenterOf(pos), Direction.UP, pos.below(), false);
        var stack = new ItemStack(ModContent.item(id));
        player.setItemInHand(MAIN_HAND, stack);
        var context = new BlockPlaceContext(player, MAIN_HAND, stack, hit);
        test.assertTrue(((BlockItem) stack.getItem()).place(context).consumesAction(), "Unable to place " + id);
        var state = level.getBlockState(pos);
        test.assertTrue(state.is(ModContent.block(id)), "Wrong placement " + state + " for " + id);
        return state;
    }

    @GameTest(template = "arena")
    public static void constantPowerAndLampUpdates(GameTestHelper test) {
        ServerLevel level = test.getLevel();
        Player player = test.makeMockPlayer(GameType.CREATIVE);
        int signals = 0;
        List<BlockPos> lamps = new ArrayList<>();
        for (int i = 0; i < SHAPES.size(); i++) {
            var pos = test.absolutePos(new BlockPos(2 + 4 * (i % 3), 2, 2 + 4 * (i / 3)));
            String name = "redstone_" + SHAPES.get(i);
            var lamp = pos.east();
            lamps.add(lamp);
            level.setBlockAndUpdate(lamp, Blocks.REDSTONE_LAMP.defaultBlockState());
            test.assertTrue(!level.getBlockState(lamp).getValue(LIT), name + " lamp already lit");
            var placed = place(test, player, name, pos);
            test.assertTrue(level.getBlockState(lamp).getValue(LIT), name + " did not power its neighbour");
            for (var state : placed.getBlock().getStateDefinition().getPossibleStates()) {
                for (Direction side : Direction.values()) {
                    if (!state.isSignalSource() || state.getSignal(level, pos, side) != 15 ||
                            state.getDirectSignal(level, pos, side) != 15) {
                        test.fail("Wrong redstone strength on " + side + " for " + state);
                    }
                    signals++;
                }
            }
            level.removeBlock(pos, false);
            test.assertTrue(!level.hasNeighborSignal(lamp), name + " still powering after removal");
        }
        test.assertTrue(signals == FabricExpectations.SIGNALS, "Checked " + signals + " redstone signals");
        test.runAfterDelay(6, () -> {
            for (var lamp : lamps) {
                test.assertTrue(!level.getBlockState(lamp).getValue(LIT), "Lamp stayed lit at " + lamp);
            }
            test.succeed();
        });
    }

    private static void expectState(GameTestHelper test, BlockPos pos, BlockState expected, String action) {
        BlockState actual = test.getLevel().getBlockState(pos);
        if (!actual.equals(expected)) {
            test.fail(action + " expected " + expected + " got " + actual);
        }
        if (expected.getBlock() instanceof DoorBlock) {
            BlockState upper = test.getLevel().getBlockState(pos.above());
            if (!upper.equals(expected.setValue(DoorBlock.HALF, DoubleBlockHalf.UPPER))) {
                test.fail(action + " mismatched upper door " + upper);
            }
        }
    }

    @GameTest(template = "arena")
    public static void lightAttackSteppingAndItemUse(GameTestHelper test) {
        var level = test.getLevel();
        var pos = test.absolutePos(new BlockPos(6, 2, 6));
        var player = test.makeMockPlayer(GameType.CREATIVE);
        int count = 0;
        for (String ore : List.of("redstone_ore_", "deepslate_redstone_ore_")) {
            for (String shape : SHAPES) {
                String name = ore + shape;
                var placed = place(test, player, name, pos);
                Block block = placed.getBlock();
                boolean wall = shape.equals("wall");
                for (var state : block.getStateDefinition().getPossibleStates()) {
                    boolean lit = state.getOptionalValue(LIT).orElse(false);
                    if (state.hasProperty(LIT) == wall || state.getLightEmission(level, pos) != (lit ? 9 : 0)
                            || state.isRandomlyTicking() != (wall || lit)) {
                        test.fail("Wrong ore light or random tick flag for " + state);
                    }
                    count++;
                }
                if (wall) {
                    test.assertTrue(block.getClass() == WallBlock.class, "Ore wall must remain an ordinary wall");
                    placed.attack(level, pos, player);
                    placed.randomTick(level, pos, RandomSource.create(42L));
                    expectState(test, pos, placed, "Ore wall attack and random tick");
                } else {
                    test.assertTrue(placed.getValue(LIT) && block.defaultBlockState().getValue(LIT),
                            name + " must start lit as on Fabric");
                    testOreInteractions(test, pos, player, shape, placed);
                }
                level.removeBlock(pos, false);
            }
        }
        test.assertTrue(count == FabricExpectations.ORE_STATES, "Checked " + count + " ore states");
        test.succeed();
    }

    private static void testOreInteractions(GameTestHelper test, BlockPos pos, Player player, String shape,
                                            BlockState lit) {
        var level = test.getLevel();
        BlockState dark = lit.setValue(LIT, false);
        var random = RandomSource.create(42L);
        lit.randomTick(level, pos, random);
        expectState(test, pos, dark, "Ore random tick");
        player.setShiftKeyDown(true);
        dark.getBlock().stepOn(level, pos, dark, player);
        expectState(test, pos, dark, "Careful step");
        player.setShiftKeyDown(false);
        dark.getBlock().stepOn(level, pos, dark, player);
        expectState(test, pos, lit, "Ordinary step");
        lit.randomTick(level, pos, random);
        dark.attack(level, pos, player);
        expectState(test, pos, lit, "Attack");
        lit.randomTick(level, pos, random);

        boolean special = !shape.equals("button") && !shape.equals("fence_gate");
        BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(pos).add(0.5, 0, 0), Direction.EAST, pos, false);
        for (boolean placement : List.of(false, true)) {
            ItemStack stack = new ItemStack(placement ? Items.STONE : Items.STICK);
            player.setItemInHand(MAIN_HAND, stack);
            ItemInteractionResult expected = !special ? PASS_TO_DEFAULT_BLOCK_INTERACTION :
                    !placement ? SUCCESS : shape.equals("door") ? PASS_TO_DEFAULT_BLOCK_INTERACTION :
                            SKIP_DEFAULT_BLOCK_INTERACTION;
            var result = dark.useItemOn(stack, level, player, MAIN_HAND, hit);
            test.assertTrue(result == expected, "Item use on " + shape + " expected " + expected + " got " + result);
            expectState(test, pos, special ? lit : dark, "Item interaction " + stack);
            if (special) lit.randomTick(level, pos, random);
            expectState(test, pos, dark, "Ore after item use and tick");
        }
    }

    private static RandomSource fixed(float value) {
        return new LegacyRandomSource(1L) {
            @Override
            public float nextFloat() {
                return value;
            }
        };
    }

    @GameTest(template = "arena")
    public static void controlledCopperOxidation(GameTestHelper test) {
        var level = test.getLevel();
        var player = test.makeMockPlayer(GameType.CREATIVE);
        var pos = test.absolutePos(new BlockPos(6, 2, 6));
        var blocker = pos.east(3);
        var stages = List.of("", "exposed_", "weathered_", "oxidized_");
        for (String shape : SHAPES) {
            String base = "chiseled_copper_" + shape;
            BlockState stage = place(test, player, base, pos);
            for (int i = 0; i < stages.size(); i++) {
                String id = stages.get(i) + base;
                test.assertTrue(stage.is(ModContent.block(id)) && stage.getBlock() instanceof WeatheringCopper copper
                        && copper.getAge().ordinal() == i, "Wrong copper age for " + id);
                test.assertTrue(stage.isRandomlyTicking() == (i < 3), "Wrong copper tick flag for " + id);
                stage.randomTick(level, pos, fixed(0.99F));
                expectState(test, pos, stage, "Failed oxidation roll");
                if (i > 0 && i < 3) {
                    level.setBlockAndUpdate(blocker, Blocks.COPPER_BLOCK.defaultBlockState());
                    stage.randomTick(level, pos, fixed(0.0F));
                    expectState(test, pos, stage, "Younger nearby copper should suppress oxidation");
                    level.removeBlock(blocker, false);
                }
                if (stage.getBlock() instanceof DoorBlock) {
                    level.getBlockState(pos.above()).randomTick(level, pos.above(), fixed(0.0F));
                    expectState(test, pos, stage, "Upper door cannot independently oxidize");
                }
                stage.randomTick(level, pos, fixed(0.0F));
                if (i < 3) stage = ModContent.block(stages.get(i + 1) + base).withPropertiesOf(stage);
                expectState(test, pos, stage, "Successful oxidation roll or terminal stage");
            }
            level.removeBlock(pos, false);
        }
        test.succeed();
    }
}
