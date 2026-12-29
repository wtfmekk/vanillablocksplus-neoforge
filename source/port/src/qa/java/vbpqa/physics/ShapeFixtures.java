package vbpqa.physics;

import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.AttachFace;
import net.minecraft.world.level.block.state.properties.DoorHingeSide;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.SlabType;
import vanillablocksplus.registry.ModContent;

import static net.minecraft.world.level.block.state.properties.BlockStateProperties.*;

final class ShapeFixtures {
    static final List<String> SHAPES = List.of(
            "stairs", "slab", "button", "pressure_plate", "trapdoor", "fence", "fence_gate", "wall", "door");
    static final List<String> SPONGES = SHAPES.subList(0, 8);

    private ShapeFixtures() {}

    static BlockPos base(String shape) {
        int index = SHAPES.indexOf(shape);
        return new BlockPos(2 + index % 3 * 4, 2, 2 + index / 3 * 4);
    }

    static BlockState shaped(String material, String shape) {
        var state = ModContent.block(material + "_" + shape).defaultBlockState();
        if (state.hasProperty(HORIZONTAL_FACING)) state = state.setValue(HORIZONTAL_FACING, Direction.EAST);
        if (state.hasProperty(ATTACH_FACE)) state = state.setValue(ATTACH_FACE, AttachFace.FLOOR);
        if (state.hasProperty(HALF)) state = state.setValue(HALF, Half.TOP);
        if (state.hasProperty(SLAB_TYPE)) state = state.setValue(SLAB_TYPE, SlabType.TOP);
        if (state.hasProperty(DOOR_HINGE)) state = state.setValue(DOOR_HINGE, DoorHingeSide.RIGHT);
        if (state.hasProperty(OPEN)) state = state.setValue(OPEN, true);
        return state;
    }

    static void expect(GameTestHelper test, BlockPos pos, BlockState expected) {
        var state = test.getBlockState(pos);
        test.assertTrue(state.equals(expected), pos + " expected " + expected + ", found " + state);
    }
}
