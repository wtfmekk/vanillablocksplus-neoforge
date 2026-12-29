package vbpqa.integration;

import com.google.gson.GsonBuilder;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.blocks.BlockStateParser;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import vanillablocksplus.registry.ModContent;

/** Explicit console operations for the opt-in test-only QA mod on a fresh disposable dedicated server. */
@EventBusSubscriber(modid = "vbpqa")
public final class PersistenceFixture {
    private static final int FLAGS = Block.UPDATE_CLIENTS | Block.UPDATE_KNOWN_SHAPE;
    private static final BlockPos BARREL = new BlockPos(-5, 240, -5);
    private static final List<String> ITEMS = List.of("coal_bit", "copper_bit", "diamond_dust", "emerald_fragment",
            "gold_bit", "iron_bit", "lapis_bit", "netherite_bit", "redstone_shard", "vbp_title", "str_crimson_hyphae_door",
            "waxed_oxidized_copper_wall", "deepslate_redstone_ore_trapdoor", "lime_concrete_powder_stairs");

    @SubscribeEvent
    public static void register(RegisterCommandsEvent event) {
        if (!Boolean.getBoolean("vbpqa.export")) return;
        var root = Commands.literal("vbpqa_fixture").requires(source ->
                source.hasPermission(4) && source.getEntity() == null && source.getServer().isDedicatedServer());
        for (String action : List.of("place", "verify", "clear")) {
            root.then(Commands.literal(action).then(Commands.argument("label", StringArgumentType.word())
                    .executes(context -> execute(context.getSource(), action, StringArgumentType.getString(context, "label")))));
        }
        event.getDispatcher().register(root);
    }

    private static Map<BlockPos, BlockState> fixture() throws CommandSyntaxException {
        var plan = new LinkedHashMap<BlockPos, BlockState>();
        add(plan, -14, -14, "leaves_def");
        add(plan, -11, -14, "log_def");
        add(plan, -8, -14, "nether_def");
        add(plan, -5, -14, "sand_button[face=floor,facing=east,powered=true]");
        add(plan, -14, -11, "red_sand_pressure_plate[powered=true]");
        add(plan, -11, -11, "str_birch_wood_stairs[facing=west,half=top,shape=inner_left]");
        add(plan, -8, -11, "deepslate_redstone_ore_trapdoor[facing=south,half=top,open=true,powered=true,lit=true]");
        add(plan, -5, -11, "redstone_fence_gate[facing=south,open=true,powered=true,in_wall=true]");
        add(plan, -14, -8, "sponge_wall[up=false,north=low,south=tall,east=low]");
        add(plan, -11, -8, "wet_sponge_fence[north=true,east=true]");
        add(plan, -8, -8, "lime_concrete_powder_stairs[facing=east,shape=outer_right]");
        add(plan, -5, -8, "str_bamboo_block_fence[west=true,south=true]");
        add(plan, -14, -5, "str_crimson_hyphae_door[facing=north,hinge=right,open=true]");
        add(plan, -11, -5, "waxed_oxidized_cut_copper_door[facing=west,hinge=right,powered=true,open=true]");
        for (var side : Direction.Plane.HORIZONTAL) {
            plan.put(new BlockPos(-8, 240, -5).relative(side), Blocks.GLASS.defaultBlockState());
        }
        add(plan, -8, -5, "waxed_oxidized_copper_wall[waterlogged=true,north=tall,east=low,south=tall,west=low]");
        plan.put(BARREL, Blocks.BARREL.defaultBlockState());
        return plan;
    }

    private static void add(Map<BlockPos, BlockState> plan, int x, int z, String path) throws CommandSyntaxException {
        var pos = new BlockPos(x, 240, z);
        plan.put(pos.below(), Blocks.STONE.defaultBlockState());
        var state = BlockStateParser.parseForBlock(BuiltInRegistries.BLOCK.asLookup(),
                RuntimeManifest.NAMESPACE + ":" + path, false).blockState();
        plan.put(pos, state);
        if (state.getBlock() instanceof net.minecraft.world.level.block.DoorBlock) {
            plan.put(pos.above(), state.setValue(net.minecraft.world.level.block.DoorBlock.HALF,
                    net.minecraft.world.level.block.state.properties.DoubleBlockHalf.UPPER));
        }
    }

    private static ItemStack stack(int slot) {
        return slot < ITEMS.size() ? new ItemStack(ModContent.item(ITEMS.get(slot)), slot + 1) : ItemStack.EMPTY;
    }

    private static BarrelBlockEntity barrel(ServerLevel level) {
        if (level.getBlockEntity(BARREL) instanceof BarrelBlockEntity barrel) return barrel;
        throw new IllegalStateException("Missing barrel");
    }

    private static void place(ServerLevel level, Map<BlockPos, BlockState> plan) {
        // Require empty space in every target cell before the first write.
        for (var pos : plan.keySet()) {
            if (!level.getBlockState(pos).is(Blocks.AIR)) throw new IllegalStateException("Occupied " + pos);
        }
        plan.forEach((pos, state) -> level.setBlock(pos, state, FLAGS));
        var barrel = barrel(level);
        for (int i = 0; i < ITEMS.size(); ++i) barrel.setItem(i, stack(i));
        barrel.setChanged();
    }

    private record Observation(Map<String, String> blocks, Map<Integer, String> inventory) {}

    private static Observation verify(ServerLevel level, Map<BlockPos, BlockState> plan) {
        var blocks = new TreeMap<String, String>();
        plan.forEach((pos, expected) -> {
            var actual = level.getBlockState(pos);
            if (!actual.equals(expected)) {
                throw new IllegalStateException(pos + " expected " + expected + ", found " + actual);
            }
            blocks.put(pos.toShortString(), BlockStateParser.serialize(actual));
        });
        var container = barrel(level);
        var slots = new TreeMap<Integer, String>();
        for (int i = 0; i < container.getContainerSize(); ++i) {
            var value = container.getItem(i);
            if (!ItemStack.matches(value, stack(i))) throw new IllegalStateException("Barrel mismatch at slot " + i);
            if (!value.isEmpty()) slots.put(i, BuiltInRegistries.ITEM.getKey(value.getItem()) + " x " + value.getCount());
        }
        return new Observation(blocks, slots);
    }

    private static int execute(CommandSourceStack source, String action, String label) {
        String marker = " action=" + action + " label=" + label;
        try {
            if (!label.matches("[a-zA-Z0-9_-]{1,48}")) throw new IllegalArgumentException("Invalid label");
            var level = source.getServer().overworld();
            var plan = fixture();
            if (action.equals("place")) place(level, plan);
            var snapshot = verify(level, plan);
            var out = Path.of("vbpqa", "fixture-" + label + ".json");
            Files.createDirectories(out.getParent());
            Files.writeString(out, new GsonBuilder().disableHtmlEscaping().create().toJson(snapshot) + "\n", StandardCharsets.UTF_8);
            if (action.equals("clear")) {
                // Only reached after a complete match, including every barrel slot.
                barrel(level).clearContent();
                for (var pos : plan.keySet()) level.setBlock(pos, Blocks.AIR.defaultBlockState(), FLAGS);
                for (var pos : plan.keySet()) {
                    if (!level.getBlockState(pos).isAir()) throw new IllegalStateException("Cleanup failed at " + pos);
                }
            }
            source.sendSuccess(() -> Component.literal("VBPQA_FIXTURE_OK" + marker +
                    " cells=" + plan.size() + " stacks=" + ITEMS.size()), false);
            return 1;
        } catch (IOException | CommandSyntaxException | RuntimeException ex) {
            source.sendFailure(Component.literal("VBPQA_FIXTURE_FAIL" + marker + " " + ex));
            return 0;
        }
    }
}
