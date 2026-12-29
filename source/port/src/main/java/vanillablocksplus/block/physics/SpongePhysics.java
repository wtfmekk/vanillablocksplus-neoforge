package vanillablocksplus.block.physics;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.BucketPickup;
import net.minecraft.world.level.block.FenceBlock;
import net.minecraft.world.level.block.LevelEvent;
import net.minecraft.world.level.block.LiquidBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import vanillablocksplus.registry.ModContent;

final class SpongePhysics {
    private static final Direction[] DIRECTIONS = Direction.values();

    private SpongePhysics() {}

    static void absorb(Level level, BlockPos pos, String wetPath) {
        // The origin counts towards 65, leaving room for up to 64 water positions within six steps.
        int count = BlockPos.breadthFirstTraversal(pos, 6, 65, (current, enqueue) -> {
            for (Direction direction : DIRECTIONS) enqueue.accept(current.relative(direction));
        }, current -> current.equals(pos) || drain(level, current));
        if (count > 1) {
            level.setBlock(pos, convert(level.getBlockState(pos), wetPath), Block.UPDATE_CLIENTS);
            level.levelEvent(LevelEvent.PARTICLES_DESTROY_BLOCK, pos, Block.getId(Blocks.WATER.defaultBlockState()));
        }
    }

    private static boolean drain(Level level, BlockPos pos) {
        if (!level.getFluidState(pos).is(FluidTags.WATER)) return false;
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof BucketPickup pickup && !pickup.pickupBlock(null, level, pos, state).isEmpty()) {
            return true;
        }
        if (state.is(Blocks.KELP) || state.is(Blocks.KELP_PLANT) || state.is(Blocks.SEAGRASS) || state.is(Blocks.TALL_SEAGRASS)) {
            Block.dropResources(state, level, pos, state.hasBlockEntity() ? level.getBlockEntity(pos) : null);
        } else if (!(state.getBlock() instanceof LiquidBlock)) {
            return false;
        }
        level.setBlock(pos, Blocks.AIR.defaultBlockState(), Block.UPDATE_ALL);
        return true;
    }

    private static BlockState convert(BlockState from, String targetPath) {
        BlockState result = ModContent.block(targetPath).withPropertiesOf(from);
        if (result.hasProperty(BlockStateProperties.WATERLOGGED)) {
            result = result.setValue(BlockStateProperties.WATERLOGGED, false);
        }
        return result;
    }

    static void dry(Level level, BlockPos pos, String dryPath) {
        if (!level.dimensionType().ultraWarm()) return;
        BlockState result = convert(level.getBlockState(pos), dryPath);
        if (result.getBlock() instanceof FenceBlock) {
            // WetSpongeFenceBlock in 2.1.0 takes the south connection from the west side on drying.
            result = result.setValue(FenceBlock.SOUTH, result.getValue(FenceBlock.WEST));
        }
        level.setBlock(pos, result, Block.UPDATE_ALL);
        level.levelEvent(LevelEvent.PARTICLES_WATER_EVAPORATING, pos, 0);
        float pitch = (1.0F + level.getRandom().nextFloat() * 0.2F) * 0.7F;
        level.playSound(null, pos, SoundEvents.FIRE_EXTINGUISH, SoundSource.BLOCKS, 1.0F, pitch);
    }

    static void drip(BlockState state, Level level, BlockPos pos, RandomSource random) {
        Direction side = Direction.getRandom(random);
        if (side == Direction.UP) return;
        BlockPos neighbor = pos.relative(side);
        if (state.canOcclude() && level.getBlockState(neighbor).isFaceSturdy(level, neighbor, side.getOpposite())) return;
        double x = pos.getX();
        double y = pos.getY();
        double z = pos.getZ();
        if (side == Direction.DOWN) {
            y -= 0.05;
            x += random.nextDouble();
            z += random.nextDouble();
        } else {
            y += random.nextDouble() * 0.8;
            if (side.getAxis() == Direction.Axis.X) {
                z += random.nextDouble();
                x += side == Direction.EAST ? 1.1 : 0.05;
            } else {
                x += random.nextDouble();
                z += side == Direction.SOUTH ? 1.1 : 0.05;
            }
        }
        level.addParticle(ParticleTypes.DRIPPING_WATER, x, y, z, 0.0, 0.0, 0.0);
    }
}
