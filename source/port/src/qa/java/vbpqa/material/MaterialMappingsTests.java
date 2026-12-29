package vbpqa.material;

import io.netty.buffer.Unpooled;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.AxeItem;
import net.minecraft.world.item.HoneycombItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.WeatheringCopper;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.ItemAbilities;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import net.neoforged.neoforge.network.connection.ConnectionType;
import net.neoforged.neoforge.network.payload.RegistryDataMapSyncPayload;
import net.neoforged.neoforge.registries.datamaps.DataMapType;
import net.neoforged.neoforge.registries.datamaps.builtin.NeoForgeDataMaps;
import vanillablocksplus.registry.ModContent;

/** Enumerate states including combinations that cannot be placed by hand. */
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class MaterialMappingsTests {
    private static final String NS = "vanillablocksplus";

    private static UseOnContext axeContext(GameTestHelper test) {
        var player = test.makeMockPlayer(GameType.SURVIVAL);
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.DIAMOND_AXE));
        BlockPos pos = test.absolutePos(new BlockPos(3, 2, 3));
        return new UseOnContext(player, InteractionHand.MAIN_HAND,
                new BlockHitResult(Vec3.atCenterOf(pos), Direction.UP, pos, false));
    }

    private static void checkState(GameTestHelper test, String action, BlockState original, Block target, BlockState result) {
        if (result == null || !result.is(target) || !original.getValues().equals(result.getValues())) {
            test.fail(action + " changed shared state or target " + original + " -> " + result + ", wanted " + target);
        }
    }

    @GameTest(template = "arena")
    public static void everyStrippableState(GameTestHelper test) {
        var context = axeContext(test);
        int blocks = 0;
        int states = 0;
        for (var block : BuiltInRegistries.BLOCK) {
            var key = BuiltInRegistries.BLOCK.getKey(block);
            if (!NS.equals(key.getNamespace())) continue;
            var mapped = BuiltInRegistries.BLOCK.getData(NeoForgeDataMaps.STRIPPABLES,
                    BuiltInRegistries.BLOCK.getResourceKey(block).orElseThrow());
            if (mapped == null) continue;
            blocks++;
            var stripped = ModContent.block("str_" + key.getPath());
            test.assertTrue(mapped.strippedBlock() == stripped, "Wrong target for " + key);
            for (BlockState state : block.getStateDefinition().getPossibleStates()) {
                checkState(test, "strip", state, stripped, AxeItem.getAxeStrippingState(state));
                checkState(test, "simulate strip", state, stripped,
                        state.getToolModifiedState(context, ItemAbilities.AXE_STRIP, true));
                states++;
            }
        }
        test.assertTrue(blocks == 189 && states == 13188, "Unexpected strip coverage " + blocks + "/" + states);
        test.assertTrue(context.getItemInHand().getDamageValue() == 0, "Simulated stripping damaged the axe");
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void everyCopperState(GameTestHelper test) {
        var context = axeContext(test);
        int waxed = 0, oxidized = 0, waxStates = 0, oxideStates = 0;
        for (var block : BuiltInRegistries.BLOCK) {
            var key = BuiltInRegistries.BLOCK.getKey(block);
            if (!NS.equals(key.getNamespace())) continue;
            var resource = BuiltInRegistries.BLOCK.getResourceKey(block).orElseThrow();
            var wax = BuiltInRegistries.BLOCK.getData(NeoForgeDataMaps.WAXABLES, resource);
            var oxide = BuiltInRegistries.BLOCK.getData(NeoForgeDataMaps.OXIDIZABLES, resource);
            if (wax == null && oxide == null) continue;
            test.assertTrue(block instanceof WeatheringCopper && wax != null, "Missing weathering or waxing for " + key);
            var copper = (WeatheringCopper) block;
            var next = WeatheringCopper.getNext(block);
            test.assertTrue((oxide != null) == (copper.getAge() != WeatheringCopper.WeatherState.OXIDIZED),
                    "Wrong terminal stage for " + key);
            test.assertTrue(wax.waxed() == ModContent.block("waxed_" + key.getPath()), "Wrong waxed variant for " + key);
            waxed++;
            if (oxide != null) {
                oxidized++;
                test.assertTrue(next.orElseThrow() == oxide.nextOxidationStage(), "Wrong next stage " + key);
                test.assertTrue(((WeatheringCopper) next.get()).getAge().ordinal() == copper.getAge().ordinal() + 1,
                        "Oxidation skipped a stage for " + key);
            }
            for (BlockState state : block.getStateDefinition().getPossibleStates()) {
                var waxedState = HoneycombItem.getWaxed(state).orElseThrow();
                checkState(test, "wax", state, wax.waxed(), waxedState);
                checkState(test, "simulate wax off", state, block,
                        waxedState.getToolModifiedState(context, ItemAbilities.AXE_WAX_OFF, true));
                test.assertTrue(HoneycombItem.getWaxed(waxedState).isEmpty(), "Waxed block can be waxed twice");
                test.assertTrue(WeatheringCopper.getNext(waxedState.getBlock()).isEmpty(), "Waxed block oxidizes");
                waxStates++;
                if (oxide != null) {
                    var oxidizedState = copper.getNext(state).orElseThrow();
                    checkState(test, "oxidize", state, oxide.nextOxidationStage(), oxidizedState);
                    checkState(test, "previous", state, block, WeatheringCopper.getPrevious(oxidizedState).orElseThrow());
                    checkState(test, "simulate scrape", state, block,
                            oxidizedState.getToolModifiedState(context, ItemAbilities.AXE_SCRAPE, true));
                    oxideStates++;
                } else {
                    test.assertTrue(copper.getNext(state).isEmpty(), "Terminal stage has a next state");
                }
            }
        }
        test.assertTrue(waxed == 128 && waxStates == 9192, "Unexpected wax coverage " + waxed + "/" + waxStates);
        test.assertTrue(oxidized == 96 && oxideStates == 6894, "Unexpected oxide coverage " + oxidized + "/" + oxideStates);
        test.assertTrue(context.getItemInHand().getDamageValue() == 0, "Simulated copper action damaged the axe");
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void fireAndFuelValues(GameTestHelper test) {
        var level = test.getLevel();
        var pos = test.absolutePos(new BlockPos(4, 2, 4));
        int flammable = 0, states = 0, fuels = 0;
        for (var block : BuiltInRegistries.BLOCK) {
            var key = BuiltInRegistries.BLOCK.getKey(block);
            if (!NS.equals(key.getNamespace())) continue;
            BlockState dry = block.defaultBlockState();
            int chance = dry.getFlammability(level, pos, Direction.UP);
            if (chance == 0) {
                test.assertTrue(dry.getFireSpreadSpeed(level, pos, Direction.UP) == 0, "Unexpected fire spread " + key);
                continue;
            }
            flammable++;
            for (var state : block.getStateDefinition().getPossibleStates()) {
                int expected = state.getOptionalValue(BlockStateProperties.WATERLOGGED).orElse(false) ? 0 : 5;
                for (var direction : Direction.values()) {
                    if (state.getFlammability(level, pos, direction) != expected
                            || state.getFireSpreadSpeed(level, pos, direction) != expected
                            || state.isFlammable(level, pos, direction) != (expected != 0)) {
                        test.fail("Incorrect fire values for " + state + " at face " + direction);
                    }
                }
                states++;
            }
        }
        var fuelPaths = Set.of("coal_button", "coal_door", "coal_fence", "coal_fence_gate", "coal_pressure_plate",
                "coal_slab", "coal_stairs", "coal_trapdoor", "coal_wall");
        for (var item : BuiltInRegistries.ITEM) {
            var key = BuiltInRegistries.ITEM.getKey(item);
            if (!NS.equals(key.getNamespace())) continue;
            var stack = new ItemStack(item);
            int expected = fuelPaths.contains(key.getPath()) ? 200 : 0;
            if (expected != 0) fuels++;
            test.assertTrue(stack.getBurnTime(RecipeType.SMELTING) == expected
                    && stack.getBurnTime(RecipeType.BLASTING) == expected
                    && AbstractFurnaceBlockEntity.isFuel(stack) == (expected != 0), "Wrong fuel value " + key);
        }
        test.assertTrue(flammable == 176 && states == 6688, "Unexpected fire coverage " + flammable + "/" + states);
        test.assertTrue(fuels == 9, "Unexpected coal entries " + fuels);
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void dataMapNetworkCodecs(GameTestHelper test) {
        checkPacket(test, BuiltInRegistries.BLOCK, NeoForgeDataMaps.STRIPPABLES, 189);
        checkPacket(test, BuiltInRegistries.BLOCK, NeoForgeDataMaps.OXIDIZABLES, 96);
        checkPacket(test, BuiltInRegistries.BLOCK, NeoForgeDataMaps.WAXABLES, 128);
        checkPacket(test, BuiltInRegistries.ITEM, NeoForgeDataMaps.FURNACE_FUELS, 9);
        test.succeed();
    }

    // Exercise the actual NeoForge 21.1 packet serializer without mutating the live registry.
    private static <T, V> void checkPacket(GameTestHelper test, Registry<T> registry, DataMapType<T, V> type, int count) {
        Map<ResourceKey<T>, V> entries = new HashMap<>();
        registry.getDataMap(type).forEach((key, value) -> {
            if (NS.equals(key.location().getNamespace())) entries.put(key, value);
        });
        test.assertTrue(entries.size() == count, type.id() + " entries " + entries.size());
        var sent = new RegistryDataMapSyncPayload<T>(registry.key(), Map.of(type.id(), entries));
        var buffer = new RegistryFriendlyByteBuf(Unpooled.buffer(), test.getLevel().registryAccess(), ConnectionType.NEOFORGE);
        try {
            RegistryDataMapSyncPayload.STREAM_CODEC.encode(buffer, sent);
            var received = RegistryDataMapSyncPayload.STREAM_CODEC.decode(buffer);
            test.assertTrue(sent.equals(received) && !buffer.isReadable(), "Data map packet mismatch " + type.id());
        } finally {
            buffer.release();
        }
    }
}
