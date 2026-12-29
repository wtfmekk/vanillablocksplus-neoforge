package audit;

import com.google.gson.GsonBuilder;
import net.fabricmc.fabric.api.registry.FlammableBlockRegistry;
import net.fabricmc.fabric.api.registry.FuelRegistry;
import net.minecraft.*;

import java.io.IOException;
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/**
 * Isolated observer for the actual 2.1.0 production JAR. Its intermediary names
 * match the release's Minecraft version, independently of the native port.
 * No port files, source oracle, world or game client are read here.
 */
public final class FabricSample {
    private static final String NS = "vanillablocksplus:";
    private static final class_7922<class_2248> BLOCKS = class_7923.field_41175;
    private static final class_7922<class_1792> ITEMS = class_7923.field_41178;

    private static String blockId(class_2248 block) {
        return Objects.requireNonNull(BLOCKS.method_10221(block)).toString();
    }

    private static String itemId(class_1792 item) {
        return Objects.requireNonNull(ITEMS.method_10221(item)).toString();
    }

    private static String soundId(class_3414 event) {
        return event.method_14833().toString();
    }

    private static Map<String, Object> settings(class_2248 block, class_2680 state) {
        class_2498 sound = state.method_26231();
        Map<String, Object> result = new TreeMap<>();
        result.put("hardness", block.method_36555());
        result.put("resistance", block.method_9520());
        result.put("friction", block.method_9499());
        result.put("speed", block.method_23349());
        result.put("jump", block.method_23350());
        result.put("dynamic", block.method_9543());
        result.put("light", state.method_26213());
        result.put("randomTick", state.method_26229());
        result.put("occlude", state.method_26225());
        result.put("tool", state.method_29291());
        result.put("ignites", state.method_50011());
        result.put("replaceable", state.method_45474());
        result.put("solid", state.method_51367());
        result.put("instrument", state.method_51364().method_15434());
        result.put("pushReaction", state.method_26223().name());
        result.put("mapColor", state.method_26205(class_2682.field_12294, class_2338.field_10980).field_16021);
        Map<String, Object> sounds = new TreeMap<>();
        sounds.put("volume", sound.method_10597());
        sounds.put("pitch", sound.method_10599());
        sounds.put("break", soundId(sound.method_10595()));
        sounds.put("step", soundId(sound.method_10594()));
        sounds.put("place", soundId(sound.method_10598()));
        sounds.put("hit", soundId(sound.method_10596()));
        sounds.put("fall", soundId(sound.method_10593()));
        result.put("sound", sounds);
        return result;
    }

    private static <T extends Comparable<T>> void collectProperty(class_2680 state, class_2769<T> property,
            Map<String, String> defaults, Map<String, List<String>> properties) {
        String name = property.method_11899();
        defaults.put(name, property.method_11901(state.method_11654(property)));
        properties.put(name, property.method_11898().stream().map(property::method_11901).sorted().toList());
    }

    private static Map<String, Object> sample(class_2248 block) {
        class_1792 item = block.method_8389();
        if (!(item instanceof class_1747 blockItem) || blockItem.method_7711() != block)
            throw new IllegalStateException("Invalid block item for " + blockId(block));
        class_2680 state = block.method_9564();
        Map<String, List<String>> properties = new TreeMap<>();
        Map<String, String> defaults = new TreeMap<>();
        for (class_2769<?> property : state.method_28501()) collectProperty(state, property, defaults, properties);
        Map<String, Object> result = new TreeMap<>();
        result.put("item", itemId(item));
        result.put("family", block.getClass().getSimpleName());
        result.put("properties", properties);
        result.put("defaults", defaults);
        result.put("settings", settings(block, state));
        return result;
    }

    private static Map<String, Object> creative() {
        // Rebuild the real display lists using the vanilla feature set and built-in registry lookup.
        var context = new class_1761.class_8128(class_7701.field_40183, false, class_7887.method_46817());
        Map<String, Object> result = new TreeMap<>();
        for (class_1761 group : class_7923.field_44687) {
            String id = Objects.requireNonNull(class_7923.field_44687.method_10221(group)).toString();
            if (!Set.of(NS + "vbp", "minecraft:ingredients", "minecraft:building_blocks").contains(id)) continue;
            group.method_47306(context);
            List<String> contents = group.method_47313().stream().map(stack -> itemId(stack.method_7909())).toList();
            if (id.equals(NS + "vbp")) {
                result.put("vbp", contents);
            } else {
                Map<String, String> additions = new TreeMap<>();
                for (int i = 0; i < contents.size(); i++) {
                    String item = contents.get(i);
                    if (item.startsWith(NS)) {
                        String previous = additions.put(item, i == 0 ? "<first>" : contents.get(i - 1));
                        if (previous != null) throw new IllegalStateException("Duplicate creative entry " + item);
                    }
                }
                result.put(id.substring("minecraft:".length()), additions);
            }
        }
        if (result.size() != 3) throw new IllegalStateException("Missing tab, found " + result.keySet());
        return result;
    }

    public static void export() throws ReflectiveOperationException, IOException {
        Map<String, Object> blocks = new TreeMap<>(), mappings = new TreeMap<>();
        List<String> items = new ArrayList<>();
        Map<String, String> stripping = new TreeMap<>(), oxidation = new TreeMap<>(), waxing = new TreeMap<>();
        Map<String, List<Integer>> flammability = new TreeMap<>();
        Map<String, Integer> fuel = new TreeMap<>();
        Field axe = class_1743.class.getDeclaredField("field_7898");
        axe.setAccessible(true);
        Map<?, ?> stripped = (Map<?, ?>) axe.get(null);
        FlammableBlockRegistry fire = FlammableBlockRegistry.getDefaultInstance();
        int stateCount = 0, waterlogged = 0, ticking = 0;
        for (class_2248 block : BLOCKS) {
            String key = blockId(block);
            if (!key.startsWith(NS)) continue;
            for (class_2680 state : block.method_9595().method_11662()) {
                stateCount++;
                if (state.method_26229()) ticking++;
                if (state.method_28498(class_2741.field_12508) && state.method_11654(class_2741.field_12508)) {
                    var fluid = state.method_26227();
                    if (fluid.method_15772() != class_3612.field_15910 || fluid.method_15761() != 8)
                        throw new IllegalStateException("Invalid fluid cache for " + state);
                    waterlogged++;
                }
            }
            blocks.put(key, sample(block));
            if (stripped.get(block) instanceof class_2248 next) stripping.put(key, blockId(next));
            class_5955.method_34737(block).ifPresent(next -> oxidation.put(key, blockId(next)));
            class_5953.method_34720(block.method_9564()).ifPresent(next -> waxing.put(key, blockId(next.method_26204())));
            FlammableBlockRegistry.Entry entry = fire.get(block);
            if (entry != null && (entry.getSpreadChance() != 0 || entry.getBurnChance() != 0))
                flammability.put(key, List.of(entry.getSpreadChance(), entry.getBurnChance()));
        }
        System.out.printf("Fabric cache validation: %,d states, %,d waterlogged, %,d randomly ticking.%n",
                stateCount, waterlogged, ticking);
        if (ticking == 0 || waterlogged == 0) throw new IllegalStateException("No initialized states");
        for (class_1792 item : ITEMS) {
            String key = itemId(item);
            if (!key.startsWith(NS)) continue;
            items.add(key);
            Integer ticks = FuelRegistry.INSTANCE.get(item);
            if (ticks != null && ticks != 0) fuel.put(key, ticks);
        }
        Collections.sort(items);
        System.out.println("Fabric reference bootstrap found " + blocks.size() + " blocks, " + items.size() + " items.");
        mappings.put("stripping", stripping);
        mappings.put("oxidation", oxidation);
        mappings.put("waxing", waxing);
        mappings.put("flammability", flammability);
        mappings.put("fuel", fuel);
        Map<String, Object> data = new TreeMap<>();
        data.put("blocks", blocks);
        data.put("items", items);
        data.put("mappings", mappings);
        data.put("creative", creative());
        Files.writeString(Path.of("fabric-raw.json"), new GsonBuilder().disableHtmlEscaping().create().toJson(data) + "\n");
        System.out.println("Fabric observer export complete.");
    }
}
