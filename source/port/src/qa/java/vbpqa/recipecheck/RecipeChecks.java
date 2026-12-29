package vbpqa.recipecheck;

import com.google.gson.JsonParser;
import java.io.IOException;
import java.io.UncheckedIOException;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.RecipeHolder;

final class RecipeChecks {
    private RecipeChecks() {}

    static boolean ours(ResourceLocation id) {
        return "vanillablocksplus".equals(id.getNamespace());
    }

    // Compare the live recipe to the selected pack's JSON independently of getResultItem and assemble.
    static ItemStack expected(GameTestHelper test, RecipeHolder<?> recipe) {
        var name = recipe.id().withPrefix("recipe/").withSuffix(".json");
        var resources = test.getLevel().getServer().getResourceManager();
        try (var reader = resources.openAsReader(name)) {
            var json = JsonParser.parseReader(reader).getAsJsonObject().getAsJsonObject("result");
            var key = ResourceLocation.parse(json.get("id").getAsString());
            int count = json.has("count") ? json.get("count").getAsInt() : 1;
            var stack = new ItemStack(BuiltInRegistries.ITEM.getOptional(key).orElseThrow(), count);
            test.assertTrue(!stack.isEmpty() && count <= stack.getMaxStackSize(), "Invalid output in " + name);
            result(test, recipe.id(), stack, recipe.value().getResultItem(test.getLevel().registryAccess()));
            return stack;
        } catch (IOException error) {
            throw new UncheckedIOException("Missing active recipe file " + name, error);
        }
    }

    static void result(GameTestHelper test, ResourceLocation id, ItemStack expected, ItemStack actual) {
        if (!ItemStack.matches(expected, actual)) {
            test.fail(id + " expected " + expected + ", got " + actual);
        }
    }
}
