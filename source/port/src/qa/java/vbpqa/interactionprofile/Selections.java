package vbpqa.interactionprofile;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.RecipeInput;
import net.minecraft.world.item.crafting.RecipeManager;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.item.crafting.SingleRecipeInput;
import net.minecraft.world.level.Level;

/** Compare the manager's first-match selection, including competitions with vanilla recipes. */
final class Selections {
    private static ItemStack choose(Ingredient slot, int index) {
        var options = slot.getItems();
        return options.length == 0 ? ItemStack.EMPTY : options[index % options.length].copy();
    }

    private static <I extends RecipeInput, T extends Recipe<I>> List<String> match(
            Level level, RecipeType<T> type, I grid, List<RecipeHolder<T>> candidates) {
        RecipeManager manager = level.getRecipeManager();
        var first = manager.getRecipeFor(type, grid, level).orElseThrow();
        var ids = new ArrayList<String>();
        for (var candidate : candidates) {
            if (candidate.value().matches(grid, level)) ids.add(candidate.id().toString());
        }
        if (!ids.getFirst().equals(first.id().toString())) {
            throw new IllegalStateException("Unexpected first match " + first.id() + " for " + ids);
        }
        return ids;
    }

    static Map<String, List<String>> collect(Level level) {
        RecipeManager manager = level.getRecipeManager();
        var crafting = manager.getAllRecipesFor(RecipeType.CRAFTING);
        var smelting = manager.getAllRecipesFor(RecipeType.SMELTING);
        var blasting = manager.getAllRecipesFor(RecipeType.BLASTING);
        var selections = new TreeMap<String, List<String>>();
        for (var holder : manager.getRecipes()) {
            if (!holder.id().getNamespace().equals("vanillablocksplus")) continue;
            var recipe = holder.value();
            var slots = recipe.getIngredients();
            int variants = slots.stream().mapToInt(i -> i.getItems().length).max().orElseThrow();
            for (int index = 0; index < variants; index++) {
                int n = index;
                var items = slots.stream().map(ingredient -> choose(ingredient, n)).toList();
                List<String> matches;
                if (recipe instanceof CraftingRecipe) {
                    int width = recipe instanceof ShapedRecipe grid ? grid.getWidth() : items.size();
                    int height = recipe instanceof ShapedRecipe grid ? grid.getHeight() : 1;
                    matches = match(level, RecipeType.CRAFTING, CraftingInput.of(width, height, items), crafting);
                } else if (recipe.getType() == RecipeType.SMELTING) {
                    matches = match(level, RecipeType.SMELTING, new SingleRecipeInput(items.getFirst()), smelting);
                } else if (recipe.getType() == RecipeType.BLASTING) {
                    matches = match(level, RecipeType.BLASTING, new SingleRecipeInput(items.getFirst()), blasting);
                } else throw new IllegalStateException("Unobserved recipe " + holder.id());
                if (!matches.contains(holder.id().toString())) throw new IllegalStateException(holder.id().toString());
                selections.put(holder.id() + "#" + index, matches);
            }
        }
        return selections;
    }

    private Selections() {}
}
