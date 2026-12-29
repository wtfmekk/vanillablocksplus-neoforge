package vbpqa.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import vanillablocksplus.registry.ModContent;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import static vbpqa.interaction.InteractionTests.SHAPES;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class GlassTests {
    private static <T extends Comparable<T>> String value(BlockState state, Property<T> property) {
        return property.getName(state.getValue(property));
    }

    // Canonical state order independent of the loader's numeric property and state IDs.
    private static List<BlockState> states(String color, String shape) {
        Block block = ModContent.block(color + "_stained_glass_" + shape);
        Map<String, BlockState> sorted = new TreeMap<>();
        for (BlockState state : block.getStateDefinition().getPossibleStates()) {
            Map<String, String> values = new TreeMap<>();
            for (Property<?> property : state.getProperties()) {
                values.put(property.getName(), value(state, property));
            }
            if (sorted.put(values.toString(), state) != null) {
                throw new IllegalStateException("Duplicate glass state " + state);
            }
        }
        return List.copyOf(sorted.values());
    }

    @GameTest(template = "arena")
    public static void opticalPropertiesAcrossAllDyes(GameTestHelper test) {
        var level = test.getLevel();
        var pos = test.absolutePos(new BlockPos(6, 2, 6));
        int count = 0;
        for (DyeColor color : DyeColor.values()) {
            for (String shape : SHAPES) {
                for (BlockState state : states(color.getName(), shape)) {
                    if (!state.propagatesSkylightDown(level, pos) || state.getShadeBrightness(level, pos) != 1.0F ||
                            !state.getVisualShape(level, pos, CollisionContext.empty()).isEmpty()) {
                        test.fail("Glass skylight, shading or camera shape differs for " + state);
                    }
                    count++;
                }
            }
        }
        test.assertTrue(count == FabricExpectations.GLASS_STATES, "Checked " + count + " glass states");
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void compareFabricCulling(GameTestHelper test) throws NoSuchAlgorithmException {
        List<BlockState> targets = new ArrayList<>();
        for (String color : List.of("white", "red")) {
            for (String shape : SHAPES) targets.addAll(states(color, shape));
        }
        for (Block block : List.of(Blocks.AIR, Blocks.STONE, Blocks.OAK_STAIRS, Blocks.GLASS,
                Blocks.BLUE_STAINED_GLASS, Blocks.ICE, Blocks.TINTED_GLASS)) {
            targets.add(block.defaultBlockState());
        }
        var sides = Arrays.stream(Direction.values()).sorted(Comparator.comparing(Direction::getSerializedName)).toList();
        for (String shape : SHAPES) {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            for (BlockState state : states("white", shape)) {
                for (BlockState target : targets) {
                    for (Direction side : sides) {
                        // Includes both vertical door/slab orders where the original rotates a vertical direction.
                        digest.update((byte) (state.skipRendering(target, side) ? 1 : 0));
                    }
                }
            }
            String observed = HexFormat.of().formatHex(digest.digest());
            test.assertTrue(observed.equals(FabricExpectations.CULLING.get(shape)), "Culling " + shape + " " + observed);
        }
        test.succeed();
    }
}
