package vanillablocksplus.block.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;

// Ported from Fellter's redstone_block/RedstoneStairsBlock.java by tools/interaction/generate.py.
public final class RedstoneStairsBlock extends StairBlock {
    public RedstoneStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings) {
        super(baseBlockState, settings);
    }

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
}
