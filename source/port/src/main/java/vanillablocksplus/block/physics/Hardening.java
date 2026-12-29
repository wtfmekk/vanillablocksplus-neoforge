package vanillablocksplus.block.physics;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.TrapDoorBlock;
import net.minecraft.world.level.block.WallBlock;
import net.minecraft.world.level.block.state.BlockState;

/** The target is resolved during block registration, after the corresponding concrete shape. */
record Hardening(Block concrete) {
    private static final Direction[] DIRECTIONS = Direction.values();

    @Nullable
    BlockState placement(BlockPlaceContext context, @Nullable BlockState shape) {
        BlockPos pos = context.getClickedPos();
        Level level = context.getLevel();
        if (shape != null && (water(level.getBlockState(pos)) || touchesWater(level, pos))) {
            return harden(shape, false);
        }
        return shape;
    }

    void land(Level level, BlockPos pos, BlockState contact) {
        if (water(contact) || touchesWater(level, pos)) {
            level.setBlock(pos, harden(level.getBlockState(pos), true), Block.UPDATE_ALL);
        }
    }

    // The source checks water below only when the current block already contains water.
    static boolean touchesWater(BlockGetter level, BlockPos pos) {
        BlockPos.MutableBlockPos side = pos.mutable();
        for (Direction direction : DIRECTIONS) {
            if (direction == Direction.DOWN && !water(level.getBlockState(pos))) continue;
            BlockState neighbor = level.getBlockState(side.setWithOffset(pos, direction));
            if (water(neighbor) && !neighbor.isFaceSturdy(level, pos, direction.getOpposite())) return true;
        }
        return false;
    }

    private static boolean water(BlockState state) {
        return state.getFluidState().is(FluidTags.WATER);
    }

    BlockState harden(BlockState powder, boolean landed) {
        // 2.1.0 copied only selected properties. Keep the omitted values at target defaults.
        BlockState defaults = concrete.defaultBlockState();
        if (landed && concrete instanceof DoorBlock) return defaults;
        BlockState result = concrete.withPropertiesOf(powder);
        if (concrete instanceof SlabBlock) {
            return result.setValue(SlabBlock.TYPE, defaults.getValue(SlabBlock.TYPE));
        }
        if (concrete instanceof TrapDoorBlock) {
            return result.setValue(TrapDoorBlock.HALF, defaults.getValue(TrapDoorBlock.HALF));
        }
        if (landed && concrete instanceof WallBlock) {
            return result.setValue(WallBlock.UP, defaults.getValue(WallBlock.UP));
        }
        return result;
    }
}
