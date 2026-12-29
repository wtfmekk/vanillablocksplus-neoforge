package vbpqa.smoke;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;
import vanillablocksplus.registry.ModContent;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class PlacementTests {
    @GameTest(template = "arena", timeoutTicks = 80)
    public static void woodStairsAndSandSlab(GameTestHelper test) {
        var level = test.getLevel();
        var player = test.makeMockPlayer(GameType.CREATIVE);
        var steps = ModContent.block("oak_wood_stairs");
        var slab = ModContent.block("sand_slab");
        int x = 2;
        for (var block : new Block[]{steps, slab}) {
            var key = block == steps ? "oak_wood_stairs" : "sand_slab";
            var pos = new BlockPos(x, 2, 2);
            // GameTestHelper positions are relative to the structure block one below the arena.
            test.assertBlockPresent(Blocks.STONE, pos.below());
            test.assertBlockPresent(Blocks.AIR, pos);
            var target = test.absolutePos(pos.below());
            var result = new BlockHitResult(Vec3.atCenterOf(target).add(0, 0.5, 0), Direction.UP, target, false);
            var held = new ItemStack(ModContent.item(key));
            player.setItemInHand(InteractionHand.MAIN_HAND, held);
            var context = new BlockPlaceContext(player, InteractionHand.MAIN_HAND, held, result);
            test.assertTrue(((BlockItem) held.getItem()).place(context).consumesAction(), key + " placement failed");
            test.assertBlockPresent(block, pos);
            var recipe = level.getRecipeManager().byKey(ResourceLocation.fromNamespaceAndPath("vanillablocksplus", key));
            test.assertTrue(recipe.isPresent(), "Recipe missing for " + key);
            var product = recipe.orElseThrow().value().getResultItem(level.registryAccess());
            test.assertTrue(product.is(block.asItem()) && product.getCount() == (block == steps ? 4 : 6), "Recipe " + key);
            var drops = Block.getDrops(test.getBlockState(pos), level, test.absolutePos(pos), null);
            test.assertTrue(drops.size() == 1 && drops.getFirst().is(block.asItem()), "Loot " + key);
            x += 2;
        }
        var doubleSlab = slab.defaultBlockState().setValue(SlabBlock.TYPE, SlabType.DOUBLE);
        var base = new BlockPos(6, 2, 3);
        test.setBlock(base.below(), Blocks.STONE);
        test.setBlock(base.above(4), doubleSlab);
        test.succeedWhen(() -> {
            test.assertBlockPresent(slab, base);
            test.assertTrue(test.getBlockState(base).equals(doubleSlab), "Double slab state lost on landing");
            var drops = Block.getDrops(test.getBlockState(base), level, test.absolutePos(base), null);
            test.assertTrue(drops.size() == 1 && drops.getFirst().getCount() == 2 && drops.getFirst().is(slab.asItem()),
                    "Double slab must drop two slab items");
        });
    }
}
