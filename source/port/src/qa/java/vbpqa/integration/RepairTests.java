package vbpqa.integration;

import com.mojang.logging.LogUtils;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.storage.loot.BuiltInLootTables;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/** Check both sides of each former conflict, including vanilla grids no longer sampled by the mod. */
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class RepairTests {
    private static final String MOD = "vanillablocksplus:";
    private static final String VANILLA = "minecraft:";

    private static void vanilla(GameTestHelper test, String ingredient, String result, int count, String... rows) {
        match(test, ingredient, VANILLA + result, VANILLA + result, count, rows);
    }

    private static void fixed(GameTestHelper test, String ingredient, String result, int count, String... rows) {
        match(test, ingredient, MOD + result, MOD + result, count, rows);
    }

    private static void match(GameTestHelper test, String ingredient, String id, String result, int count, String... rows) {
        var item = BuiltInRegistries.ITEM.getOptional(ResourceLocation.withDefaultNamespace(ingredient)).orElseThrow();
        var level = test.getLevel();
        var inputs = new ArrayList<ItemStack>();
        for (var row : rows) {
            for (int i = 0; i < row.length(); ++i) {
                inputs.add(row.charAt(i) == '#' ? new ItemStack(item) : ItemStack.EMPTY);
            }
        }
        var grid = CraftingInput.of(rows[0].length(), rows.length, inputs);
        var matches = level.getRecipeManager().getRecipesFor(RecipeType.CRAFTING, grid, level);
        test.assertTrue(matches.size() == 1 && matches.getFirst().id().equals(ResourceLocation.parse(id)),
                id + " expected sole match, got " + matches);
        var out = matches.getFirst().value().assemble(grid, level.registryAccess());
        test.assertTrue(BuiltInRegistries.ITEM.getKey(out.getItem()).equals(ResourceLocation.parse(result))
                && out.getCount() == count, "Unexpected result for " + id + " " + out);
    }

    @GameTest(template = "arena", batch = "fixes")
    public static void vanillaAndFixedGridsRemainDistinct(GameTestHelper test) {
        for (var color : DyeColor.values()) {
            var glass = color.getName() + "_stained_glass";
            vanilla(test, glass, glass + "_pane", 16, "###", "###");
            fixed(test, glass, glass + "_wall", 6, "###", "   ", "###");
            fixed(test, glass, glass + "_button", 1, "#");
        }
        for (var raw : List.of("raw_iron", "raw_copper", "raw_gold")) {
            vanilla(test, raw + "_block", raw, 9, "#");
            fixed(test, raw + "_block", raw + "_button", 2, "#", "#");
        }
        match(test, "waxed_copper_block", VANILLA + "copper_ingot_from_waxed_copper_block",
                VANILLA + "copper_ingot", 9, "#");
        fixed(test, "waxed_copper_block", "waxed_copper_button", 2, "#", "#");
        for (var sandstone : List.of("sandstone", "red_sandstone")) {
            vanilla(test, "cut_" + sandstone, sandstone + "_stairs", 4, "#  ", "## ", "###");
            fixed(test, "cut_" + sandstone, "cut_" + sandstone + "_stairs", 4, "###", "## ", "#  ");
        }
        vanilla(test, "iron_ingot", "iron_trapdoor", 1, "##", "##");
        vanilla(test, "iron_ingot", "iron_bars", 16, "###", "###");
        vanilla(test, "snow_block", "snow", 6, "###");
        fixed(test, "iron_ingot", "iron_bit", 8, " # ", "# #", " # ");
        fixed(test, "iron_ingot", "iron_wall", 6, "###", "   ", "###");
        fixed(test, "snow_block", "snow_slab", 6, "#", "#", "#");
        fixed(test, "cobblestone", "cobblestone_button", 1, "#");
        fixed(test, "cobblestone", "cobblestone_pressure_plate", 1, "##");
        LogUtils.getLogger().info("Verified 25 vanilla grids and 43 distinct fixed grids with counts");
        test.succeed();
    }

    @GameTest(template = "arena", batch = "fixes")
    public static void bedrockLootDoesNotMakeBedrockMineable(GameTestHelper test) {
        var world = test.getLevel();
        var pos = test.absolutePos(new BlockPos(6, 2, 6));
        var vanilla = Blocks.BEDROCK.defaultBlockState();
        test.assertTrue(Blocks.BEDROCK.getLootTable().equals(BuiltInLootTables.EMPTY),
                "Vanilla bedrock loot changed");
        int count = 0;
        for (var key : BuiltInRegistries.BLOCK.keySet()) {
            if (!RuntimeManifest.inScope(key) || !key.getPath().startsWith("bedrock_")) continue;
            var block = BuiltInRegistries.BLOCK.get(key);
            test.assertTrue(block.getExplosionResistance() == Blocks.BEDROCK.getExplosionResistance(),
                    "Different blast resistance for " + key);
            for (var state : block.getStateDefinition().getPossibleStates()) {
                test.assertTrue(state.getDestroySpeed(world, pos) == -1.0F && state.instrument() == vanilla.instrument()
                        && !state.isValidSpawn(world, pos, EntityType.ZOMBIE), "Changed bedrock properties for " + state);
            }
            ++count;
        }
        test.assertTrue(count == 9, "Missing bedrock shapes");
        test.succeed();
    }
}
