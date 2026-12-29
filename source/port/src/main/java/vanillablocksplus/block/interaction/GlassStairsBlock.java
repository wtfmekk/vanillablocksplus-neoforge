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

import static net.minecraft.world.level.block.state.properties.StairsShape.*;

// Ported from Fellter's glass/GlassStairsBlock.java by tools/interaction/generate.py.
public final class GlassStairsBlock extends StairBlock {
    public GlassStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings) {
        super(baseBlockState, settings);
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

    private boolean isInvisibleToTrapdoor(BlockState state, BlockState stateFrom, Direction direction) {
        boolean openFrom = stateFrom.getValue(TrapDoorBlock.OPEN);
        Half halfFrom = stateFrom.getValue(TrapDoorBlock.HALF);
        Direction facingFrom = stateFrom.getValue(TrapDoorBlock.FACING);
        Direction facing = state.getValue(FACING);

        return (direction == Direction.UP && halfFrom == Half.BOTTOM && !openFrom) ||
                (direction == Direction.DOWN && halfFrom == Half.TOP && !openFrom) ||
                (direction == facing && facingFrom == facing && openFrom) ||
                (direction == facing.getOpposite() && facingFrom == facing.getOpposite() && openFrom) ||
                (direction == facing.getClockWise() && facingFrom == facing.getClockWise() && openFrom) ||
                (direction == facing.getCounterClockWise() && facingFrom == facing.getCounterClockWise() && openFrom);
    }

    private boolean isInvisibleToSlab(BlockState state, BlockState stateFrom, Direction direction) {

        Half half = state.getValue(StairBlock.HALF);
        Direction facing = state.getValue(StairBlock.FACING);
        StairsShape shape = state.getValue(StairBlock.SHAPE);
        SlabType slabType = stateFrom.getValue(SlabBlock.TYPE);

        if (direction == Direction.UP) return slabType != SlabType.TOP;
        if (direction == Direction.DOWN) return slabType != SlabType.BOTTOM;
        if (slabType == SlabType.DOUBLE) return true;

        if ((direction == facing.getOpposite() && (shape == STRAIGHT || shape == OUTER_LEFT || shape == OUTER_RIGHT))
        || ((direction == facing && shape == OUTER_LEFT) || (facing == direction.getOpposite().getClockWise() && shape == OUTER_LEFT))
        || ((direction == facing && shape == OUTER_RIGHT) || (facing == direction.getOpposite().getCounterClockWise() && shape == OUTER_RIGHT))) {
            switch (half) {
                case TOP -> {
                    return slabType == SlabType.TOP;
                }
                case BOTTOM -> {
                    return slabType == SlabType.BOTTOM;
                }
            }
        }
        return false;
    }

    private boolean isInvisibleToStairs(BlockState state, BlockState stateFrom, Direction direction) {
        Half half = state.getValue(StairBlock.HALF);
        Direction facing = state.getValue(StairBlock.FACING);
        StairsShape shape = state.getValue(StairBlock.SHAPE);
        Half halfFrom = stateFrom.getValue(StairBlock.HALF);
        Direction facingFrom = stateFrom.getValue(StairBlock.FACING);
        StairsShape shapeFrom = stateFrom.getValue(StairBlock.SHAPE);

        if (direction == Direction.UP) {
            switch (half) {
                case BOTTOM -> {
                    switch (halfFrom) {
                        case BOTTOM -> {
                            return true;
                        }
                        case TOP -> {
                            switch (shape) {
                                case STRAIGHT -> {
                                    if ((shapeFrom == STRAIGHT || shapeFrom == INNER_LEFT || shapeFrom == INNER_RIGHT) && facingFrom == facing) return true;
                                }
                                case INNER_LEFT -> {
                                    if ((shapeFrom == INNER_LEFT && facing == facingFrom) || (shapeFrom == INNER_RIGHT && facing == facingFrom.getClockWise())) return true;
                                }
                                case INNER_RIGHT -> {
                                    if ((shapeFrom == INNER_RIGHT && facing == facingFrom) || (shapeFrom == INNER_LEFT && facing == facingFrom.getCounterClockWise())) return true;
                                }
                                case OUTER_LEFT -> {
                                    if ((shapeFrom == OUTER_LEFT && facing == facingFrom) || (shapeFrom == OUTER_RIGHT && facing == facingFrom.getClockWise())) return true;
                                }
                                case OUTER_RIGHT -> {
                                    if ((shapeFrom == OUTER_RIGHT && facing == facingFrom) || (shapeFrom == OUTER_LEFT && facing == facingFrom.getCounterClockWise())) return true;
                                }
                            }
                        }
                    }
                }
                case TOP -> {
                    switch (halfFrom) {
                        case TOP -> {
                            return false;
                        }
                        case BOTTOM -> {
                            return true;
                        }
                    }
                }
            }
        }
        if (direction == Direction.DOWN) {
            switch (half) {
                case TOP -> {
                    switch (halfFrom) {
                        case BOTTOM -> {
                            switch (shape) {
                                case STRAIGHT -> {
                                    if ((shapeFrom == STRAIGHT || shapeFrom == INNER_LEFT || shapeFrom == INNER_RIGHT) && facingFrom == facing) return true;
                                }
                                case INNER_LEFT -> {
                                    if ((shapeFrom == INNER_LEFT && facing == facingFrom) || (shapeFrom == INNER_RIGHT && facing == facingFrom.getClockWise())) return true;
                                }
                                case INNER_RIGHT -> {
                                    if ((shapeFrom == INNER_RIGHT && facing == facingFrom) || (shapeFrom == INNER_LEFT && facing == facingFrom.getCounterClockWise())) return true;
                                }
                                case OUTER_LEFT -> {
                                    if ((shapeFrom == OUTER_LEFT && facing == facingFrom) || (shapeFrom == OUTER_RIGHT && facing == facingFrom.getClockWise())) return true;
                                }
                                case OUTER_RIGHT -> {
                                    if ((shapeFrom == OUTER_RIGHT && facing == facingFrom) || (shapeFrom == OUTER_LEFT && facing == facingFrom.getCounterClockWise())) return true;
                                }
                            }
                        }
                        case TOP -> {
                            return true;
                        }
                    }
                }
                case BOTTOM -> {
                    switch (halfFrom) {
                        case BOTTOM -> {
                            return false;
                        }
                        case TOP -> {
                            return true;
                        }
                    }
                }
            }
        }

        //CREDIT -> https://github.com/Wurst-Imperium/Mo-Glass/blob/master/src/main/java/net/wurstclient/glass/GlassStairsBlock.java

        // other stairs rear
        if (facingFrom == direction.getOpposite()
                && shapeFrom != OUTER_LEFT
                && shapeFrom != OUTER_RIGHT)
            return true;

        // other curved stairs fully covered side
        if (facingFrom.getCounterClockWise() == direction
                && shapeFrom == INNER_RIGHT)
            return true;
        if (facingFrom.getClockWise() == direction
                && shapeFrom == INNER_LEFT)
            return true;

        // rear
        if (direction == facing && half == halfFrom) {
            if (facingFrom == facing.getCounterClockWise()
                    && shape == OUTER_LEFT
                    && shapeFrom != OUTER_RIGHT)
                return true;

            if (facingFrom == facing.getClockWise()
                    && shape == OUTER_RIGHT
                    && shapeFrom != OUTER_LEFT)
                return true;
        }

        // front
        if (direction == facing.getOpposite() && half == halfFrom) {
            if (facingFrom == facing.getCounterClockWise()
                    && shapeFrom != OUTER_LEFT)
                return true;

            if (facingFrom == facing.getClockWise()
                    && shapeFrom != OUTER_RIGHT)
                return true;

            if (facingFrom == facing.getOpposite())
                return true;
        }

        // left
        if (direction == facing.getCounterClockWise() && half == halfFrom) {
            if (facingFrom == direction && shape != INNER_LEFT
                    && shapeFrom == INNER_RIGHT)
                return true;

            if (facingFrom == facing && shapeFrom != OUTER_LEFT)
                return true;

            if (facingFrom == facing.getClockWise()
                    && shapeFrom == OUTER_LEFT
                    && shape != INNER_LEFT)
                return true;

            if (facingFrom == facing.getOpposite()
                    && shape == OUTER_RIGHT)
                return true;
        }

        // right
        if (direction == facing.getClockWise() && half == halfFrom) {
            if (facingFrom == direction && shape != INNER_RIGHT
                    && shapeFrom == INNER_LEFT)
                return true;

            if (facingFrom == facing && shapeFrom != OUTER_RIGHT)
                return true;

            if (facingFrom == facing.getCounterClockWise()
                    && shapeFrom == OUTER_RIGHT
                    && shape != INNER_RIGHT)
                return true;

            return facingFrom == facing.getOpposite()
                    && shape == OUTER_LEFT;
        }

        return false;
    }

    private boolean isInvisibleToDoor(BlockState state, BlockState stateFrom, Direction direction) {
        Direction facing = state.getValue(FACING);
        Direction facingFrom = stateFrom.getValue(DoorBlock.FACING);
        DoorHingeSide hingeFrom = stateFrom.getValue(DoorBlock.HINGE);
        boolean openFrom = stateFrom.getValue(DoorBlock.OPEN);

        if (direction == facing &&
                ((facingFrom == facing && !openFrom) ||
                (facingFrom == facing.getCounterClockWise() && hingeFrom == DoorHingeSide.LEFT && openFrom) ||
                (facingFrom == facing.getClockWise() && hingeFrom == DoorHingeSide.RIGHT && openFrom))) return true;
        if (direction == facing.getOpposite() &&
                ((facingFrom == facing.getOpposite() && !openFrom) ||
                (facingFrom == facing.getCounterClockWise() && hingeFrom == DoorHingeSide.RIGHT && openFrom) ||
                (facingFrom == facing.getClockWise() && hingeFrom == DoorHingeSide.LEFT && openFrom))) return true;
        if (direction == facing.getClockWise() &&
                ((facingFrom == facing.getClockWise() && !openFrom) ||
                (facingFrom == facing && hingeFrom == DoorHingeSide.LEFT && openFrom) ||
                (facingFrom == facing.getOpposite() && hingeFrom == DoorHingeSide.RIGHT && openFrom))) return true;
        return direction == facing.getCounterClockWise() &&
                ((facingFrom == facing.getCounterClockWise() && !openFrom) ||
                        (facingFrom == facing && hingeFrom == DoorHingeSide.RIGHT && openFrom) ||
                        (facingFrom == facing.getOpposite() && hingeFrom == DoorHingeSide.LEFT && openFrom));
    }
}
