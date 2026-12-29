package vanillablocksplus.client;

import java.util.function.Consumer;
import net.minecraft.client.renderer.BiomeColors;
import net.minecraft.client.renderer.ItemBlockRenderTypes;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.world.level.FoliageColor;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.event.lifecycle.FMLClientSetupEvent;
import net.neoforged.neoforge.client.event.RegisterColorHandlersEvent;
import vanillablocksplus.VanillaBlocksPlus;
import vanillablocksplus.registry.ModContent;

@Mod(value = VanillaBlocksPlus.MOD_ID, dist = Dist.CLIENT)
public final class VanillaBlocksPlusClient {
    private static final String[] SHAPES = {
        "stairs", "slab", "door", "trapdoor", "fence_gate", "button", "pressure_plate", "wall", "fence"
    };
    private static final String[] GRASS = {"grass"};
    private static final String[] FOLIAGE = {
        "oak_leaves", "spruce_leaves", "birch_leaves", "jungle_leaves", "acacia_leaves",
        "dark_oak_leaves", "mangrove_leaves"
    };
    private static final String[] OTHER_CUTOUTS = {
        "cherry_leaves", "azalea_leaves", "flowering_azalea_leaves",
        "copper_grate", "exposed_copper_grate", "weathered_copper_grate", "oxidized_copper_grate",
        "waxed_copper_grate", "waxed_exposed_copper_grate", "waxed_weathered_copper_grate",
        "waxed_oxidized_copper_grate"
    };
    private static final String[] TRANSLUCENT = {
        "ice", "packed_ice", "blue_ice", "slime", "honey",
        "white_stained_glass", "light_gray_stained_glass", "gray_stained_glass", "black_stained_glass",
        "brown_stained_glass", "red_stained_glass", "orange_stained_glass", "yellow_stained_glass",
        "lime_stained_glass", "green_stained_glass", "light_blue_stained_glass", "blue_stained_glass",
        "cyan_stained_glass", "purple_stained_glass", "magenta_stained_glass", "pink_stained_glass"
    };

    public VanillaBlocksPlusClient(IEventBus modBus) {
        modBus.addListener(VanillaBlocksPlusClient::layers);
        modBus.addListener(VanillaBlocksPlusClient::blockColors);
        modBus.addListener(VanillaBlocksPlusClient::itemColors);
    }

    private static void forShapes(Consumer<String> register, String[]... groups) {
        for (String[] materials : groups) {
            for (String material : materials) {
                for (String shape : SHAPES) register.accept(material + "_" + shape);
            }
        }
    }

    // This 1.21.1 fallback also reaches vanilla-parented double slabs and multipart submodels.
    // Explicit model render_type hints supplied by a resource pack retain precedence.
    @SuppressWarnings("deprecation")
    private static void layers(FMLClientSetupEvent event) {
        event.enqueueWork(() -> {
            forShapes(path -> ItemBlockRenderTypes.setRenderLayer(ModContent.block(path), RenderType.cutout()),
                    GRASS, FOLIAGE, OTHER_CUTOUTS);
            forShapes(path -> ItemBlockRenderTypes.setRenderLayer(ModContent.block(path), RenderType.translucent()),
                    TRANSLUCENT);
        });
    }

    private static void blockColors(RegisterColorHandlersEvent.Block event) {
        forShapes(path -> event.register((state, level, pos, index) -> level == null || pos == null
                ? FoliageColor.getDefaultColor() : BiomeColors.getAverageGrassColor(level, pos),
                ModContent.block(path)), GRASS);
        forShapes(path -> event.register((state, level, pos, index) -> level == null || pos == null
                ? FoliageColor.getDefaultColor() : BiomeColors.getAverageFoliageColor(level, pos),
                ModContent.block(path)), FOLIAGE);
    }

    private static void itemColors(RegisterColorHandlersEvent.Item event) {
        forShapes(path -> {
            // The Fabric 2.1.0 grass door is tinted only in the world.
            if (!path.equals("grass_door")) {
                event.register((stack, index) -> FoliageColor.getDefaultColor(), ModContent.item(path));
            }
        }, GRASS, FOLIAGE);
    }
}
