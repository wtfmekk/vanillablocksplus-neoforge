package vbpqa.states;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.StringJoiner;
import java.util.TreeMap;
import java.util.zip.GZIPOutputStream;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.EmptyBlockGetter;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/** Measures the actual states in a fixed empty world. See tools/qa/states for the independent Fabric observer. */
@EventBusSubscriber(modid = "vbpqa")
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class StateProbe {
    private static final EmptyBlockGetter WORLD = EmptyBlockGetter.INSTANCE;
    private static final BlockPos POS = BlockPos.ZERO;
    private static final Path OUTPUT = Path.of("vbpqa-states.tsv.gz");

    @SubscribeEvent
    public static void onServerStarted(ServerStartedEvent event) {
        if (Boolean.getBoolean("vbpqa.states")) writeReport();
    }

    @GameTest(template = "arena", batch = "state_observation")
    public static void allRegisteredStateProfiles(GameTestHelper test) {
        int count = writeReport();
        test.assertTrue(count == 196171, "Unexpected number of registered block states " + count);
        test.succeed();
    }

    private static int writeReport() {
        var blocks = new TreeMap<String, Block>();
        for (var id : BuiltInRegistries.BLOCK.keySet()) {
            if (id.getNamespace().equals("vanillablocksplus")) {
                blocks.put(id.toString(), BuiltInRegistries.BLOCK.get(id));
            }
        }
        int count = 0;
        try (var output = new BufferedWriter(new OutputStreamWriter(
                new GZIPOutputStream(Files.newOutputStream(OUTPUT)), StandardCharsets.UTF_8))) {
            for (var entry : blocks.entrySet()) {
                var rows = new ArrayList<String>();
                for (var state : entry.getValue().getStateDefinition().getPossibleStates()) {
                    rows.add(measure(entry.getKey(), state));
                }
                Collections.sort(rows);
                for (var row : rows) {
                    output.write(row);
                    output.write('\n');
                    count++;
                }
            }
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
        return count;
    }

    private static String measure(String id, BlockState state) {
        var properties = state.getProperties().stream().map(p -> value(p, state)).sorted().toList();
        var fluid = state.getFluidState();
        var row = new StringJoiner("\t").add(id).add(String.join(",", properties));
        row.add(boxes(state.getShape(WORLD, POS)));
        row.add(boxes(state.getCollisionShape(WORLD, POS)));
        row.add(boxes(state.getOcclusionShape(WORLD, POS)));
        row.add(boxes(state.getBlockSupportShape(WORLD, POS)));
        row.add(boxes(state.getInteractionShape(WORLD, POS)));
        row.add(boxes(state.getVisualShape(WORLD, POS, CollisionContext.empty())));
        row.add(BuiltInRegistries.FLUID.getKey(fluid.getType()) + "/" + fluid.getAmount());
        row.add(Integer.toString(state.getLightEmission(WORLD, POS)));
        row.add(Integer.toString(state.getLightBlock(WORLD, POS)));
        row.add(Boolean.toString(state.propagatesSkylightDown(WORLD, POS)));
        row.add(Float.toString(state.getShadeBrightness(WORLD, POS)));
        row.add(Boolean.toString(state.isRedstoneConductor(WORLD, POS)));
        row.add(Boolean.toString(state.isSolidRender(WORLD, POS)));
        row.add(Boolean.toString(state.isRandomlyTicking()));
        row.add(Boolean.toString(state.isSignalSource()));
        for (var face : Direction.values()) {
            row.add(Integer.toString(state.getSignal(WORLD, POS, face)));
            row.add(Integer.toString(state.getDirectSignal(WORLD, POS, face)));
            row.add(Boolean.toString(state.isFaceSturdy(WORLD, POS, face)));
            row.add(Boolean.toString(state.skipRendering(state, face)));
        }
        return row.toString();
    }

    private static <T extends Comparable<T>> String value(Property<T> property, BlockState state) {
        return property.getName() + "=" + property.getName(state.getValue(property));
    }

    private static String boxes(VoxelShape shape) {
        var bounds = new ArrayList<String>();
        for (var box : shape.toAabbs()) {
            bounds.add(box.minX + "," + box.minY + "," + box.minZ + "," + box.maxX + "," + box.maxY + "," + box.maxZ);
        }
        Collections.sort(bounds);
        return String.join(";", bounds);
    }
}
