package vbpqa.client;

import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.texture.MissingTextureAtlasSprite;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.BakedModel;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.RandomSource;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.FoliageColor;
import net.minecraft.world.level.block.WallBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.WallSide;
import net.neoforged.neoforge.client.model.data.ModelData;
import net.neoforged.neoforge.registries.datamaps.builtin.NeoForgeDataMaps;

/** Use the live model, particle and quad sprites, including every multipart and waterlogged combination. */
final class ClientSample {
    static final String NS = "vanillablocksplus";
    private static final Direction[] SIDES = Arrays.copyOf(Direction.values(), 7); // includes null for unculled faces
    private final Minecraft mc;
    private final BakedModel fallback;
    private final RandomSource random = RandomSource.create(42L);
    private final Iterator<ResourceLocation> blocks = keys(BuiltInRegistries.BLOCK.keySet());
    private final Iterator<ResourceLocation> items = keys(BuiltInRegistries.ITEM.keySet());
    private final Map<String, Counts> blockModels = new TreeMap<>(), itemModels = new TreeMap<>();
    private final Map<String, Integer> fallbackColors = new TreeMap<>(), itemColors = new TreeMap<>();
    private final Set<String> missingModels = new TreeSet<>(), missingParticles = new TreeSet<>(),
            missingSprites = new TreeSet<>(), emptyGeometry = new TreeSet<>(), untranslated = new TreeSet<>(),
            inconsistentColors = new TreeSet<>();
    private int states;
    private int waterlogged;
    private int doors;
    private int blankWalls;

    ClientSample(Minecraft mc) {
        this.mc = mc;
        this.fallback = mc.getModelManager().getMissingModel();
    }

    private static Iterator<ResourceLocation> keys(Set<ResourceLocation> ids) {
        return ids.stream().filter(id -> NS.equals(id.getNamespace())).sorted().iterator();
    }

    private static final class Counts {
        int variants;
        int quads;
        int tintedQuads;
        final Map<String, Integer> layers = new TreeMap<>();
        final Set<String> sprites = new TreeSet<>();
    }

    // Keep expensive model traversal bounded per tick and on Minecraft's client thread.
    boolean step() {
        long end = System.nanoTime() + 15_000_000L;
        do {
            if (blocks.hasNext()) block(blocks.next());
            else if (items.hasNext()) item(items.next());
            else return true;
        } while (System.nanoTime() < end);
        return false;
    }

    private void block(ResourceLocation id) {
        var block = BuiltInRegistries.BLOCK.get(id);
        var counts = new Counts();
        blockModels.put(id.toString(), counts);
        int color = mc.getBlockColors().getColor(block.defaultBlockState(), null, null, 0);
        if (color != -1) fallbackColors.put(id.toString(), color);
        for (BlockState state : block.getStateDefinition().getPossibleStates()) {
            states++;
            counts.variants++;
            if (state.hasProperty(BlockStateProperties.WATERLOGGED) && state.getValue(BlockStateProperties.WATERLOGGED))
                waterlogged++;
            if (state.hasProperty(BlockStateProperties.DOUBLE_BLOCK_HALF)) doors++;
            if (mc.getBlockColors().getColor(state, null, null, 1) != color) inconsistentColors.add(state.toString());
            var model = mc.getBlockRenderer().getBlockModel(state);
            random.setSeed(42L);
            var layers = model.getRenderTypes(state, random, ModelData.EMPTY);
            int before = counts.quads;
            if (layers.isEmpty()) {
                counts.layers.merge("empty", 1, Integer::sum);
                inspect(counts, model, state, null, id);
            } else {
                for (RenderType type : layers) {
                    counts.layers.merge(layer(type), 1, Integer::sum);
                    inspect(counts, model, state, type, id);
                }
            }
            if (counts.quads == before) {
                if (layers.isEmpty() && blankWall(state)) blankWalls++;
                else emptyGeometry.add(state.toString());
            }
        }
    }

    // A wall with no post and no side connections selects no part in the source JSON.
    private static boolean blankWall(BlockState state) {
        return state.getBlock() instanceof WallBlock && !state.getValue(WallBlock.UP)
                && state.getValue(WallBlock.EAST_WALL) == WallSide.NONE
                && state.getValue(WallBlock.WEST_WALL) == WallSide.NONE
                && state.getValue(WallBlock.NORTH_WALL) == WallSide.NONE
                && state.getValue(WallBlock.SOUTH_WALL) == WallSide.NONE;
    }

    private void item(ResourceLocation id) {
        var stack = new ItemStack(BuiltInRegistries.ITEM.get(id));
        var counts = new Counts();
        itemModels.put(id.toString(), counts);
        int color = mc.getItemColors().getColor(stack, 0);
        if (color != -1) itemColors.put(id.toString(), color);
        if (mc.getItemColors().getColor(stack, 1) != color) inconsistentColors.add(id.toString());
        if (stack.getHoverName().getString().equals(stack.getDescriptionId())) untranslated.add(id.toString());
        var model = mc.getItemRenderer().getModel(stack, mc.level, mc.player, 0);
        if (model == fallback) missingModels.add(id.toString());
        for (BakedModel pass : model.getRenderPasses(stack, true)) {
            counts.variants++;
            for (RenderType type : pass.getRenderTypes(stack, true)) {
                counts.layers.merge(layer(type), 1, Integer::sum);
            }
            inspect(counts, pass, null, null, id);
        }
        if (counts.quads == 0) emptyGeometry.add(id.toString());
    }

    private static String layer(RenderType type) {
        if (type == RenderType.cutout()) return "cutout";
        if (type == RenderType.solid()) return "solid";
        if (type == RenderType.translucent()) return "translucent";
        if (type == Sheets.cutoutBlockSheet()) return "cutoutItem";
        if (type == Sheets.translucentCullBlockSheet() || type == Sheets.translucentItemSheet()) return "translucentItem";
        return type.toString();
    }

    private static boolean missing(TextureAtlasSprite sprite) {
        return sprite == null || sprite.contents().name().equals(MissingTextureAtlasSprite.getLocation());
    }

    private void inspect(Counts counts, BakedModel model, BlockState state, RenderType layer, ResourceLocation id) {
        if (model == fallback) missingModels.add(state == null ? id.toString() : state.toString());
        if (missing(model.getParticleIcon(ModelData.EMPTY))) {
            missingParticles.add(state == null ? id.toString() : state.toString());
        }
        for (Direction side : SIDES) {
            random.setSeed(42L);
            for (var quad : model.getQuads(state, side, random, ModelData.EMPTY, layer)) {
                counts.quads++;
                if (quad.isTinted()) counts.tintedQuads++;
                if (missing(quad.getSprite())) missingSprites.add(state == null ? id.toString() : state.toString());
                else counts.sprites.add(quad.getSprite().contents().name().toString());
            }
        }
    }

    private static Map<String, Object> dataMaps() {
        Map<String, String> strip = new TreeMap<>(), oxidize = new TreeMap<>(), wax = new TreeMap<>();
        Map<String, Integer> fuel = new TreeMap<>();
        BuiltInRegistries.BLOCK.getDataMap(NeoForgeDataMaps.STRIPPABLES).forEach((key, value) -> {
            if (NS.equals(key.location().getNamespace()))
                strip.put(key.location().toString(), BuiltInRegistries.BLOCK.getKey(value.strippedBlock()).toString());
        });
        BuiltInRegistries.BLOCK.getDataMap(NeoForgeDataMaps.OXIDIZABLES).forEach((key, value) -> {
            if (NS.equals(key.location().getNamespace()))
                oxidize.put(key.location().toString(), BuiltInRegistries.BLOCK.getKey(value.nextOxidationStage()).toString());
        });
        BuiltInRegistries.BLOCK.getDataMap(NeoForgeDataMaps.WAXABLES).forEach((key, value) -> {
            if (NS.equals(key.location().getNamespace()))
                wax.put(key.location().toString(), BuiltInRegistries.BLOCK.getKey(value.waxed()).toString());
        });
        BuiltInRegistries.ITEM.getDataMap(NeoForgeDataMaps.FURNACE_FUELS).forEach((key, value) -> {
            if (NS.equals(key.location().getNamespace())) fuel.put(key.location().toString(), value.burnTime());
        });
        return Map.of("stripping", strip, "oxidation", oxidize, "waxing", wax, "fuel", fuel);
    }

    Map<String, Object> finish() {
        Map<String, Object> result = new TreeMap<>();
        result.put("blocks", blockModels);
        result.put("items", itemModels);
        result.put("states", states);
        result.put("waterlogged", waterlogged);
        result.put("doorHalves", doors);
        result.put("noPostOrSides", blankWalls);
        result.put("missingModels", missingModels);
        result.put("missingParticles", missingParticles);
        result.put("missingSprites", missingSprites);
        result.put("emptyGeometry", emptyGeometry);
        result.put("untranslated", untranslated);
        result.put("inconsistentColors", inconsistentColors);
        result.put("defaultFoliage", FoliageColor.getDefaultColor());
        result.put("blockFallbacks", fallbackColors);
        result.put("itemColors", itemColors);
        result.put("dataMaps", dataMaps());
        result.put("multiplayer", !mc.hasSingleplayerServer());
        result.put("biomes", ClientScene.biomes(mc));
        result.put("creative", ClientScene.creative(mc));
        result.put("adjacency", ClientScene.adjacency(mc));
        result.put("nearby", ClientScene.nearby(mc));
        return result;
    }
}
