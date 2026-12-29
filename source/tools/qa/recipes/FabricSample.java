package audit;

import com.google.gson.GsonBuilder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import net.minecraft.*;

/** Loads data packs in memory, without opening a world or starting a Minecraft server. */
public final class FabricSample {
    private static class_1799 select(class_1856 ingredient, int index) {
        var options = ingredient.method_8105();
        return options.length == 0 ? class_1799.field_8037 : options[index % options.length];
    }

    private static <I extends class_9695, T extends class_1860<I>> List<String> match(
            class_1863 manager, class_3956<T> type, I input, List<class_8786<T>> recipes) {
        // All recipes applicable to these inputs are independent of a level instance.
        var first = manager.method_8132(type, input, null).orElseThrow().comp_1932().toString();
        var ids = new ArrayList<String>();
        for (var test : recipes) {
            if (test.comp_1933().method_8115(input, null)) ids.add(test.comp_1932().toString());
        }
        if (!ids.getFirst().equals(first)) throw new IllegalStateException(first + " vs. " + ids);
        return ids;
    }

    private static Map<String, List<String>> measure(class_1863 manager) {
        var crafting = manager.method_30027(class_3956.field_17545);
        var smelting = manager.method_30027(class_3956.field_17546);
        var blasting = manager.method_30027(class_3956.field_17547);
        var rows = new TreeMap<String, List<String>>();
        int count = 0;
        for (var holder : manager.method_8126()) {
            String key = holder.comp_1932().toString();
            if (!key.startsWith("vanillablocksplus:")) continue;
            ++count;
            var recipe = holder.comp_1933();
            var slots = recipe.method_8117();
            int variants = slots.stream().mapToInt(x -> x.method_8105().length).max().orElseThrow();
            for (int i = 0; i < variants; i++) {
                int n = i;
                var items = slots.stream().map(x -> select(x, n)).toList();
                List<String> matches;
                if (recipe instanceof class_3955) {
                    int width = recipe instanceof class_1869 r ? r.method_8150() : items.size();
                    int height = recipe instanceof class_1869 r ? r.method_8158() : 1;
                    matches = match(manager, class_3956.field_17545, class_9694.method_59986(width, height, items), crafting);
                } else if (recipe.method_17716() == class_3956.field_17546) {
                    matches = match(manager, class_3956.field_17546, new class_9696(items.getFirst()), smelting);
                } else if (recipe.method_17716() == class_3956.field_17547) {
                    matches = match(manager, class_3956.field_17547, new class_9696(items.getFirst()), blasting);
                } else throw new IllegalStateException("Unsupported " + key);
                if (!matches.contains(key)) throw new IllegalStateException("Does not match " + key);
                rows.put(key + "#" + i, matches);
            }
        }
        System.out.println("Inspected " + count + " mod recipes with " + rows.size() + " alternative inputs.");
        if (count != 3381 || rows.size() != 7797) throw new IllegalStateException("Unexpected pack contents");
        return rows;
    }

    public static void export() throws Exception {
        var repo = class_3286.method_45286(Files.createTempDirectory(Path.of("."), "empty-data-"), new class_8580(path -> false));
        var packs = new class_7237.class_7238(repo, class_7712.field_40260, false, true);
        var config = new class_7237.class_6906(packs, class_2170.class_5364.field_25420, 2);
        var rows = class_7237.method_42098(config,
                context -> new class_7237.class_7661<>(Boolean.TRUE, context.comp_990()),
                (manager, data, registries, ignored) -> {
                    try (manager) {
                        System.out.println("Selected Fabric data packs " + repo.method_29210());
                        return measure(data.method_29471());
                    }
                }, Runnable::run, Runnable::run).join();
        Files.writeString(Path.of("selection.json"), new GsonBuilder().disableHtmlEscaping().create().toJson(rows) + "\n");
    }
}
