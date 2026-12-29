package vbpqa.interactionprofile;

import java.lang.reflect.Field;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.world.level.block.BasePressurePlateBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.ButtonBlock;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.FenceGateBlock;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.TrapDoorBlock;
import net.minecraft.world.level.block.state.properties.BlockSetType;
import net.minecraft.world.level.block.state.properties.WoodType;

/** Test-only observation of the actual descriptors retained by vanilla base classes. */
final class Descriptors {
    private static String id(SoundEvent event) {
        return event.getLocation().toString();
    }

    private static Map<String, Object> group(SoundType sounds) {
        return Map.of("volume", sounds.getVolume(), "pitch", sounds.getPitch(), "break", id(sounds.getBreakSound()),
                "hit", id(sounds.getHitSound()), "place", id(sounds.getPlaceSound()),
                "fall", id(sounds.getFallSound()), "step", id(sounds.getStepSound()));
    }

    // These private fields have no public accessors in 1.21.1. Never write them or change access in production.
    private static Object read(Block block, Class<?> owner, String name) {
        try {
            Field field = owner.getDeclaredField(name);
            if (!field.trySetAccessible()) throw new IllegalAccessException(name);
            return field.get(block);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("Cannot inspect " + owner + "." + name, e);
        }
    }

    private static Map<String, Object> describe(Block b) {
        var row = new TreeMap<String, Object>();
        BlockSetType type;
        if (b instanceof DoorBlock door) {
            type = door.type();
        } else if (b instanceof FenceGateBlock gate) {
            var wood = (WoodType) read(b, FenceGateBlock.class, "type");
            row.put("wood", wood.name());
            row.put("woodSounds", group(wood.soundType()));
            row.put("signSounds", group(wood.hangingSignSoundType()));
            row.put("gateClose", id(gate.closeSound));
            row.put("gateOpen", id(gate.openSound));
            type = wood.setType();
        } else if (b instanceof ButtonBlock) {
            row.put("ticks", read(b, ButtonBlock.class, "ticksToStayPressed"));
            type = (BlockSetType) read(b, ButtonBlock.class, "type");
        } else if (b instanceof BasePressurePlateBlock) {
            type = (BlockSetType) read(b, BasePressurePlateBlock.class, "type");
        } else if (b instanceof TrapDoorBlock) {
            type = (BlockSetType) read(b, TrapDoorBlock.class, "type");
        } else return null;
        row.put("type", type.name());
        row.put("byHand", type.canOpenByHand());
        row.put("windCharge", type.canOpenByWindCharge());
        row.put("arrows", type.canButtonBeActivatedByArrows());
        row.put("sensitivity", type.pressurePlateSensitivity().name());
        row.put("sounds", group(type.soundType()));
        row.put("doorClose", id(type.doorClose()));
        row.put("doorOpen", id(type.doorOpen()));
        row.put("trapdoorClose", id(type.trapdoorClose()));
        row.put("trapdoorOpen", id(type.trapdoorOpen()));
        row.put("plateOff", id(type.pressurePlateClickOff()));
        row.put("plateOn", id(type.pressurePlateClickOn()));
        row.put("buttonOff", id(type.buttonClickOff()));
        row.put("buttonOn", id(type.buttonClickOn()));
        return row;
    }

    static Map<String, Object> collect() {
        var result = new TreeMap<String, Object>();
        for (var key : BuiltInRegistries.BLOCK.keySet()) {
            if (!key.getNamespace().equals("vanillablocksplus")) continue;
            var row = describe(BuiltInRegistries.BLOCK.get(key));
            if (row != null) result.put(key.toString(), row);
        }
        return result;
    }

    private Descriptors() {}
}
