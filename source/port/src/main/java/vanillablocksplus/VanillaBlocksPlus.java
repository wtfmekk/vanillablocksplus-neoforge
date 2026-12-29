package vanillablocksplus;

import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import vanillablocksplus.material.Materials;
import vanillablocksplus.registry.ModContent;

@Mod(VanillaBlocksPlus.MOD_ID)
public final class VanillaBlocksPlus {
    public static final String MOD_ID = "vanillablocksplus";

    public VanillaBlocksPlus(IEventBus modBus) {
        ModContent.register(modBus);
        Materials.register(modBus);
    }
}
