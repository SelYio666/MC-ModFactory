package factory.mod_@ID@.mixin;
import factory.mod_@ID@.FactoryRoleClient;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.client.renderer.entity.player.PlayerRenderer;
import net.minecraft.resources.ResourceLocation;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value=PlayerRenderer.class,remap=false)
abstract class FactorySkinMixin {
    @Inject(method="getTextureLocation(Lnet/minecraft/client/player/AbstractClientPlayer;)Lnet/minecraft/resources/ResourceLocation;",at=@At("HEAD"),cancellable=true,remap=false)
    private void @ID@$skin(AbstractClientPlayer p,CallbackInfoReturnable<ResourceLocation> ci){
        var skin=FactoryRoleClient.skin(p);
        if(skin!=null)ci.setReturnValue(skin);
    }
}
