package vbpqa.recipecheck;

import com.mojang.logging.LogUtils;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.advancements.CriteriaTriggers;
import net.minecraft.advancements.critereon.InventoryChangeTrigger;
import net.minecraft.advancements.critereon.RecipeUnlockedTrigger;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.level.GameType;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

import static vbpqa.recipecheck.RecipeChecks.ours;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class AdvancementLinkTests {
    @GameTest(template = "arena", batch = "recipe_conflicts")
    public static void everyRecipeHasReachableAdvancement(GameTestHelper test) {
        var server = test.getLevel().getServer();
        var manager = server.getRecipeManager();
        var advancements = server.getAdvancements();
        var root = ResourceLocation.withDefaultNamespace("recipes/root");
        test.assertTrue(advancements.get(root) != null, "No vanilla recipe root");
        var pending = new HashSet<ResourceLocation>();
        for (var recipe : manager.getRecipes()) {
            if (!ours(recipe.id())) continue;
            var type = recipe.value().getType();
            test.assertTrue(type == RecipeType.CRAFTING || type == RecipeType.SMELTING || type == RecipeType.BLASTING,
                    "Unchecked recipe type " + recipe.id());
            test.assertTrue(pending.add(recipe.id()), "Duplicate recipe " + recipe.id());
        }
        test.assertFalse(pending.isEmpty(), "No mod recipes");
        int recipes = pending.size();
        int inventoryTriggers = 0;
        int ingredientTriggers = 0;
        var inventory = test.makeMockPlayer(GameType.SURVIVAL).getInventory();
        inventory.clearContent();
        for (var holder : advancements.getAllAdvancements()) {
            var name = holder.id();
            if (!ours(name)) continue;
            var advancement = holder.value();
            test.assertTrue(root.equals(advancement.parent().orElse(null)), "Wrong parent of " + name);
            var path = name.getPath();
            test.assertTrue(path.startsWith("recipes/"), "Unexpected mod advancement " + name);
            var key = ResourceLocation.fromNamespaceAndPath(name.getNamespace(), path.substring(path.lastIndexOf('/') + 1));
            test.assertTrue(pending.remove(key), "Orphan or duplicate advancement " + name);
            var recipe = manager.byKey(key).orElseThrow();
            test.assertTrue(advancement.rewards().recipes().equals(List.of(key)), "Reward mismatch " + name);
            var requirements = advancement.requirements();
            test.assertTrue(requirements.size() == 1 && requirements.names().equals(advancement.criteria().keySet()),
                    "Expected a single OR group in " + name);
            var ingredients = ingredients(recipe);
            int unlocks = 0;
            boolean reachable = false;
            for (var entry : advancement.criteria().entrySet()) {
                String criterion = entry.getKey();
                var value = entry.getValue();
                test.assertTrue(requirements.test(criterion::equals), "Criterion alone cannot unlock " + name + "/" + criterion);
                if (value.trigger() == CriteriaTriggers.RECIPE_UNLOCKED
                        && value.triggerInstance() instanceof RecipeUnlockedTrigger.TriggerInstance trigger) {
                    test.assertTrue(trigger.player().isEmpty() && trigger.matches(recipe), "Unlock mismatch " + name);
                    unlocks++;
                } else if (value.trigger() == CriteriaTriggers.INVENTORY_CHANGED
                        && value.triggerInstance() instanceof InventoryChangeTrigger.TriggerInstance trigger) {
                    test.assertTrue(trigger.player().isEmpty() && trigger.items().size() == 1,
                            "Unsupported inventory condition " + name + "/" + criterion);
                    var allowed = trigger.items().getFirst().items().orElseThrow();
                    boolean viable = false;
                    boolean genuine = false;
                    for (var option : allowed) {
                        var item = option.value();
                        if (!accepts(trigger, inventory, item)) continue;
                        viable = true;
                        if (ingredients.contains(item)) genuine = true;
                    }
                    test.assertTrue(viable, "Unreachable inventory condition " + name + "/" + criterion);
                    inventoryTriggers++;
                    if (genuine) {
                        reachable = true;
                        ingredientTriggers++;
                    }
                } else {
                    test.fail("Unrecognized criterion " + name + "/" + criterion);
                }
            }
            test.assertTrue(unlocks == 1 && reachable, "Missing recipe or ingredient unlock " + name);
        }
        test.assertTrue(pending.isEmpty(), "No matching advancement for " + pending.stream().limit(10).toList());
        LogUtils.getLogger().info("VBP verified {} recipe unlocks and rewards, {} independent inventory conditions, "
                        + "{} matching recipe ingredients", recipes, inventoryTriggers, ingredientTriggers);
        test.succeed();
    }

    private static Set<Item> ingredients(RecipeHolder<?> recipe) {
        var result = new HashSet<Item>();
        for (var slot : recipe.value().getIngredients()) result.addAll(CraftingGrid.domain(slot, recipe.id()));
        return result;
    }

    // Run the real trigger predicate on a one-item inventory. Additional historical OR criteria may refer to the product.
    private static boolean accepts(InventoryChangeTrigger.TriggerInstance trigger, Inventory inventory, Item item) {
        var stack = new ItemStack(item);
        inventory.setItem(0, stack);
        return trigger.matches(inventory, stack, stack.getMaxStackSize() == 1 ? 1 : 0, inventory.getContainerSize() - 1, 1);
    }
}
