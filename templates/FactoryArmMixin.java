package factory.mod_@ID@.mixin;

import factory.mod_@ID@.FactorySwing;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value=HumanoidModel.class,remap=false)
abstract class FactoryArmMixin {
    @Inject(method="setupAnim(Lnet/minecraft/world/entity/LivingEntity;FFFFF)V",at=@At("TAIL"),remap=false)
    private void @ID@$arm(LivingEntity entity,float stride,float amplitude,float age,
            float yaw,float pitch,CallbackInfo ci) {
        FactorySwing.apply((HumanoidModel<?>)(Object)this,entity,age);
    }
}
