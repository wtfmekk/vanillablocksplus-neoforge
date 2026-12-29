package vbpqa.material;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.Holder;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.AttachFace;
import net.minecraft.world.level.block.state.properties.DoorHingeSide;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.level.gameevent.BlockPositionSource;
import net.minecraft.world.level.gameevent.DynamicGameEventListener;
import net.minecraft.world.level.gameevent.GameEvent;
import net.minecraft.world.level.gameevent.GameEventListener;
import net.minecraft.world.level.gameevent.PositionSource;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.PlayLevelSoundEvent;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import vanillablocksplus.registry.ModContent;

import static net.minecraft.world.level.block.state.properties.BlockStateProperties.*;

/** Turn actual item use into observable state, inventory, sound and game-event assertions. */
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class ToolUseTests {
    private static final List<String> SHAPES = List.of("stairs", "slab", "door", "trapdoor", "fence_gate",
            "button", "pressure_plate", "wall", "fence");

    private static BlockPos cell(int i) {
        return new BlockPos(2 + 4 * (i % 3), 2, 2 + 4 * (i / 3));
    }

    private static void setup(GameTestHelper test, BlockPos pos, String path) {
        var state = ModContent.block(path).defaultBlockState();
        if (state.hasProperty(HORIZONTAL_FACING)) state = state.setValue(HORIZONTAL_FACING, Direction.WEST);
        if (state.hasProperty(HALF)) state = state.setValue(HALF, Half.TOP);
        if (state.hasProperty(SLAB_TYPE)) state = state.setValue(SLAB_TYPE, SlabType.TOP);
        if (state.hasProperty(OPEN)) state = state.setValue(OPEN, true);
        if (state.hasProperty(DOOR_HINGE)) state = state.setValue(DOOR_HINGE, DoorHingeSide.RIGHT);
        if (state.hasProperty(ATTACH_FACE)) state = state.setValue(ATTACH_FACE, AttachFace.FLOOR);
        if (state.hasProperty(WATERLOGGED)) state = state.setValue(WATERLOGGED, true);
        test.assertBlockPresent(Blocks.STONE, pos.below());
        test.setBlock(pos, state);
        if (state.hasProperty(DOUBLE_BLOCK_HALF)) {
            test.setBlock(pos.above(), state.setValue(DOUBLE_BLOCK_HALF, DoubleBlockHalf.UPPER));
        }
        test.assertTrue(test.getBlockState(pos) == state, "Unexpected initial state for " + path);
    }

    private static UseOnContext context(Player player, BlockPos target, Direction face) {
        var point = Vec3.atCenterOf(target).relative(face, 0.5);
        return new UseOnContext(player, InteractionHand.MAIN_HAND, new BlockHitResult(point, face, target, false));
    }

    private static void use(GameTestHelper test, Player player, BlockPos relative, Block expected, SoundEvent sound) {
        BlockPos target = test.absolutePos(relative);
        BlockState before = test.getBlockState(relative);
        boolean honey = sound == null;
        var stack = honey ? new ItemStack(Items.HONEYCOMB, 3) : new ItemStack(Items.DIAMOND_AXE);
        player.setItemInHand(InteractionHand.MAIN_HAND, stack);
        var effects = new Effects(target);
        var listener = new DynamicGameEventListener<>(effects);
        listener.add(test.getLevel());
        NeoForge.EVENT_BUS.addListener(PlayLevelSoundEvent.AtPosition.class, effects);
        try {
            var result = stack.useOn(context(player, target, Direction.UP));
            test.assertTrue(result.consumesAction(), "No item action on " + before);
        } finally {
            NeoForge.EVENT_BUS.unregister(effects);
            listener.remove(test.getLevel());
        }
        var after = test.getBlockState(relative);
        test.assertTrue(after.is(expected) && before.getValues().equals(after.getValues()),
                "Mapped state changed " + before + " -> " + after);
        if (before.hasProperty(DOUBLE_BLOCK_HALF)) {
            test.assertTrue(test.getBlockState(relative.above()) == after.setValue(DOUBLE_BLOCK_HALF, DoubleBlockHalf.UPPER),
                    "Door halves diverged after modifying " + before);
        }
        test.assertTrue(effects.changes.size() == 1 && effects.changes.getFirst().sourceEntity() == player
                && effects.changes.getFirst().affectedState() == after, "Expected one block-change event for " + before);
        if (honey) {
            test.assertTrue(stack.getCount() == 2, "Waxing cost was not one honeycomb for " + before);
        } else {
            test.assertTrue(stack.getDamageValue() == 1, "Expected one durability point on " + before);
            test.assertTrue(effects.axeSounds.equals(List.of(sound)), "Unexpected axe sounds for " + before);
        }
    }

    @GameTest(template = "arena")
    public static void stripNineShapes(GameTestHelper test) {
        Player player = test.makeMockPlayer(GameType.SURVIVAL);
        player.setShiftKeyDown(true);
        for (int i = 0; i < SHAPES.size(); i++) {
            String path = "oak_log_" + SHAPES.get(i);
            BlockPos pos = cell(i);
            setup(test, pos, path);
            use(test, player, pos, ModContent.block("str_" + path), SoundEvents.AXE_STRIP);
            var axe = player.getMainHandItem();
            var result = axe.useOn(context(player, test.absolutePos(pos), Direction.UP));
            test.assertFalse(result.consumesAction() || axe.getDamageValue() != 1, "Stripped twice " + path);
        }
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void waxUnwaxAndScrapeNineShapes(GameTestHelper test) {
        Player player = test.makeMockPlayer(GameType.SURVIVAL);
        player.setShiftKeyDown(true);
        for (int i = 0; i < SHAPES.size(); i++) {
            String path = "chiseled_copper_" + SHAPES.get(i);
            BlockPos pos = cell(i);
            setup(test, pos, "exposed_" + path);
            use(test, player, pos, ModContent.block("waxed_exposed_" + path), null);
            use(test, player, pos, ModContent.block("exposed_" + path), SoundEvents.AXE_WAX_OFF);
            use(test, player, pos, ModContent.block(path), SoundEvents.AXE_SCRAPE);
        }
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void horizontalLogPlacementAndStripping(GameTestHelper test) {
        Player player = test.makeMockPlayer(GameType.SURVIVAL);
        BlockPos support = new BlockPos(5, 2, 5);
        test.setBlock(support, Blocks.STONE);
        for (Direction face : List.of(Direction.EAST, Direction.SOUTH)) {
            var log = new ItemStack(Items.OAK_LOG, 2);
            player.setItemInHand(InteractionHand.MAIN_HAND, log);
            test.assertTrue(log.useOn(context(player, test.absolutePos(support), face)).consumesAction(), "Log placement");
            BlockPos pos = support.relative(face);
            test.assertTrue(test.getBlockState(pos) == Blocks.OAK_LOG.defaultBlockState().setValue(AXIS, face.getAxis()),
                    "Incorrect log axis " + face);
            use(test, player, pos, Blocks.STRIPPED_OAK_LOG, SoundEvents.AXE_STRIP);
        }
        var axe = new ItemStack(Items.DIAMOND_AXE);
        player.setItemInHand(InteractionHand.MAIN_HAND, axe);
        test.assertFalse(axe.useOn(context(player, test.absolutePos(support), Direction.UP)).consumesAction(),
                "Axe should leave stone alone");
        test.assertTrue(axe.getDamageValue() == 0, "Unmapped block cost axe durability");
        test.succeed();
    }

    private static final class Effects implements GameEventListener, Consumer<PlayLevelSoundEvent.AtPosition> {
        private final BlockPos target;
        private final List<SoundEvent> axeSounds = new ArrayList<>();
        private final List<GameEvent.Context> changes = new ArrayList<>();

        Effects(BlockPos target) {
            this.target = target;
        }

        @Override public PositionSource getListenerSource() { return new BlockPositionSource(target); }
        @Override public int getListenerRadius() { return 1; }

        @Override
        public boolean handleGameEvent(ServerLevel level, Holder<GameEvent> event, GameEvent.Context context, Vec3 pos) {
            if (event == GameEvent.BLOCK_CHANGE && target.equals(BlockPos.containing(pos))) {
                changes.add(context);
                return true;
            }
            return false;
        }

        @Override
        public void accept(PlayLevelSoundEvent.AtPosition event) {
            if (event.getSound() == null || !target.equals(BlockPos.containing(event.getPosition()))) return;
            SoundEvent sound = event.getSound().value();
            if (sound == SoundEvents.AXE_STRIP || sound == SoundEvents.AXE_SCRAPE || sound == SoundEvents.AXE_WAX_OFF) {
                axeSounds.add(sound);
            }
        }
    }
}
