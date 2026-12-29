package vanillablocksplus.block.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.TransparentBlock;
import net.minecraft.world.level.block.TrapDoorBlock;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockSetType;
import net.minecraft.world.level.block.state.properties.DoorHingeSide;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.block.state.properties.StairsShape;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

// Ported from Fellter's glass/GlassTrapdoorBlock.java by tools/interaction/generate.py.
public final class GlassTrapdoorBlock extends TrapDoorBlock {
    public GlassTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings) {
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

        if (stateFrom.getBlock() instanceof GlassSlabBlock && isInvisibleToSlab(state, stateFrom, direction)) {
            return true;
        }

        if (stateFrom.getBlock() instanceof GlassStairsBlock && isInvisibleToStairs(state, stateFrom, direction)) {
            return true;
        }

        if (stateFrom.getBlock() instanceof GlassTrapdoorBlock && isInvisibleToTrapdoor(state, stateFrom, direction)) {
            return true;
        }

        if (stateFrom.getBlock() instanceof GlassDoorBlock && isInvisibleToDoor(state, stateFrom, direction)) {
            return true;
        }

        return stateFrom.getBlock() instanceof TransparentBlock;
    }

    private boolean isInvisibleToSlab(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        Half half = state.getValue(HALF);
        SlabType typeFrom = stateFrom.getValue(SlabBlock.TYPE);

        return (direction == Direction.UP && half == Half.TOP && (typeFrom == SlabType.BOTTOM || typeFrom == SlabType.DOUBLE) && !open) ||
                (direction == Direction.DOWN && half == Half.BOTTOM && (typeFrom == SlabType.TOP || typeFrom == SlabType.DOUBLE) && !open) ||
                (direction == facing.getOpposite() && open && typeFrom == SlabType.DOUBLE);
    }

    private boolean isInvisibleToStairs(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        Direction facingFrom = stateFrom.getValue(StairBlock.FACING);
        StairsShape shapeFrom = stateFrom.getValue(StairBlock.SHAPE);

        return direction == facing.getOpposite() && open &&
                ((facing == facingFrom && (shapeFrom == StairsShape.STRAIGHT || shapeFrom == StairsShape.INNER_LEFT || shapeFrom == StairsShape.INNER_RIGHT)) ||
                        (facingFrom == facing.getClockWise() && shapeFrom == StairsShape.INNER_LEFT) ||
                        (facingFrom == facing.getCounterClockWise() && shapeFrom == StairsShape.INNER_RIGHT));

    }

    private boolean isInvisibleToTrapdoor(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        Half half = state.getValue(HALF);
        Direction facingFrom = stateFrom.getValue(FACING);
        boolean openFrom = stateFrom.getValue(OPEN);
        Half halfFrom = stateFrom.getValue(HALF);

        if ((direction == Direction.UP && facing == facingFrom && open && openFrom) ||
                (direction == Direction.DOWN && facing == facingFrom && open && openFrom)) return true;

        if (!open && !openFrom && ((direction == Direction.UP && half == Half.TOP && halfFrom == Half.BOTTOM) ||
                (direction == Direction.DOWN && half == Half.BOTTOM && halfFrom == Half.TOP))) return true;

        return open && openFrom && (direction == facing.getOpposite() && facingFrom == facing.getOpposite());
    }

    private boolean isInvisibleToDoor(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        Direction facingFrom = stateFrom.getValue(DoorBlock.FACING);
        DoorHingeSide hingeFrom = stateFrom.getValue(DoorBlock.HINGE);
        boolean openFrom = stateFrom.getValue(DoorBlock.OPEN);

        return direction == facing.getOpposite() && open && (facingFrom == facing.getOpposite() && !openFrom) ||
                (facingFrom == facing.getCounterClockWise() && hingeFrom == DoorHingeSide.RIGHT && openFrom) ||
                (facingFrom == facing.getClockWise() && hingeFrom == DoorHingeSide.LEFT && openFrom);
    }
}
