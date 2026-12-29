package vbpqa.integration;

import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.item.crafting.AbstractCookingRecipe;
import net.minecraft.world.item.crafting.ShapedRecipe;

record ServerData(Map<String, Product> recipes, List<String> loot, Map<String, List<String>> advancementRewards,
                  Map<String, Map<String, List<String>>> tags) {
    record Product(String type, String item, int count, Integer cookingTime, Float experience,
                   Integer width, Integer height, List<List<String>> ingredients) {}

    static ServerData collect(MinecraftServer server) {
        var recipes = new TreeMap<String, Product>();
        for (var holder : server.getRecipeManager().getRecipes()) {
            if (!RuntimeManifest.inScope(holder.id())) continue;
            var recipe = holder.value();
            var type = BuiltInRegistries.RECIPE_SERIALIZER.getKey(recipe.getSerializer()).toString();
            var stack = recipe.getResultItem(server.registryAccess());
            var item = BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
            var ingredients = recipe.getIngredients().stream().map(ingredient ->
                    Arrays.stream(ingredient.getItems()).map(entry -> BuiltInRegistries.ITEM.getKey(entry.getItem()).toString())
                            .sorted().toList()).toList();
            Integer width = null;
            Integer height = null;
            if (recipe instanceof ShapedRecipe shaped) {
                width = shaped.getWidth();
                height = shaped.getHeight();
            }
            Integer time = null;
            Float xp = null;
            if (recipe instanceof AbstractCookingRecipe cooking) {
                time = cooking.getCookingTime();
                xp = cooking.getExperience();
            }
            recipes.put(holder.id().toString(), new Product(type, item, stack.getCount(), time, xp, width, height, ingredients));
        }
        var loot = server.reloadableRegistries().getKeys(Registries.LOOT_TABLE).stream()
                .filter(RuntimeManifest::inScope).map(ResourceLocation::toString).sorted().toList();
        var advancements = new TreeMap<String, List<String>>();
        for (var advancement : server.getAdvancements().getAllAdvancements()) {
            if (!RuntimeManifest.inScope(advancement.id())) continue;
            advancements.put(advancement.id().toString(), advancement.value().rewards().recipes().stream()
                    .map(ResourceLocation::toString).toList());
        }
        var tags = new TreeMap<String, Map<String, List<String>>>();
        tags.put("block", tags(BuiltInRegistries.BLOCK));
        tags.put("item", tags(BuiltInRegistries.ITEM));
        return new ServerData(recipes, loot, advancements, tags);
    }

    private static <T> Map<String, List<String>> tags(Registry<T> registry) {
        var result = new TreeMap<String, List<String>>();
        registry.getTags().forEach(tag -> result.put(tag.getFirst().location().toString(),
                tag.getSecond().stream().map(holder -> registry.getKey(holder.value()).toString()).sorted().toList()));
        return result;
    }
}
