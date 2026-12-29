package audit;

import net.minecraft.*;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.zip.GZIPOutputStream;

/** Independent measurements directly against the published Fabric release, intermediary 1.21.1 names. */
public final class FabricSample {
    private static final class_2682 WORLD = class_2682.field_12294;
    private static final class_2338 POS = class_2338.field_10980;

    private static String shape(class_265 shape) {
        List<String> bounds = new ArrayList<>();
        for (var box : shape.method_1090()) {
            bounds.add(box.field_1323 + "," + box.field_1322 + "," + box.field_1321 + ","
                    + box.field_1320 + "," + box.field_1325 + "," + box.field_1324);
        }
        Collections.sort(bounds);
        return String.join(";", bounds);
    }

    private static <T extends Comparable<T>> String property(class_2680 state, class_2769<T> p) {
        return p.method_11899() + "=" + p.method_11901(state.method_11654(p));
    }

    private static String row(String id, class_2680 state) {
        var values = state.method_28501().stream().map(p -> property(state, p)).sorted().toList();
        var fluid = state.method_26227();
        StringJoiner out = new StringJoiner("\t");
        out.add(id).add(String.join(",", values));
        out.add(shape(state.method_26218(WORLD, POS)));  // outline
        out.add(shape(state.method_26220(WORLD, POS)));  // collision
        out.add(shape(state.method_26201(WORLD, POS)));  // occlusion
        out.add(shape(state.method_26222(WORLD, POS)));  // support
        out.add(shape(state.method_26224(WORLD, POS)));  // interaction
        out.add(shape(state.method_26202(WORLD, POS, class_3726.method_16194())));  // camera
        out.add(class_7923.field_41173.method_10221(fluid.method_15772()) + "/" + fluid.method_15761());
        out.add("" + state.method_26213());           // light emitted
        out.add("" + state.method_26193(WORLD, POS)); // light blocked
        out.add("" + state.method_26167(WORLD, POS)); // skylight
        out.add("" + state.method_26210(WORLD, POS)); // shade
        out.add("" + state.method_26212(WORLD, POS)); // conductor
        out.add("" + state.method_26216(WORLD, POS)); // solid render
        out.add("" + state.method_26229());            // random ticking
        out.add("" + state.method_26219());            // signal source
        for (class_2350 direction : class_2350.values()) {
            out.add("" + state.method_26195(WORLD, POS, direction));
            out.add("" + state.method_26203(WORLD, POS, direction));
            out.add("" + state.method_26206(WORLD, POS, direction));
            out.add("" + state.method_26187(state, direction)); // against same state
        }
        return out.toString();
    }

    public static void export() throws IOException {
        int count = 0;
        var all = new TreeMap<String, class_2248>();
        for (var block : class_7923.field_41175) {
            String id = class_7923.field_41175.method_10221(block).toString();
            if (id.startsWith("vanillablocksplus:")) all.put(id, block);
        }
        try (var out = new BufferedWriter(new OutputStreamWriter(new GZIPOutputStream(
                Files.newOutputStream(Path.of("fabric-states.tsv.gz"))), StandardCharsets.UTF_8))) {
            for (var entry : all.entrySet()) {
                var rows = new ArrayList<String>();
                for (var state : entry.getValue().method_9595().method_11662()) rows.add(row(entry.getKey(), state));
                Collections.sort(rows);
                for (String line : rows) {
                    out.write(line);
                    out.write('\n');
                    count++;
                }
            }
        }
        System.out.println("Observed " + count + " states for " + all.size() + " Fabric blocks");
    }
}
