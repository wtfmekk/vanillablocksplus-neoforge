package vanillablocksplus.block.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.particles.DustParticleOptions;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.ItemInteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.phys.BlockHitResult;

/** Shared 2.1.0 ore interactions. Both ore materials have the same light cycle. */
final class OreEffects {
    private OreEffects() {}

    static void light(BlockState state, Level level, BlockPos pos) {
        particles(state, level, pos);
        if (!state.getValue(BlockStateProperties.LIT)) {
            level.setBlock(pos, state.setValue(BlockStateProperties.LIT, true), Block.UPDATE_ALL);
        }
    }

    static ItemInteractionResult use(ItemStack stack, BlockState state, Level level, BlockPos pos,
                                     Player player, InteractionHand hand, BlockHitResult hit,
                                     ItemInteractionResult placementResult) {
        if (level.isClientSide()) {
            particles(state, level, pos);
        } else {
            light(state, level, pos);
        }
        if (stack.getItem() instanceof BlockItem && new BlockPlaceContext(player, hand, stack, hit).canPlace()) {
            return placementResult;
        }
        return ItemInteractionResult.SUCCESS;
    }

    static void particles(BlockState state, Level level, BlockPos pos) {
        // The release places button particles near its local origin instead of the block's center.
        boolean button = state.getBlock() instanceof RedstoneOreButtonBlock;
        double origin = button ? 0.0 : 0.5;
        double distance = button ? 0.1 : 0.5625;
        for (Direction face : Direction.values()) {
            BlockPos adjacent = pos.relative(face);
            if (level.getBlockState(adjacent).isSolidRender(level, adjacent)) {
                continue;
            }
            double x = face.getAxis() == Direction.Axis.X ? origin + distance * face.getStepX() : level.random.nextFloat();
            double y = face.getAxis() == Direction.Axis.Y ? origin + distance * face.getStepY() : level.random.nextFloat();
            double z = face.getAxis() == Direction.Axis.Z ? origin + distance * face.getStepZ() : level.random.nextFloat();
            level.addParticle(DustParticleOptions.REDSTONE,
                    pos.getX() + x, pos.getY() + y, pos.getZ() + z, 0, 0, 0);
        }
    }
}
