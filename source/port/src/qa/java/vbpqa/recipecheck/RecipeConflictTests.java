package vbpqa.recipecheck;

import com.mojang.logging.LogUtils;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;
import net.minecraft.core.component.DataComponents;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.item.BannerItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.*;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.ShulkerBoxBlock;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

import static vbpqa.recipecheck.RecipeChecks.*;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class RecipeConflictTests {
    private record Entry(RecipeHolder<CraftingRecipe> holder, CraftingGrid grid) {}

    @GameTest(template = "arena", batch = "recipe_conflicts")
    public static void allCraftingGridsHaveOneResult(GameTestHelper test) {
        var level = test.getLevel();
        var manager = level.getRecipeManager();
        var targets = new ArrayList<Entry>();
        var special = new ArrayList<RecipeHolder<CraftingRecipe>>();
        var byItem = new HashMap<Item, List<Entry>>();
        var inputs = new LinkedHashSet<Item>();
        var loaded = manager.getAllRecipesFor(RecipeType.CRAFTING);
        for (var holder : loaded) {
            var type = holder.value().getClass();
            if (type != ShapedRecipe.class && type != ShapelessRecipe.class) {
                test.assertFalse(ours(holder.id()), "Unrecognized mod crafting recipe " + holder.id());
                special.add(holder);
                continue;
            }
            var entry = new Entry(holder, CraftingGrid.read(holder));
            var items = new LinkedHashSet<Item>();
            entry.grid.occupied().forEach(items::addAll);
            for (var item : items) byItem.computeIfAbsent(item, ignored -> new ArrayList<>()).add(entry);
            if (ours(holder.id())) {
                targets.add(entry);
                inputs.addAll(items);
            }
        }
        test.assertFalse(targets.isEmpty(), "No mod crafting recipes were loaded");
        for (var holder : special) {
            var required = necessaryInput(holder.value());
            for (var item : inputs) {
                if (required.test(new ItemStack(item))) {
                    test.fail("Cannot rule out " + holder.id() + " for mod ingredient " + item);
                }
            }
        }

        int samples = 0;
        int reflected = 0;
        int comparisons = 0;
        for (var target : targets) {
            var id = target.holder.id();
            var grid = target.grid;
            var recipe = target.holder.value();
            var declared = expected(test, target.holder);
            for (var other : candidates(target, byItem)) {
                if (other == target) continue;
                if (ours(other.holder.id()) && other.holder.id().compareTo(id) < 0) continue;
                ++comparisons;
                var shared = grid.overlap(other.grid);
                if (shared != null) {
                    String detail = id + " and " + other.holder.id() + " on " + describe(shared);
                    test.assertTrue(recipe.matches(shared, level) && other.holder.value().matches(shared, level),
                            "Intersection did not reproduce in the live matcher for " + detail);
                    test.fail("Overlapping crafting recipes " + detail);
                }
            }
            int variants = grid.occupied().stream().mapToInt(List::size).max().orElseThrow();
            for (int n = 0; n < variants; n++) {
                var input = grid.sample(n, false);
                // Full manager lookup covers all serializers, including the special recipes.
                var matches = manager.getRecipesFor(RecipeType.CRAFTING, input, level);
                if (matches.size() != 1 || !matches.getFirst().equals(target.holder)) {
                    test.fail(id + " on " + describe(input) + " matched " + matches);
                }
                result(test, id, declared, matches.getFirst().value().assemble(input, level.registryAccess()));
                ++samples;
                if (grid.shaped()) {
                    var mirror = grid.sample(n, true);
                    if (!recipe.matches(mirror, level)) test.fail(id + " rejects mirror " + describe(mirror));
                    result(test, id, declared, recipe.assemble(mirror, level.registryAccess()));
                    ++reflected;
                }
            }
        }
        LogUtils.getLogger().info("VBP crafting audit checked {} mod recipes against {} loaded recipes including {} special. "
                        + "{} candidate pairs, {} complete manager lookups, {} mirrored assemblies",
                targets.size(), loaded.size(), special.size(), comparisons, samples, reflected);
        test.succeed();
    }

    // Every intersection must supply the chosen mandatory cell. Include all alternatives for that cell.
    private static Set<Entry> candidates(Entry target, Map<Item, List<Entry>> index) {
        var mandatory = target.grid.occupied().stream().min(Comparator.comparingInt(
                items -> items.stream().mapToInt(item -> index.get(item).size()).sum())).orElseThrow();
        var result = new LinkedHashSet<Entry>();
        for (var item : mandatory) result.addAll(index.get(item));
        return result;
    }

    private static String describe(CraftingInput input) {
        return input.width() + "x" + input.height() + " " + input.items();
    }

    // Each vanilla 1.21.1 special matcher requires at least one of the following inputs.
    // With active tags and ordinary stacks, absence from the full input set rules out every grid layout.
    private static Predicate<ItemStack> necessaryInput(CraftingRecipe special) {
        return switch (special) {
            case ArmorDyeRecipe ignored -> stack -> stack.is(ItemTags.DYEABLE);
            case BannerDuplicateRecipe ignored -> stack -> stack.getItem() instanceof BannerItem;
            case BookCloningRecipe ignored -> stack -> stack.is(Items.WRITTEN_BOOK);
            case DecoratedPotRecipe ignored -> stack -> stack.is(ItemTags.DECORATED_POT_INGREDIENTS);
            case FireworkRocketRecipe ignored -> stack -> stack.is(Items.GUNPOWDER);
            case FireworkStarRecipe ignored -> stack -> stack.is(Items.GUNPOWDER);
            case FireworkStarFadeRecipe ignored -> stack -> stack.is(Items.FIREWORK_STAR);
            case MapCloningRecipe ignored -> stack -> stack.is(Items.FILLED_MAP);
            case MapExtendingRecipe ignored -> stack -> stack.is(Items.FILLED_MAP);
            case RepairItemRecipe ignored -> stack -> stack.has(DataComponents.MAX_DAMAGE);
            case ShieldDecorationRecipe ignored -> stack -> stack.is(Items.SHIELD);
            case ShulkerBoxColoring ignored -> stack -> Block.byItem(stack.getItem()) instanceof ShulkerBoxBlock;
            case SuspiciousStewRecipe ignored -> stack -> stack.is(Items.BOWL);
            case TippedArrowRecipe ignored -> stack -> stack.is(Items.LINGERING_POTION);
            default -> throw new IllegalStateException("Unknown special crafting recipe " + special.getClass());
        };
    }

    @GameTest(template = "arena", batch = "recipe_conflicts")
    public static void allCookingInputsHaveOneResultPerMachine(GameTestHelper test) {
        int smelting = cooking(test, RecipeType.SMELTING);
        int blasting = cooking(test, RecipeType.BLASTING);
        test.assertTrue(smelting > 0 && blasting > 0, "Missing mod cooking recipes");
        LogUtils.getLogger().info("VBP cooking audit checked {} smelting and {} blasting inputs", smelting, blasting);
        test.succeed();
    }

    private static <T extends AbstractCookingRecipe> int cooking(GameTestHelper test, RecipeType<T> type) {
        var level = test.getLevel();
        var manager = level.getRecipeManager();
        int count = 0;
        for (var holder : manager.getAllRecipesFor(type)) {
            if (!ours(holder.id())) continue;
            var declared = expected(test, holder);
            var ingredients = holder.value().getIngredients();
            test.assertTrue(ingredients.size() == 1 && !ingredients.getFirst().isEmpty(), "Missing input " + holder.id());
            for (var item : CraftingGrid.domain(ingredients.getFirst(), holder.id())) {
                var input = new SingleRecipeInput(new ItemStack(item));
                var matches = manager.getRecipesFor(type, input, level);
                if (matches.size() != 1 || !matches.getFirst().equals(holder)) {
                    test.fail(holder.id() + " with " + item + " matched " + matches);
                }
                result(test, holder.id(), declared, matches.getFirst().value().assemble(input, level.registryAccess()));
                count++;
            }
        }
        return count;
    }
}
