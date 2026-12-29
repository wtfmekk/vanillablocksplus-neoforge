package audit;

import com.google.gson.GsonBuilder;
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.*;

/** Independently read the 1.21.1 intermediary fields of the published mod's block objects. */
public final class FabricSample {
    private static Object read(Object block, Class<?> owner, String name) throws ReflectiveOperationException {
        Field field = owner.getDeclaredField(name);
        if (!field.trySetAccessible()) throw new IllegalAccessException(name);
        return field.get(block);
    }

    private static String id(class_3414 sound) {
        return sound.method_14833().toString();
    }

    private static Map<String, Object> group(class_2498 type) {
        return Map.of("volume", type.method_10597(), "pitch", type.method_10599(),
                "break", id(type.method_10595()), "step", id(type.method_10594()),
                "place", id(type.method_10598()), "hit", id(type.method_10596()), "fall", id(type.method_10593()));
    }

    private static Map<String, Object> description(class_2248 b) throws ReflectiveOperationException {
        Map<String, Object> row = new TreeMap<>();
        class_8177 type;
        if (b instanceof class_2269) {
            row.put("ticks", read(b, class_2269.class, "field_40298"));
            type = (class_8177) read(b, class_2269.class, "field_42753");
        } else if (b instanceof class_2323) {
            type = (class_8177) read(b, class_2323.class, "field_42757");
        } else if (b instanceof class_2533) {
            type = (class_8177) read(b, class_2533.class, "field_42779");
        } else if (b instanceof class_2231) {
            type = (class_8177) read(b, class_2231.class, "field_42726");
        } else if (b instanceof class_2349) {
            var wood = (class_4719) read(b, class_2349.class, "field_42758");
            row.put("wood", wood.comp_1299());
            row.put("woodSounds", group(wood.comp_1301()));
            row.put("signSounds", group(wood.comp_1302()));
            row.put("gateClose", id(wood.comp_1303()));
            row.put("gateOpen", id(wood.comp_1304()));
            type = wood.comp_1300();
        } else return null;
        row.put("type", type.comp_1289());
        row.put("byHand", type.comp_1471());
        row.put("windCharge", type.comp_2112());
        row.put("arrows", type.comp_1972());
        row.put("sensitivity", type.comp_1973() == class_8177.class_2441.field_11361 ? "EVERYTHING" : "MOBS");
        row.put("sounds", group(type.comp_1290()));
        row.put("doorClose", id(type.comp_1291()));
        row.put("doorOpen", id(type.comp_1292()));
        row.put("trapdoorClose", id(type.comp_1293()));
        row.put("trapdoorOpen", id(type.comp_1294()));
        row.put("plateOff", id(type.comp_1295()));
        row.put("plateOn", id(type.comp_1296()));
        row.put("buttonOff", id(type.comp_1297()));
        row.put("buttonOn", id(type.comp_1298()));
        return row;
    }

    public static void export() throws Exception {
        var rows = new TreeMap<String, Object>();
        for (var b : class_7923.field_41175) {
            var id = class_7923.field_41175.method_10221(b);
            if (!id.toString().startsWith("vanillablocksplus:")) continue;
            var row = description(b);
            if (row != null) rows.put(id.toString(), row);
        }
        System.out.println("Descriptors from " + rows.size() + " registered Fabric blocks.");
        Files.writeString(Path.of("descriptors.json"), new GsonBuilder().disableHtmlEscaping().create().toJson(rows) + "\n");
    }
}
