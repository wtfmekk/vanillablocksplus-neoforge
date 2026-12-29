package vanillablocksplus.material;

import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.FireBlock;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.event.lifecycle.FMLCommonSetupEvent;
import vanillablocksplus.registry.ModContent;

/** The four reloadable interaction tables live in data/neoforge/data_maps. */
public final class Materials {
    // Fabric 2.1.0 includes both types of hyphae and omits walls, logs and stems.
    private static final String[] FLAMMABLE_MATERIALS = {
        "oak_wood", "spruce_wood", "birch_wood", "jungle_wood", "acacia_wood", "dark_oak_wood",
        "mangrove_wood", "cherry_wood", "bamboo_block", "crimson_hyphae", "warped_hyphae"
    };
    private static final String[] FLAMMABLE_SHAPES = {
        "stairs", "slab", "trapdoor", "door", "fence", "fence_gate", "pressure_plate", "button"
    };

    private Materials() {}

    public static void register(IEventBus modBus) {
        modBus.addListener(Materials::commonSetup);
    }

    private static void commonSetup(FMLCommonSetupEvent event) {
        // FireBlock owns two mutable tables. Wait for registration and run on the main thread.
        event.enqueueWork(() -> {
            FireBlock fire = (FireBlock) Blocks.FIRE;
            for (String material : FLAMMABLE_MATERIALS) {
                for (String shape : FLAMMABLE_SHAPES) {
                    String path = material + "_" + shape;
                    fire.setFlammable(ModContent.block(path), 5, 5);
                    fire.setFlammable(ModContent.block("str_" + path), 5, 5);
                }
            }
        });
    }
}
