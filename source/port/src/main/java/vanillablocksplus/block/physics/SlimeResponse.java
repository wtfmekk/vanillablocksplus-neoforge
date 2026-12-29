package vanillablocksplus.block.physics;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.phys.Vec3;

/** Shape-specific restitution and horizontal slowdown from the 2.1.0 slime classes. */
record SlimeResponse(double livingBounce, double otherBounce, double baseSpeed, double speedScale) {
    void bounce(Entity entity) {
        Vec3 motion = entity.getDeltaMovement();
        if (motion.y < 0.0) {
            double factor = entity instanceof LivingEntity ? livingBounce : otherBounce;
            entity.setDeltaMovement(motion.x, -motion.y * factor, motion.z);
        }
    }

    boolean slow(Entity entity) {
        Vec3 motion = entity.getDeltaMovement();
        double speed = Math.abs(motion.y);
        if (speed >= 0.1 || entity.isSteppingCarefully()) return false;
        double factor = baseSpeed + speed * speedScale;
        entity.setDeltaMovement(motion.multiply(factor, 1.0, factor));
        return true;
    }
}
