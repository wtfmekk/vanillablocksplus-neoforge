package vbpqa.integration;

import java.util.HashSet;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.levelgen.LegacyRandomSource;
import net.minecraft.world.level.storage.loot.LootParams;
import net.minecraft.world.level.storage.loot.parameters.LootContextParamSets;
import net.minecraft.world.level.storage.loot.parameters.LootContextParams;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class DropTests {
    @GameTest(template = "arena")
    public static void everyBlockDropIncludingDoubleSlabsAndUpperDoors(GameTestHelper test) {
        var tables = new HashSet<>(test.getLevel().getServer().reloadableRegistries().getKeys(Registries.LOOT_TABLE));
        tables.removeIf(id -> !RuntimeManifest.inScope(id));
        int singles = 0, slabs = 0, doors = 0;
        var pos = test.absolutePos(new BlockPos(6, 2, 6));
        for (var id : BuiltInRegistries.BLOCK.keySet()) {
            if (!RuntimeManifest.inScope(id)) continue;
            var block = BuiltInRegistries.BLOCK.get(id);
            var state = block.defaultBlockState();
            var key = ResourceLocation.fromNamespaceAndPath(id.getNamespace(), "blocks/" + id.getPath());
            test.assertTrue(tables.remove(key), "Missing loot table " + key);
            test.assertTrue(block.getLootTable().location().equals(key), "Wrong loot key for " + id);
            test.assertTrue(BuiltInRegistries.ITEM.getKey(block.asItem()).equals(id), "Wrong item for " + id);
            drops(test, pos, state, 1);
            if (block instanceof SlabBlock) {
                test.assertTrue(state.getValue(SlabBlock.TYPE) == SlabType.BOTTOM, "Unexpected default for " + id);
                drops(test, pos, state.setValue(SlabBlock.TYPE, SlabType.TOP), 1);
                drops(test, pos, state.setValue(SlabBlock.TYPE, SlabType.DOUBLE), 2);
                slabs++;
            } else if (block instanceof DoorBlock) {
                test.assertTrue(state.getValue(DoorBlock.HALF) == DoubleBlockHalf.LOWER, "Unexpected default for " + id);
                drops(test, pos, state.setValue(DoorBlock.HALF, DoubleBlockHalf.UPPER), 0);
                doors++;
            } else {
                singles++;
            }
        }
        test.assertTrue(tables.isEmpty(), "Unexpected loot tables " + tables);
        test.assertTrue(singles == 2213 && slabs == 280 && doors == 317,
                "Unexpected loot classes " + singles + "/" + slabs + "/" + doors);
        test.succeed();
    }

    private static void drops(GameTestHelper test, BlockPos pos, BlockState state, int expected) {
        check(test, state, "normal", Block.getDrops(state, test.getLevel(), pos, null), expected);

        var server = test.getLevel().getServer();
        var table = server.reloadableRegistries().getLootTable(state.getBlock().getLootTable());
        var params = new LootParams.Builder(test.getLevel())
                .withParameter(LootContextParams.BLOCK_STATE, state)
                .withParameter(LootContextParams.ORIGIN, Vec3.atCenterOf(pos))
                .withParameter(LootContextParams.TOOL, ItemStack.EMPTY)
                .withParameter(LootContextParams.EXPLOSION_RADIUS, 2.0F)
                .create(LootContextParamSets.BLOCK);
        // A radius of two gives each item a survival probability of one half.
        check(test, state, "survives explosion", table.getRandomItems(params, rolls(0.25F, 0.25F)), expected);
        check(test, state, "destroyed by explosion", table.getRandomItems(params, rolls(0.75F, 0.75F)), 0);
        if (expected == 2) {
            // A double slab must roll per item. A single pool-level condition would return either zero or two.
            check(test, state, "partial slab decay", table.getRandomItems(params, rolls(0.25F, 0.75F)), 1);
        }
    }

    private static LegacyRandomSource rolls(float first, float second) {
        return new LegacyRandomSource(1L) {
            private boolean started;

            @Override
            public float nextFloat() {
                if (started) return second;
                started = true;
                return first;
            }
        };
    }

    private static void check(GameTestHelper test, BlockState state, String scenario, List<ItemStack> stacks, int expected) {
        // Explosion decay can leave an empty stack in the list after reducing its count to zero.
        boolean valid = expected == 0 ? stacks.stream().allMatch(ItemStack::isEmpty) : stacks.size() == 1 &&
                stacks.getFirst().is(state.getBlock().asItem()) && stacks.getFirst().getCount() == expected;
        if (!valid) test.fail(scenario + " expected " + expected + " self drops from " + state + ", got " + stacks);
    }
}
