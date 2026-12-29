package vbpqa.recipecheck;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.ShapedRecipe;

/** Finite item domains from the active recipe registry, after tag binding and shaped pattern trimming. */
record CraftingGrid(int width, List<List<Item>> cells, List<List<Item>> occupied, boolean shaped) {
    static List<Item> domain(Ingredient ingredient, ResourceLocation recipe) {
        if (ingredient.isEmpty()) return List.of();
        if (!ingredient.isSimple() || ingredient.hasNoItems()) {
            throw new IllegalStateException("Cannot enumerate ingredient in " + recipe + ": " + ingredient);
        }
        // Vanilla items, loaded tags and NeoForge compound lists all expose their complete simple item sets.
        var items = Arrays.stream(ingredient.getItems()).map(ItemStack::getItem).distinct().toList();
        for (var item : items) {
            if (item == Items.AIR || !ingredient.test(new ItemStack(item))) {
                throw new IllegalStateException("Nonmatching ingredient option " + item + " in " + recipe);
            }
        }
        return items;
    }

    static CraftingGrid read(RecipeHolder<CraftingRecipe> holder) {
        var slots = holder.value().getIngredients().stream().map(i -> domain(i, holder.id())).toList();
        var filled = slots.stream().filter(slot -> !slot.isEmpty()).toList();
        if (filled.isEmpty()) throw new IllegalStateException("Empty recipe " + holder.id());
        if (holder.value() instanceof ShapedRecipe grid) {
            return new CraftingGrid(grid.getWidth(), slots, filled, true);
        }
        // Place a shapeless sample in a legal crafting table even when its item count is not a multiple of three.
        int width = Math.min(3, filled.size());
        var cells = new ArrayList<>(filled);
        while (cells.size() % width != 0) cells.add(List.of());
        return new CraftingGrid(width, cells, filled, false);
    }

    private int reflected(int index) {
        return index + width - 1 - 2 * (index % width);
    }

    CraftingInput sample(int variant, boolean mirrored) {
        var result = new ArrayList<ItemStack>();
        for (int index = 0; index < cells.size(); index++) {
            int slot = mirrored ? reflected(index) : index;
            var choices = cells.get(slot);
            // Cycle each slot independently to exercise mixed colors as well as constant ingredients.
            result.add(choices.isEmpty() ? ItemStack.EMPTY
                    : new ItemStack(choices.get(Math.floorMod(variant + slot, choices.size()))));
        }
        return CraftingInput.of(width, cells.size() / width, result);
    }

    private static @Nullable Item common(List<Item> first, List<Item> second) {
        if (first.isEmpty() && second.isEmpty()) return Items.AIR;
        for (var option : first) if (second.contains(option)) return option;
        return null;
    }

    /** Return one concrete grid in the intersection, or null when every combination is disjoint. */
    @Nullable CraftingInput overlap(CraftingGrid other) {
        if (occupied.size() != other.occupied.size()) return null;
        if (!other.shaped) return matchUnordered(other.occupied);
        if (!shaped) return other.matchUnordered(occupied);
        if (width != other.width || cells.size() != other.cells.size()) return null;
        // Simultaneously reflecting both recipes preserves overlaps. Two relative orientations suffice.
        var direct = matchFixed(other, false);
        return direct != null ? direct : matchFixed(other, true);
    }

    private @Nullable CraftingInput matchFixed(CraftingGrid other, boolean mirrored) {
        var stacks = new ArrayList<ItemStack>(cells.size());
        for (int i = 0; i < cells.size(); i++) {
            var item = common(cells.get(i), other.cells.get(mirrored ? reflected(i) : i));
            if (item == null) return null;
            stacks.add(item == Items.AIR ? ItemStack.EMPTY : new ItemStack(item));
        }
        return CraftingInput.of(width, cells.size() / width, stacks);
    }

    // An overlapping unordered recipe requires a bijection between its ingredients and the nonempty cells.
    // Each edge exists exactly when at least one live item can satisfy both ingredients.
    private @Nullable CraftingInput matchUnordered(List<List<Item>> ingredients) {
        int[] assigned = new int[occupied.size()];
        Arrays.fill(assigned, -1);
        for (int i = 0; i < ingredients.size(); i++) {
            if (!assign(i, ingredients, assigned, new boolean[assigned.length])) return null;
        }
        var result = new ArrayList<ItemStack>(cells.size());
        int slot = 0;
        for (var cell : cells) {
            if (cell.isEmpty()) result.add(ItemStack.EMPTY);
            else result.add(new ItemStack(common(cell, ingredients.get(assigned[slot++]))));
        }
        return CraftingInput.of(width, cells.size() / width, result);
    }

    private boolean assign(int ingredient, List<List<Item>> ingredients, int[] assigned, boolean[] visited) {
        for (int slot = 0; slot < assigned.length; slot++) {
            if (visited[slot] || Collections.disjoint(occupied.get(slot), ingredients.get(ingredient))) continue;
            visited[slot] = true;
            if (assigned[slot] < 0 || assign(assigned[slot], ingredients, assigned, visited)) {
                assigned[slot] = ingredient;
                return true;
            }
        }
        return false;
    }
}
