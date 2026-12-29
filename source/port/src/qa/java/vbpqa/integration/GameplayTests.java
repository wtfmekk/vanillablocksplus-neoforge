package vbpqa.integration;

import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.AbstractCookingRecipe;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.item.crafting.SingleRecipeInput;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import vanillablocksplus.registry.ModContent;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class GameplayTests {
    @GameTest(template = "arena")
    public static void craftingGridAndDyeing(GameTestHelper test) {
        var log = Items.OAK_LOG;
        var empty = Items.AIR;
        craft(test, "oak_log_stairs", "oak_log_stairs", 4, 3, 3,
                log, empty, empty, log, log, empty, log, log, log);
        craft(test, "copper_bit", "copper_bit", 8, 2, 2,
                Items.COPPER_INGOT, Items.COPPER_INGOT, Items.COPPER_INGOT, Items.COPPER_INGOT);
        var bit = ModContent.item("copper_bit");
        craft(test, "copper_wall", "copper_wall", 6, 3, 2, bit, bit, bit, bit, bit, bit);
        var slab = ModContent.item("red_concrete_powder_slab");
        craft(test, "red_concrete_powder_trapdoor", "red_concrete_powder_trapdoor", 2, 3, 2,
                slab, slab, slab, slab, slab, slab);
        craft(test, "dye_blue_wool_slab", "blue_wool_slab", 1, 2, 1,
                ModContent.item("red_wool_slab"), Items.BLUE_DYE);
        var invalid = CraftingInput.of(2, 1, List.of(new ItemStack(Items.BLUE_DYE),
                new ItemStack(ModContent.item("blue_wool_slab"))));
        var dye = recipe(test, "dye_blue_wool_slab");
        test.assertFalse(dye.matches(invalid, test.getLevel()), "Dyeing already blue wool blue should fail");
        test.succeed();
    }

    private static CraftingRecipe recipe(GameTestHelper test, String path) {
        var key = ResourceLocation.fromNamespaceAndPath(RuntimeManifest.NAMESPACE, path);
        return (CraftingRecipe) test.getLevel().getRecipeManager().byKey(key).orElseThrow().value();
    }

    private static void craft(GameTestHelper test, String path, String product, int count,
                              int width, int height, Item... ingredients) {
        var level = test.getLevel();
        var grid = Arrays.stream(ingredients).map(item -> item == Items.AIR ? ItemStack.EMPTY : new ItemStack(item)).toList();
        var input = CraftingInput.of(width, height, grid);
        var match = level.getRecipeManager().getRecipeFor(RecipeType.CRAFTING, input, level);
        test.assertTrue(match.isPresent(), "No match for " + path);
        var holder = match.orElseThrow();
        test.assertTrue(holder.value() == recipe(test, path), "Expected " + path + ", first match " + holder.id());
        var output = holder.value().assemble(input, level.registryAccess());
        test.assertTrue(output.is(ModContent.item(product)) && output.getCount() == count, path + " yielded " + output);
    }

    // Independent release comparison of every slot and output is done against the exported live recipe registry.
    @GameTest(template = "arena")
    public static void everyRecipeMatchesAndAssembles(GameTestHelper test) {
        var level = test.getLevel();
        var seen = new HashSet<ResourceLocation>();
        int shaped = 0, dyed = 0, smelted = 0, blasted = 0;
        for (var holder : level.getRecipeManager().getRecipes()) {
            if (!RuntimeManifest.inScope(holder.id())) continue;
            test.assertTrue(seen.add(holder.id()), "Duplicate recipe " + holder.id());
            var recipe = holder.value();
            var expected = recipe.getResultItem(level.registryAccess());
            var slots = recipe.getIngredients();
            int variants = slots.stream().mapToInt(i -> i.getItems().length).max().orElseThrow();
            test.assertTrue(variants > 0 && !expected.isEmpty(), "Empty recipe " + holder.id());
            for (int variant = 0; variant < variants; ++variant) {
                int index = variant;
                var items = slots.stream().map(i -> select(i, index)).toList();
                ItemStack result;
                if (recipe instanceof CraftingRecipe crafting) {
                    int width = recipe instanceof ShapedRecipe grid ? grid.getWidth() : items.size();
                    int height = recipe instanceof ShapedRecipe grid ? grid.getHeight() : 1;
                    var input = CraftingInput.of(width, height, items);
                    test.assertTrue(crafting.matches(input, level), "Crafting mismatch " + holder.id() + " " + items);
                    result = crafting.assemble(input, level.registryAccess());
                } else if (recipe instanceof AbstractCookingRecipe cooking) {
                    var input = new SingleRecipeInput(items.getFirst());
                    test.assertTrue(cooking.matches(input, level), "Cooking mismatch " + holder.id() + " " + items);
                    result = cooking.assemble(input, level.registryAccess());
                } else {
                    throw new IllegalStateException("Unhandled recipe " + holder.id());
                }
                test.assertTrue(ItemStack.matches(result, expected), holder.id() + " yielded " + result);
            }
            if (recipe instanceof ShapedRecipe) shaped++;
            else if (recipe instanceof CraftingRecipe) dyed++;
            else if (recipe.getType() == RecipeType.SMELTING) smelted++;
            else if (recipe.getType() == RecipeType.BLASTING) blasted++;
        }
        test.assertTrue(shaped == 2960 && dyed == 144 && smelted == 261 && blasted == 18,
                "Recipe counts " + shaped + "/" + dyed + "/" + smelted + "/" + blasted);
        test.succeed();
    }

    private static ItemStack select(Ingredient slot, int variant) {
        if (slot.isEmpty()) return ItemStack.EMPTY;
        var options = slot.getItems();
        return options[variant % options.length].copy();
    }

    @GameTest(template = "arena", timeoutTicks = 260)
    public static void furnacesConsumeCoalShapesAndProcessInputs(GameTestHelper test) {
        var kiln = furnace(test, new BlockPos(3, 2, 4), false, "blue_terracotta_button", "coal_wall");
        var blast = furnace(test, new BlockPos(6, 2, 4), true, "ancient_debris_slab", "coal_stairs");
        test.succeedWhen(() -> {
            finished(test, kiln, ModContent.item("blue_glazed_terracotta_button"));
            finished(test, blast, Items.NETHERITE_SCRAP);
        });
    }

    private static AbstractFurnaceBlockEntity furnace(GameTestHelper test, BlockPos pos, boolean blast,
                                                      String input, String fuel) {
        test.setBlock(pos, blast ? Blocks.BLAST_FURNACE : Blocks.FURNACE);
        var block = (AbstractFurnaceBlockEntity) test.getLevel().getBlockEntity(test.absolutePos(pos));
        block.setItem(0, new ItemStack(ModContent.item(input)));
        block.setItem(1, new ItemStack(ModContent.item(fuel)));
        return block;
    }

    private static void finished(GameTestHelper test, AbstractFurnaceBlockEntity furnace, Item expected) {
        var stack = furnace.getItem(2);
        test.assertTrue(stack.is(expected) && stack.getCount() == 1, "Expected " + expected + ", found " + stack);
        test.assertTrue(furnace.getItem(0).isEmpty() && furnace.getItem(1).isEmpty(), "Unconsumed furnace items");
    }
}
