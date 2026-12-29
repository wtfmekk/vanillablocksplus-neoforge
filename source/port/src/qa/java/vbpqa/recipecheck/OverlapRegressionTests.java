package vbpqa.recipecheck;

import java.util.Map;
import net.minecraft.core.NonNullList;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingBookCategory;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.item.crafting.ShapedRecipePattern;
import net.minecraft.world.item.crafting.ShapelessRecipe;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/** Small counterexamples made with the real recipe classes. The active recipe manager stays untouched. */
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class OverlapRegressionTests {
    @GameTest(template = "arena", batch = "recipe_conflicts")
    public static void hiddenGridIntersectionsAreDetected(GameTestHelper test) {
        var oak = Ingredient.of(Items.OAK_PLANKS);
        var spruce = Ingredient.of(Items.SPRUCE_PLANKS);
        var either = Ingredient.of(Items.OAK_PLANKS, Items.SPRUCE_PLANKS);
        var keys = Map.of('A', oak, 'B', spruce, 'X', either);

        // Neither alternating sample (ABA or BAB) hits AAB, even reflected. The full domain still contains AAB.
        var flexible = shaped(keys, "XXX");
        var restricted = shaped(keys, "AAB");
        for (int sample = 0; sample < 2; sample++) {
            test.assertFalse(restricted.matches(grid(flexible).sample(sample, false), test.getLevel()),
                    "Mixed-color fixture must hide the conflict from ordinary samples");
        }
        verify(test, flexible, restricted, true);
        var diagonal = shaped(keys, "A ", " B");
        verify(test, diagonal, shaped(keys, " A", "B "), true);
        verify(test, diagonal, shaped(keys, "AB"), false);

        // The first shapeless ingredient must give up its initial oak match to satisfy the second one.
        var wildcard = shapeless(Ingredient.of(ItemTags.PLANKS), oak);
        verify(test, diagonal, wildcard, true);
        verify(test, wildcard, diagonal, true);
        verify(test, wildcard, shapeless(spruce, oak), true);
        verify(test, diagonal, shapeless(oak, oak), false);
        test.succeed();
    }

    private static CraftingRecipe shaped(Map<Character, Ingredient> keys, String... rows) {
        String pattern = String.join("", rows);
        var used = new java.util.HashMap<>(keys);
        used.keySet().removeIf(key -> pattern.indexOf(key) < 0);
        return new ShapedRecipe("", CraftingBookCategory.MISC, ShapedRecipePattern.of(used, rows), new ItemStack(Items.STICK));
    }

    private static CraftingRecipe shapeless(Ingredient... slots) {
        return new ShapelessRecipe("", CraftingBookCategory.MISC, new ItemStack(Items.STICK),
                NonNullList.of(Ingredient.EMPTY, slots));
    }

    private static CraftingGrid grid(CraftingRecipe recipe) {
        return CraftingGrid.read(new RecipeHolder<>(ResourceLocation.fromNamespaceAndPath("vbpqa", "synthetic"), recipe));
    }

    private static void verify(GameTestHelper test, CraftingRecipe first, CraftingRecipe second, boolean expected) {
        var witness = grid(first).overlap(grid(second));
        test.assertTrue((witness != null) == expected, "Unexpected grid intersection for "
                + first.getIngredients() + " and " + second.getIngredients());
        if (witness != null) {
            test.assertTrue(first.matches(witness, test.getLevel()) && second.matches(witness, test.getLevel()),
                    "Both real recipe matchers must accept the reported overlap " + witness.items());
        }
    }
}
