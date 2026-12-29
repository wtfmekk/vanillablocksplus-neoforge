package audit;

import com.google.gson.GsonBuilder;
import net.minecraft.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.*;

/** Observe the real 2.1.0 release on a clean Fabric registry. No native port classes are available here. */
public final class FabricSample {
    private static final String NS = "vanillablocksplus:";
    private static final List<String> SHAPES = List.of(
            "button", "door", "fence", "fence_gate", "pressure_plate", "slab", "stairs", "trapdoor", "wall");
    private static final List<String> VANILLA = List.of("air", "stone", "oak_stairs", "glass", "blue_stained_glass",
            "ice", "tinted_glass");
    private static final class_2682 EMPTY = class_2682.field_12294;
    private static final class_2338 POS = class_2338.field_10980;
    private static final Map<String, class_2248> BLOCKS = new TreeMap<>();

    private static <T extends Comparable<T>> String value(class_2680 state, class_2769<T> property) {
        return property.method_11901(state.method_11654(property));
    }

    private static String key(class_2680 state) {
        Map<String, String> values = new TreeMap<>();
        for (class_2769<?> property : state.method_28501()) {
            values.put(property.method_11899(), value(state, property));
        }
        return values.toString();
    }

    private static List<class_2680> states(String name) {
        Map<String, class_2680> sorted = new TreeMap<>();
        for (class_2680 state : BLOCKS.get(NS + name).method_9595().method_11662()) {
            if (sorted.put(key(state), state) != null) throw new AssertionError(name);
        }
        return List.copyOf(sorted.values());
    }

    private static Map<String, Object> culling() throws Exception {
        List<class_2680> targets = new ArrayList<>();
        for (String color : List.of("white", "red")) {
            for (String shape : SHAPES) targets.addAll(states(color + "_stained_glass_" + shape));
        }
        for (String item : VANILLA) targets.add(BLOCKS.get("minecraft:" + item).method_9564());
        List<class_2350> sides = Arrays.stream(class_2350.values()).sorted(Comparator.comparing(class_2350::method_10151)).toList();
        Map<String, Object> output = new TreeMap<>();
        for (String shape : SHAPES) {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            int count = 0;
            int hidden = 0;
            int crashes = 0;
            for (class_2680 state : states("white_stained_glass_" + shape)) {
                for (class_2680 target : targets) {
                    for (class_2350 side : sides) {
                        boolean skip;
                        try {
                            skip = state.method_26187(target, side);
                        } catch (IllegalStateException ex) {
                            String targetClass = target.method_26204().getClass().getSimpleName();
                            String direction = side.method_10151();
                            boolean doorSource = shape.equals("door") && targetClass.equals("GlassSlabBlock")
                                    && key(target).contains("type=double");
                            boolean slabSource = shape.equals("slab") && targetClass.equals("GlassDoorBlock");
                            String turn = doorSource ? "Y-rotated" : "CCW";
                            if (!(doorSource || slabSource) || !(direction.equals("up") || direction.equals("down"))
                                    || !ex.getMessage().equals("Unable to get " + turn + " facing of " + direction)) throw ex;
                            // A vertical face has no Y-rotated facing. Keep the face visible in the port.
                            crashes++;
                            skip = false;
                        }
                        digest.update((byte) (skip ? 1 : 0));
                        if (skip) hidden++;
                        count++;
                    }
                }
            }
            output.put(shape, Map.of("sha256", HexFormat.of().formatHex(digest.digest()),
                    "decisions", count, "hidden", hidden, "vertical_exceptions", crashes));
        }
        return output;
    }

    public static void export() throws Exception {
        for (class_2248 block : class_7923.field_41175) {
            BLOCKS.put(class_7923.field_41175.method_10221(block).toString(), block);
        }
        int glass = 0;
        int signals = 0;
        int ores = 0;
        Map<String, Integer> randomTicks = new TreeMap<>();
        for (String shape : SHAPES) {
            for (String material : List.of("redstone_ore", "deepslate_redstone_ore")) {
                String name = material + "_" + shape;
                for (class_2680 state : states(name)) {
                    boolean lit = key(state).contains("lit=true");
                    if ((shape.equals("wall") == key(state).contains("lit=")) ||
                            state.method_26213() != (lit ? 9 : 0) || state.method_26229() != (lit || shape.equals("wall"))) {
                        throw new AssertionError(name + key(state) + " luminance=" + state.method_26213());
                    }
                    String bucket = shape + (lit ? "_lit" : "_dark") + (state.method_26229() ? "_ticks" : "_idle");
                    randomTicks.merge(bucket, 1, Integer::sum);
                    ores++;
                }
            }
            for (class_2680 state : states("redstone_" + shape)) {
                for (class_2350 side : class_2350.values()) {
                    if (!state.method_26219() || state.method_26195(EMPTY, POS, side) != 15 ||
                            state.method_26203(EMPTY, POS, side) != 15) throw new AssertionError("signal " + shape);
                    signals++;
                }
            }
            for (String id : BLOCKS.keySet()) {
                if (id.startsWith(NS) && id.endsWith("_stained_glass_" + shape)) {
                    for (class_2680 state : states(id.substring(NS.length()))) {
                        if (!state.method_26167(EMPTY, POS) || state.method_26210(EMPTY, POS) != 1.0F ||
                                !state.method_26202(EMPTY, POS, class_3726.method_16194()).method_1110()) {
                            throw new AssertionError(id + key(state));
                        }
                        glass++;
                    }
                }
            }
        }
        Map<String, Object> output = Map.of("glass_states", glass, "signals", signals,
                "ore_states_including_plain_walls", ores, "ore_tick_buckets", randomTicks, "culling", culling());
        Files.writeString(Path.of("interaction-raw.json"), new GsonBuilder().setPrettyPrinting().create().toJson(output));
    }
}
