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
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.block.state.properties.StairsShape;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

// Ported from Fellter's glass/GlassDoorBlock.java by tools/interaction/generate.py.
public final class GlassDoorBlock extends DoorBlock {
    public GlassDoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings) {
        super(blockSetType, settings);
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

        if (stateFrom.getBlock() instanceof GlassStairsBlock && isInvisibleToStairs(state, stateFrom)) {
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
        // Rotating a vertical face around Y throws in the Fabric release.
        if (direction.getAxis().isVertical()) return false;
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        DoorHingeSide hinge = state.getValue(HINGE);
        SlabType typeFrom = stateFrom.getValue(SlabBlock.TYPE);

        return typeFrom == SlabType.DOUBLE && ((facing == direction.getOpposite() && !open) ||
                (facing == direction.getClockWise() && hinge == DoorHingeSide.LEFT && open) ||
                (facing == direction.getCounterClockWise() && hinge == DoorHingeSide.RIGHT && open));
    }

    private boolean isInvisibleToStairs(BlockState state, BlockState stateFrom) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        Direction facingFrom = stateFrom.getValue(StairBlock.FACING);
        StairsShape shapeFrom = stateFrom.getValue(StairBlock.SHAPE);

        if (facing == facingFrom && !open && ((shapeFrom == StairsShape.STRAIGHT) || (shapeFrom == StairsShape.INNER_LEFT) || (shapeFrom == StairsShape.INNER_RIGHT))) return true;

        return (facingFrom == facing.getClockWise() && shapeFrom == StairsShape.INNER_LEFT && !open) ||
                (facingFrom == facing.getCounterClockWise() && shapeFrom == StairsShape.INNER_RIGHT && !open);
    }

    private boolean isInvisibleToTrapdoor(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        DoorHingeSide hinge = state.getValue(HINGE);
        Direction facingFrom = stateFrom.getValue(TrapDoorBlock.FACING);
        boolean openFrom = stateFrom.getValue(OPEN);

        return openFrom && ((direction == facing.getOpposite() && facingFrom == facing.getOpposite() && !open) ||
                (direction == facing.getClockWise() && facingFrom == facing.getClockWise() && hinge == DoorHingeSide.RIGHT && open) ||
                (direction == facing.getCounterClockWise() && facingFrom == facing.getCounterClockWise() && hinge == DoorHingeSide.LEFT && open));
    }

    private boolean isInvisibleToDoor(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        boolean open = state.getValue(OPEN);
        DoorHingeSide hinge = state.getValue(HINGE);
        Direction facingFrom = stateFrom.getValue(DoorBlock.FACING);
        boolean openFrom = stateFrom.getValue(DoorBlock.OPEN);
        DoorHingeSide hingeFrom = stateFrom.getValue(DoorBlock.HINGE);

        return (facingFrom == facing.getOpposite() && !open && !openFrom) ||
                (direction == facing.getClockWise() && facingFrom == facing.getClockWise() && hinge == DoorHingeSide.RIGHT && open && !openFrom) ||
                (direction == facing.getCounterClockWise() && facingFrom == facing.getCounterClockWise() && hinge == DoorHingeSide.LEFT && open && !openFrom) ||
                (direction == facing.getOpposite() && facingFrom == facing.getCounterClockWise() && hingeFrom == DoorHingeSide.RIGHT && !open && openFrom) ||
                (direction == facing.getOpposite() && facingFrom == facing.getClockWise() && hingeFrom == DoorHingeSide.LEFT && !open && openFrom);
    }
}
