package vbpqa.integration;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.item.AxeItem;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.HoneycombItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.level.EmptyBlockGetter;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.WeatheringCopper;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;

/** Measurements taken from the installed mod and the active registries. No source manifests are loaded here. */
record RuntimeManifest(
        Map<String, Entry> blocks, List<String> items, Map<String, String> reverseBlockItems,
        Map<String, Object> mappings, Map<String, Object> creative, Map<String, Object> creativeSearch) {
    static final String NAMESPACE = "vanillablocksplus";

    record Entry(String family, String item, Map<String, List<String>> properties,
                 Map<String, String> defaults, Map<String, Object> settings) {}

    static boolean inScope(ResourceLocation key) {
        return key.getNamespace().equals(NAMESPACE);
    }

    static RuntimeManifest collect(MinecraftServer server) {
        var blocks = new TreeMap<String, Entry>();
        var reverse = new TreeMap<String, String>();
        var stripping = new TreeMap<String, String>();
        var oxidation = new TreeMap<String, String>();
        var waxing = new TreeMap<String, String>();
        var flammability = new TreeMap<String, List<Integer>>();
        var fuel = new TreeMap<String, Integer>();
        for (var id : BuiltInRegistries.BLOCK.keySet()) {
            if (!inScope(id)) continue;
            String key = id.toString();
            var block = BuiltInRegistries.BLOCK.get(id);
            var state = block.defaultBlockState();
            var properties = new TreeMap<String, List<String>>();
            var defaults = new TreeMap<String, String>();
            for (var property : state.getProperties()) describe(property, state, properties, defaults);
            blocks.put(key, new Entry(block.getClass().getSimpleName(), BuiltInRegistries.ITEM.getKey(block.asItem()).toString(),
                    properties, defaults, settings(block, state)));

            var stripped = AxeItem.getAxeStrippingState(state);
            if (stripped != null) stripping.put(key, blockId(stripped.getBlock()));
            WeatheringCopper.getNext(block).ifPresent(next -> oxidation.put(key, blockId(next)));
            HoneycombItem.getWaxed(state).ifPresent(waxed -> waxing.put(key, blockId(waxed.getBlock())));
            int speed = state.getFireSpreadSpeed(server.overworld(), BlockPos.ZERO, Direction.UP);
            int chance = state.getFlammability(server.overworld(), BlockPos.ZERO, Direction.UP);
            if (speed != 0 || chance != 0) flammability.put(key, List.of(speed, chance));
        }
        var items = BuiltInRegistries.ITEM.keySet().stream().filter(RuntimeManifest::inScope)
                .map(ResourceLocation::toString).sorted().toList();
        for (String key : items) {
            var item = BuiltInRegistries.ITEM.get(ResourceLocation.parse(key));
            if (item instanceof BlockItem blockItem) reverse.put(key, blockId(blockItem.getBlock()));
            int ticks = new ItemStack(item).getBurnTime(RecipeType.SMELTING);
            if (ticks != 0) fuel.put(key, ticks);
        }
        var mappings = new TreeMap<String, Object>();
        mappings.put("stripping", stripping);
        mappings.put("oxidation", oxidation);
        mappings.put("waxing", waxing);
        mappings.put("flammability", flammability);
        mappings.put("fuel", fuel);

        var parent = new TreeMap<String, Object>();
        var search = new TreeMap<String, Object>();
        var params = new CreativeModeTab.ItemDisplayParameters(server.getWorldData().enabledFeatures(), false, server.registryAccess());
        var tabs = BuiltInRegistries.CREATIVE_MODE_TAB;
        var vbp = tabs.getOptional(ResourceLocation.fromNamespaceAndPath(NAMESPACE, "vbp")).orElseThrow();
        vbp.buildContents(params);
        parent.put("vbp", ids(vbp.getDisplayItems()));
        search.put("vbp", ids(vbp.getSearchTabDisplayItems()));
        for (var tabKey : List.of(CreativeModeTabs.INGREDIENTS, CreativeModeTabs.BUILDING_BLOCKS)) {
            var tab = tabs.getOrThrow(tabKey);
            tab.buildContents(params);
            parent.put(tabKey.location().getPath(), predecessors(tab.getDisplayItems()));
            search.put(tabKey.location().getPath(), predecessors(tab.getSearchTabDisplayItems()));
        }
        return new RuntimeManifest(blocks, items, reverse, mappings, parent, search);
    }

    private static String blockId(Block block) {
        return BuiltInRegistries.BLOCK.getKey(block).toString();
    }

    private static <T extends Comparable<T>> void describe(Property<T> property, BlockState state,
            Map<String, List<String>> properties, Map<String, String> defaults) {
        properties.put(property.getName(), property.getPossibleValues().stream().map(property::getName).sorted().toList());
        defaults.put(property.getName(), property.getName(state.getValue(property)));
    }

    private static List<String> ids(Iterable<ItemStack> items) {
        var result = new ArrayList<String>();
        for (var stack : items) result.add(BuiltInRegistries.ITEM.getKey(stack.getItem()).toString());
        return result;
    }

    private static Map<String, String> predecessors(Iterable<ItemStack> items) {
        var result = new TreeMap<String, String>();
        var previous = "";
        for (var stack : items) {
            var id = BuiltInRegistries.ITEM.getKey(stack.getItem());
            if (inScope(id) && result.put(id.toString(), previous) != null) {
                throw new IllegalStateException("Duplicate tab entry " + id);
            }
            previous = id.toString();
        }
        return result;
    }

    // These parameterless default-state accessors match the Fabric observer's exact probes.
    @SuppressWarnings("deprecation")
    private static Map<String, Object> settings(Block b, BlockState s) {
        var settings = new TreeMap<String, Object>();
        settings.put("hardness", b.defaultDestroyTime());
        settings.put("resistance", b.getExplosionResistance());
        settings.put("friction", b.getFriction());
        settings.put("speed", b.getSpeedFactor());
        settings.put("jump", b.getJumpFactor());
        settings.put("dynamic", b.hasDynamicShape());
        settings.put("light", s.getLightEmission());
        settings.put("randomTick", s.isRandomlyTicking());
        settings.put("occlude", s.canOcclude());
        settings.put("tool", s.requiresCorrectToolForDrops());
        settings.put("ignites", s.ignitedByLava());
        settings.put("replaceable", s.canBeReplaced());
        settings.put("solid", s.isSolid());
        settings.put("instrument", s.instrument().getSerializedName());
        settings.put("pushReaction", s.getPistonPushReaction().name());
        settings.put("mapColor", s.getMapColor(EmptyBlockGetter.INSTANCE, BlockPos.ZERO).id);
        var type = s.getSoundType();
        var sound = new TreeMap<String, Object>();
        sound.put("volume", type.getVolume());
        sound.put("pitch", type.getPitch());
        sound.put("break", type.getBreakSound().getLocation().toString());
        sound.put("step", type.getStepSound().getLocation().toString());
        sound.put("place", type.getPlaceSound().getLocation().toString());
        sound.put("hit", type.getHitSound().getLocation().toString());
        sound.put("fall", type.getFallSound().getLocation().toString());
        settings.put("sound", sound);
        return settings;
    }
}
