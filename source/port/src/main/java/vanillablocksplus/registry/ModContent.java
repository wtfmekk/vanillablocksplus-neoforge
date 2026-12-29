package vanillablocksplus.registry;

import java.util.HashMap;
import java.util.Map;
import java.util.function.Supplier;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.CreativeModeTab.TabVisibility;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.Block;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.event.BuildCreativeModeTabContentsEvent;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

import static vanillablocksplus.VanillaBlocksPlus.MOD_ID;

/** Owns all mod registrations. The generated factories retain source order and defer every block lookup. */
public final class ModContent {
    private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks(MOD_ID);
    private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(MOD_ID);
    private static final DeferredRegister<CreativeModeTab> TABS = DeferredRegister.create(Registries.CREATIVE_MODE_TAB, MOD_ID);
    private static final Map<String, DeferredBlock<Block>> BLOCK_HOLDERS = new HashMap<>();
    private static final Map<String, DeferredItem<? extends Item>> ITEM_HOLDERS = new HashMap<>();

    static {
        GeneratedCatalog.declare();
        TABS.register(GeneratedCatalog.TAB, () -> CreativeModeTab.builder()
                .title(Component.translatable(GeneratedCatalog.TITLE))
                .icon(() -> new ItemStack(item(GeneratedCatalog.ICON)))
                .displayItems(GeneratedCatalog::display)
                .build());
    }

    private ModContent() {}

    public static void register(IEventBus bus) {
        BLOCKS.register(bus);
        ITEMS.register(bus);
        TABS.register(bus);
        bus.addListener(GeneratedCatalog::addVanillaEntries);
    }

    static void addBlock(String path, Supplier<Block> factory) {
        DeferredBlock<Block> holder = BLOCKS.register(path, factory);
        BLOCK_HOLDERS.put(path, holder);
        ITEM_HOLDERS.put(path, ITEMS.registerSimpleBlockItem(holder));
    }

    static void addItem(String path) {
        ITEM_HOLDERS.put(path, ITEMS.registerSimpleItem(path));
    }

    /** A path is the part after the mod namespace. A holder may be obtained before registry events. */
    public static DeferredBlock<Block> blockHolder(String path) {
        DeferredBlock<Block> holder = BLOCK_HOLDERS.get(path);
        if (holder == null) throw new IllegalArgumentException("Unknown " + MOD_ID + " block " + path);
        return holder;
    }

    /** Resolve only after the target has been registered. */
    public static Block block(String path) {
        return blockHolder(path).get();
    }

    /** Includes block items, standalone ingredients and the tab icon. */
    public static Item item(String path) {
        DeferredItem<? extends Item> holder = ITEM_HOLDERS.get(path);
        if (holder == null) throw new IllegalArgumentException("Unknown " + MOD_ID + " item " + path);
        return holder.get();
    }

    static void insertAfter(BuildCreativeModeTabContentsEvent event, ItemLike anchor, String path) {
        Item addition = item(path);
        insertAfter(event, event.getParentEntries(), TabVisibility.PARENT_TAB_ONLY, anchor.asItem(), addition);
        insertAfter(event, event.getSearchEntries(), TabVisibility.SEARCH_TAB_ONLY, anchor.asItem(), addition);
    }

    // The original addAfter operation searches each list separately and appends when the anchor is absent.
    private static void insertAfter(BuildCreativeModeTabContentsEvent event, Iterable<ItemStack> entries,
                                    TabVisibility visibility, Item anchor, Item addition) {
        ItemStack last = null;
        for (ItemStack stack : entries) {
            if (stack.is(anchor)) last = stack;
        }
        if (last == null) {
            event.accept(new ItemStack(addition), visibility);
        } else {
            event.insertAfter(last, new ItemStack(addition), visibility);
        }
    }
}
