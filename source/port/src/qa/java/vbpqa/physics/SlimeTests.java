package vbpqa.physics;

import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.item.Items;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

import static vbpqa.physics.ShapeFixtures.*;

@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class SlimeTests {
    // Values transcribed independently from each 2.1.0 bounce and onSteppedOn method.
    private record Shape(String name, double living, double other, double baseSpeed, double speedScale) {}
    private static final List<Shape> CASES = List.of(
            new Shape("button",         0.50, 0.40, 0.20, 0.10),
            new Shape("door",           0.40, 0.30, 0.20, 0.10),
            new Shape("fence",          0.70, 0.55, 0.34, 0.17),
            new Shape("fence_gate",     0.75, 0.52, 0.34, 0.17),
            new Shape("pressure_plate", 0.80, 0.68, 0.40, 0.20),
            new Shape("slab",           0.90, 0.78, 0.38, 0.19),
            new Shape("stairs",         0.90, 0.78, 0.38, 0.19),
            new Shape("trapdoor",       0.60, 0.45, 0.40, 0.20),
            new Shape("wall",           0.80, 0.65, 0.36, 0.18));

    @GameTest(template = "arena")
    public static void slimeShapeBounceAndDamping(GameTestHelper test) {
        var level = test.getLevel();
        var spawn = new BlockPos(4, 3, 4);
        var living = test.spawnWithNoFreeWill(EntityType.PIG, spawn);
        var item = test.spawnItem(Items.CLAY_BALL, spawn);
        float health = living.getHealth();
        for (var shape : CASES) {
            var state = shaped("slime", shape.name);
            var block = state.getBlock();
            var pos = test.absolutePos(base(shape.name));
            test.setBlock(base(shape.name), state);
            block.fallOn(level, state, pos, living, 12.0F);
            test.assertTrue(living.getHealth() == health, shape.name + " caused fall damage");
            for (Entity entity : List.of(living, item)) {
                var incoming = new Vec3(0.25, -1.5, -0.5);
                entity.setDeltaMovement(incoming);
                block.updateEntityAfterFallOn(level, entity);
                double restitution = entity == living ? shape.living : shape.other;
                motion(test, entity, incoming.multiply(1.0, -restitution, 1.0), shape.name);
                block.updateEntityAfterFallOn(level, entity);
                motion(test, entity, incoming.multiply(1.0, -restitution, 1.0), shape.name + " rising");

                var walking = new Vec3(0.25, -0.05, -0.5);
                entity.setDeltaMovement(walking);
                block.stepOn(level, pos, state, entity);
                double damping = shape.baseSpeed + 0.05 * shape.speedScale;
                motion(test, entity, walking.multiply(damping, 1.0, damping), shape.name + " walking");
                entity.setDeltaMovement(incoming);
                block.stepOn(level, pos, state, entity);
                motion(test, entity, incoming, shape.name + " still falling");

                entity.setShiftKeyDown(true);
                block.updateEntityAfterFallOn(level, entity);
                motion(test, entity, incoming.multiply(1, 0, 1), shape.name + " bounce suppressed");
                entity.setDeltaMovement(walking);
                block.stepOn(level, pos, state, entity);
                motion(test, entity, walking, shape.name + " stepping carefully");
                entity.setShiftKeyDown(false);
            }
        }
        test.succeed();
    }

    private static void motion(GameTestHelper test, Entity entity, Vec3 expected, String label) {
        var actual = entity.getDeltaMovement();
        test.assertTrue(actual.distanceToSqr(expected) <= 1.0e-12, label + " expected " + expected + ", found " + actual);
    }
}
