package vanillablocksplus.block.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.PressurePlateBlock;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.TransparentBlock;
import net.minecraft.world.level.block.TrapDoorBlock;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockSetType;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

// Ported from Fellter's glass/GlassPressurePlateBlock.java by tools/interaction/generate.py.
public final class GlassPressurePlateBlock extends PressurePlateBlock {
    public GlassPressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings) {
        super(type, settings);
    }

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

    @Override
    protected boolean skipRendering(BlockState state, BlockState stateFrom, Direction direction) {

        if (stateFrom.getBlock() instanceof GlassSlabBlock && isInvisibleToSlab(stateFrom, direction)) {
            return true;
        }

        if (stateFrom.getBlock() instanceof GlassStairsBlock && isInvisibleToStairs(stateFrom, direction)) {
            return true;
        }

        if (stateFrom.getBlock() instanceof GlassTrapdoorBlock && isInvisibleToTrapdoor(stateFrom, direction)) {
            return true;
        }

        return stateFrom.getBlock() instanceof TransparentBlock;
    }

    private boolean isInvisibleToSlab(BlockState stateFrom, Direction direction) {
        SlabType typeFrom = stateFrom.getValue(SlabBlock.TYPE);

        return direction == Direction.DOWN && (typeFrom == SlabType.TOP || typeFrom == SlabType.DOUBLE);
    }

    private boolean isInvisibleToStairs(BlockState stateFrom, Direction direction) {
        Half halfFrom = stateFrom.getValue(StairBlock.HALF);

        return direction == Direction.DOWN && halfFrom == Half.TOP;
    }

    private boolean isInvisibleToTrapdoor(BlockState stateFrom, Direction direction) {
        Half halfFrom = stateFrom.getValue(TrapDoorBlock.HALF);
        boolean openFrom = stateFrom.getValue(TrapDoorBlock.OPEN);

        return direction == Direction.DOWN && halfFrom == Half.TOP && !openFrom;
    }
}
