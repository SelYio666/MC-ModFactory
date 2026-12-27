package factory.mod_@ID@.mixin;
import factory.mod_@ID@.FactoryRoleClient;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value=PlayerModel.class,remap=false)
abstract class FactoryPoseMixin {
    @Inject(method="setupAnim(Lnet/minecraft/world/entity/LivingEntity;FFFFF)V",at=@At("HEAD"),remap=false)
    private void @ID@$reset(LivingEntity owner,float stride,float weight,float age,float yaw,float pitch,CallbackInfo ci){
        var model=(PlayerModel<?>)(Object)this;
        model.head.zRot=0;
        model.body.zRot=0;
    }
    @Inject(method="setupAnim(Lnet/minecraft/world/entity/LivingEntity;FFFFF)V",at=@At("TAIL"),remap=false)
    private void @ID@$pose(LivingEntity owner,float stride,float weight,float age,float yaw,float pitch,CallbackInfo ci){
        FactoryRoleClient.pose((PlayerModel<?>)(Object)this,owner,weight,age);
    }
}
