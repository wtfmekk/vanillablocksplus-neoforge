package vbpqa.physics;

import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.FenceBlock;
import net.minecraft.world.level.block.SlabBlock;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

import static vbpqa.physics.ShapeFixtures.*;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class SpongeTests {
    @GameTest(template = "arena")
    public static void spongeShapesAbsorbOnPlace(GameTestHelper test) {
        for (var shape : SPONGES) {
            var pos = base(shape);
            test.setBlock(pos.east(), Blocks.WATER);
            test.setBlock(pos, shaped("sponge", shape));
            test.assertBlockPresent(Blocks.AIR, pos.east());
            expect(test, pos, shaped("wet_sponge", shape));
        }
        // Both sponge doors are plain DoorBlock instances in the release.
        var door = base("door");
        test.setBlock(door.east(), Blocks.WATER);
        test.setBlock(door, shaped("sponge", "door"));
        test.assertBlockPresent(Blocks.WATER, door.east());
        expect(test, door, shaped("sponge", "door"));
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void spongeShapesDrainWaterloggedNeighbors(GameTestHelper test) {
        for (var shape : SPONGES) {
            var pos = base(shape);
            test.setBlock(pos, shaped("sponge", shape));
            expect(test, pos, shaped("sponge", shape));
            var slab = Blocks.OAK_SLAB.defaultBlockState();
            test.setBlock(pos.east(), slab.setValue(SlabBlock.WATERLOGGED, true));
            expect(test, pos.east(), slab);
            expect(test, pos, shaped("wet_sponge", shape));
        }
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void spongeDrainsWithinSixSteps(GameTestHelper test) {
        var pos = new BlockPos(2, 2, 5);
        for (int offset = 1; offset <= 7; ++offset) test.setBlock(pos.east(offset), Blocks.WATER);
        test.setBlock(pos, shaped("sponge", "stairs"));
        expect(test, pos, shaped("wet_sponge", "stairs"));
        for (int offset = 1; offset <= 6; ++offset) test.assertBlockPresent(Blocks.AIR, pos.east(offset));
        test.assertBlockPresent(Blocks.WATER, pos.east(7));
        test.succeed();
    }

    @GameTest(template = "arena")
    public static void wetSpongeShapesDryInNether(GameTestHelper test) {
        var nether = test.getLevel().getServer().getLevel(Level.NETHER);
        test.assertTrue(nether != null && nether.dimensionType().ultraWarm(), "Missing ultra-warm test dimension");
        // Use a single unoccupied cell above the roof in the disposable GameTest dimension.
        var pos = test.absolutePos(new BlockPos(6, 2, 6)).atY(nether.getMaxBuildHeight() - 8);
        var original = nether.getBlockState(pos);
        test.assertTrue(original.isAir(), "Nether fixture occupied");
        int flags = Block.UPDATE_CLIENTS | Block.UPDATE_KNOWN_SHAPE;
        try {
            for (var shape : SPONGES) {
                var wet = shaped("wet_sponge", shape);
                var expected = shaped("sponge", shape);
                if (shape.equals("fence")) {
                    wet = wet.setValue(FenceBlock.WEST, true);
                    // Upstream also copies the west connection to the south on drying.
                    expected = expected.setValue(FenceBlock.WEST, true).setValue(FenceBlock.SOUTH, true);
                }
                nether.setBlock(pos, wet, flags);
                var actual = nether.getBlockState(pos);
                test.assertTrue(actual.equals(expected), "Nether expected " + expected + ", found " + actual);
                nether.setBlock(pos, original, flags);
            }
            var door = shaped("wet_sponge", "door");
            nether.setBlock(pos, door, flags);
            test.assertTrue(nether.getBlockState(pos).equals(door), "Plain wet sponge door changed");
        } finally {
            nether.setBlock(pos, original, flags);
        }
        test.succeed();
    }
}
