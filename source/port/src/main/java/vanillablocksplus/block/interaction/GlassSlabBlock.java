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
import net.minecraft.world.level.block.state.properties.DoorHingeSide;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.block.state.properties.StairsShape;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

// Ported from Fellter's glass/GlassSlabBlock.java by tools/interaction/generate.py.
public final class GlassSlabBlock extends SlabBlock {
    public GlassSlabBlock(BlockBehaviour.Properties settings) {
        super(settings);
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

        if (stateFrom.getBlock() instanceof GlassDoorBlock && isInvisibleToDoor(stateFrom, direction)) {
            return true;
        }

        return stateFrom.getBlock() instanceof TransparentBlock;
    }

    private boolean isInvisibleToStairs(BlockState state, BlockState stateFrom, Direction direction) {
        SlabType type = state.getValue(TYPE);
        Direction facingFrom = stateFrom.getValue(StairBlock.FACING);
        Half halfFrom = stateFrom.getValue(StairBlock.HALF);
        StairsShape shapeFrom = stateFrom.getValue(StairBlock.SHAPE);

        if ((direction != Direction.UP && type == SlabType.BOTTOM && halfFrom == Half.BOTTOM) ||
                (direction != Direction.DOWN && type == SlabType.TOP && halfFrom == Half.TOP) ||
                (direction == Direction.UP && halfFrom == Half.BOTTOM && type == SlabType.TOP) ||
                (direction == Direction.UP && halfFrom == Half.BOTTOM && type == SlabType.DOUBLE) ||
                (direction == Direction.DOWN && halfFrom == Half.TOP && type == SlabType.DOUBLE) ||
                (direction == Direction.DOWN && halfFrom == Half.TOP && type == SlabType.BOTTOM)) return true;

        return type == SlabType.DOUBLE && ((direction == facingFrom.getOpposite()) ||
                (direction == facingFrom.getCounterClockWise() && shapeFrom == StairsShape.INNER_RIGHT) ||
                (direction == facingFrom.getClockWise() && shapeFrom == StairsShape.INNER_LEFT));
    }

    private boolean isInvisibleToSlab(BlockState state, BlockState stateFrom, Direction direction) {
        SlabType type = state.getValue(TYPE);
        SlabType typeFrom = stateFrom.getValue(TYPE);

        return (direction == Direction.UP && type == SlabType.TOP && typeFrom == SlabType.BOTTOM) ||
                (direction == Direction.UP && type == SlabType.TOP && typeFrom == SlabType.DOUBLE) ||
                (direction == Direction.UP && type == SlabType.DOUBLE && typeFrom == SlabType.DOUBLE) ||
                (direction == Direction.UP && type == SlabType.DOUBLE && typeFrom == SlabType.BOTTOM) ||
                (direction == Direction.DOWN && type == SlabType.BOTTOM && typeFrom == SlabType.TOP) ||
                (direction == Direction.DOWN && type == SlabType.BOTTOM && typeFrom == SlabType.DOUBLE) ||
                (direction == Direction.DOWN && type == SlabType.DOUBLE && typeFrom == SlabType.DOUBLE) ||
                (direction == Direction.DOWN && type == SlabType.DOUBLE && typeFrom == SlabType.TOP) ||
                (direction.getAxis().isHorizontal() && (type == typeFrom || typeFrom == SlabType.DOUBLE));
    }

    private boolean isInvisibleToTrapdoor(BlockState state, BlockState stateFrom, Direction direction) {
        SlabType type = state.getValue(TYPE);
        boolean openFrom = stateFrom.getValue(TrapDoorBlock.OPEN);
        Half halfFrom = stateFrom.getValue(TrapDoorBlock.HALF);
        Direction facingFrom = stateFrom.getValue(TrapDoorBlock.FACING);

        if (!openFrom && ((direction == Direction.DOWN && type == SlabType.BOTTOM && halfFrom == Half.TOP) ||
                (direction == Direction.UP && type == SlabType.TOP && halfFrom == Half.BOTTOM) ||
                (direction == Direction.DOWN && type == SlabType.DOUBLE && halfFrom == Half.TOP) ||
                (direction == Direction.UP && type == SlabType.DOUBLE && halfFrom == Half.BOTTOM))) return true;

        return openFrom && direction == facingFrom;
    }

    private boolean isInvisibleToDoor(BlockState stateFrom, Direction direction) {
        // Rotating a vertical face around Y throws in the Fabric release.
        if (direction.getAxis().isVertical()) return false;
        Direction facingFrom = stateFrom.getValue(DoorBlock.FACING);
        boolean openFrom = stateFrom.getValue(DoorBlock.OPEN);
        DoorHingeSide hingeFrom = stateFrom.getValue(DoorBlock.HINGE);

        return (facingFrom == direction && !openFrom) ||
                (facingFrom == direction.getCounterClockWise() && hingeFrom == DoorHingeSide.LEFT && openFrom) ||
                (facingFrom == direction.getClockWise() && hingeFrom == DoorHingeSide.RIGHT && openFrom);
    }
}
