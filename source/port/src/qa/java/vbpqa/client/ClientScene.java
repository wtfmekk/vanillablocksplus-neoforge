package vbpqa.client;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.BiomeColors;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.BlockAndTintGetter;
import net.minecraft.world.level.ColorResolver;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.Biomes;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.lighting.LevelLightEngine;
import net.minecraft.world.level.material.FluidState;
import net.neoforged.neoforge.client.CreativeModeTabSearchRegistry;

import static vbpqa.client.ClientSample.NS;

/** Observes live client UI and loaded blocks. Explicit, separately labelled fixtures cover controlled comparisons. */
final class ClientScene {
    private ClientScene() {}

    private record Fixture(ClientLevel level, Biome biome, BlockState first, BlockState second)
            implements BlockAndTintGetter {
        @Override public int getBlockTint(BlockPos pos, ColorResolver resolver) {
            return resolver.getColor(biome, pos.getX(), pos.getZ());
        }
        @Override public float getShade(Direction dir, boolean shade) { return level.getShade(dir, shade); }
        @Override public LevelLightEngine getLightEngine() { return level.getLightEngine(); }
        @Override public int getHeight() { return level.getHeight(); }
        @Override public int getMinBuildHeight() { return level.getMinBuildHeight(); }
        @Override public BlockEntity getBlockEntity(BlockPos pos) { return null; }
        @Override public BlockState getBlockState(BlockPos pos) {
            if (pos.equals(BlockPos.ZERO)) return first;
            if (pos.equals(BlockPos.ZERO.east())) return second;
            return Blocks.AIR.defaultBlockState();
        }
        @Override public FluidState getFluidState(BlockPos pos) { return getBlockState(pos).getFluidState(); }
    }

    static Map<String, Object> biomes(Minecraft mc) {
        var center = mc.player.blockPosition();
        var result = new TreeMap<String, Object>();
        // Resolve four real registry biomes against the loaded client's grass and foliage colour maps.
        var registry = mc.level.registryAccess().registryOrThrow(Registries.BIOME);
        for (var key : List.of(Biomes.PLAINS, Biomes.SWAMP, Biomes.BADLANDS, Biomes.JUNGLE)) {
            var biome = registry.getOrThrow(key);
            var air = Blocks.AIR.defaultBlockState();
            var fixture = new Fixture(mc.level, biome, air, air);
            result.put("registry/" + key.location(), colors(mc, fixture, center,
                    biome.getGrassColor(center.getX(), center.getZ()), biome.getFoliageColor()));
        }
        // The level's own block tint cache includes the player's biome blending option.
        for (int r = 0; r <= 10; r++) {
            for (int x = -r; x <= r; x++) {
                for (int z = -r; z <= r; z++) {
                    if (Math.max(Math.abs(x), Math.abs(z)) != r) continue;
                    BlockPos pos = center.offset(x * 16, 0, z * 16);
                    if (mc.level.getChunkSource().getChunkNow(pos.getX() >> 4, pos.getZ() >> 4) == null) continue;
                    var name = "loaded/" + mc.level.getBiome(pos).unwrapKey().orElseThrow().location();
                    if (!result.containsKey(name)) {
                        result.put(name, colors(mc, mc.level, pos, BiomeColors.getAverageGrassColor(mc.level, pos),
                                BiomeColors.getAverageFoliageColor(mc.level, pos)));
                    }
                }
            }
        }
        return result;
    }

    private static Map<String, Object> colors(Minecraft mc, BlockAndTintGetter view, BlockPos pos,
                                               int grass, int foliage) {
        Map<String, Integer> tints = new TreeMap<>();
        for (var id : BuiltInRegistries.BLOCK.keySet()) {
            if (!NS.equals(id.getNamespace())) continue;
            BlockState state = BuiltInRegistries.BLOCK.get(id).defaultBlockState();
            int color = mc.getBlockColors().getColor(state, view, pos, 0);
            if (color != -1) tints.put(id.toString(), color);
        }
        return Map.of("grass", grass, "foliage", foliage, "tints", tints, "position", coords(pos));
    }

    private static BlockState state(String path) {
        return BuiltInRegistries.BLOCK.getOptional(ResourceLocation.fromNamespaceAndPath(NS, path))
                .orElseThrow().defaultBlockState();
    }

    static Map<String, Boolean> adjacency(Minecraft mc) {
        var results = new TreeMap<String, Boolean>();
        BlockState slab = state("red_stained_glass_slab");
        var adjacent = Map.of("same", slab, "different", state("blue_stained_glass_slab"),
                "top", slab.setValue(BlockStateProperties.SLAB_TYPE, SlabType.TOP),
                "wet", slab.setValue(BlockStateProperties.WATERLOGGED, true),
                "stairs", state("red_stained_glass_stairs"), "air", Blocks.AIR.defaultBlockState(),
                "door", state("red_stained_glass_door"), "vanilla", Blocks.GLASS.defaultBlockState());
        var biome = mc.level.getBiome(mc.player.blockPosition()).value();
        adjacent.forEach((name, other) -> {
            var pair = new Fixture(mc.level, biome, slab, other);
            var left = BlockPos.ZERO;
            var right = left.east();
            results.put("slabTo/" + name, Block.shouldRenderFace(slab, pair, left, Direction.EAST, right));
            results.put(name + "/toSlab", Block.shouldRenderFace(other, pair, right, Direction.WEST, left));
        });
        return results;
    }

    private static List<Integer> coords(BlockPos pos) {
        return List.of(pos.getX(), pos.getY(), pos.getZ());
    }

    static List<Map<String, Object>> nearby(Minecraft mc) {
        List<Map<String, Object>> result = new ArrayList<>();
        BlockPos pos = mc.player.blockPosition();
        for (BlockPos target : BlockPos.betweenClosed(pos.offset(-16, -8, -16), pos.offset(16, 8, 16))) {
            BlockState state = mc.level.getBlockState(target);
            ResourceLocation id = BuiltInRegistries.BLOCK.getKey(state.getBlock());
            if (!NS.equals(id.getNamespace())) continue;
            result.add(Map.of("id", id.toString(), "position", coords(target), "state", state.toString(),
                    "biome", mc.level.getBiome(target).unwrapKey().orElseThrow().location().toString(),
                    "tint", mc.getBlockColors().getColor(state, mc.level, target, 0)));
        }
        return result;
    }

    private static List<String> ids(Iterable<ItemStack> stacks) {
        List<String> result = new ArrayList<>();
        for (ItemStack stack : stacks) {
            ResourceLocation id = BuiltInRegistries.ITEM.getKey(stack.getItem());
            if (NS.equals(id.getNamespace())) result.add(id.toString());
        }
        return result;
    }

    static Map<String, Object> creative(Minecraft mc) {
        Map<String, Object> result = new LinkedHashMap<>();
        var tabs = BuiltInRegistries.CREATIVE_MODE_TAB;
        var tab = tabs.getOptional(ResourceLocation.fromNamespaceAndPath(NS, "vbp")).orElseThrow();
        result.put("title", tab.getDisplayName().getString());
        result.put("icon", BuiltInRegistries.ITEM.getKey(tab.getIconItem().getItem()).toString());
        result.put("vbp", ids(tab.getDisplayItems()));
        result.put("vbpSearch", ids(tab.getSearchTabDisplayItems()));
        for (var key : List.of(CreativeModeTabs.BUILDING_BLOCKS, CreativeModeTabs.INGREDIENTS)) {
            result.put(key.location().getPath(), ids(tabs.getOrThrow(key).getDisplayItems()));
        }
        var search = CreativeModeTabs.searchTab();
        result.put("searchTab", ids(search.getDisplayItems()));
        var names = mc.player.connection.searchTrees().creativeNameSearch(CreativeModeTabSearchRegistry.getNameSearchKey(search));
        result.put("namespaceSearch", ids(names.search(NS + ":")));
        result.put("singleSearch", ids(names.search(NS + ":oak_leaves_stairs")));
        result.put("screenOpen", mc.screen instanceof CreativeModeInventoryScreen);
        if (mc.screen instanceof CreativeModeInventoryScreen screen) {
            result.put("pageContainsVbp", screen.getCurrentPage().getVisibleTabs().contains(tab));
            result.put("visibleItems", ids(screen.getMenu().items));
            result.put("visibleSlots", ids(screen.getMenu().slots.stream().limit(45).map(slot -> slot.getItem()).toList()));
        }
        return result;
    }
}
