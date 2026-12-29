package vanillablocksplus.block.interaction;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.PressurePlateBlock;
import net.minecraft.world.level.block.WeatheringCopper;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockSetType;

// Ported from Fellter's copper/OxidizablePressurePlateBlock.java by tools/interaction/generate.py.
public final class OxidizablePressurePlateBlock extends PressurePlateBlock implements WeatheringCopper {
    private final WeatherState oxidationLevel;

    public OxidizablePressurePlateBlock(WeatheringCopper.WeatherState oxidationLevel, BlockSetType type,
            BlockBehaviour.Properties settings) {
        super(type, settings);
        this.oxidationLevel = oxidationLevel;
    }

    @Override
    public WeatherState getAge() {
        return oxidationLevel;
    }

    @Override
    protected boolean isRandomlyTicking(BlockState state) {
        return WeatheringCopper.getNext(this).isPresent();
    }

    @Override
    protected void randomTick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
        changeOverTime(state, level, pos, random);
    }
}
