package factory.mod_@ID@;

import net.minecraft.client.renderer.entity.*;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.animal.Cow;
import net.minecraft.world.entity.monster.*;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;

@EventBusSubscriber(modid=FactoryMod.ID, value=Dist.CLIENT)
public final class FactoryMobClient {
    private static final java.util.Set<String> CUSTOM = java.util.Set.of(@RIG_IDS@);
    private static ResourceLocation skin(String id) {
        return ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"textures/entity/"+id+".png");
    }
    @SubscribeEvent
    public static void renderers(EntityRenderersEvent.RegisterRenderers event) {
        FactoryMobs.ZOMBIES.forEach((id,type) -> event.registerEntityRenderer(type.get(), ctx ->
            CUSTOM.contains(id) ? FactoryRig.<Zombie>renderer(ctx,id,skin(id)) : new ZombieRenderer(ctx) {
                @Override public ResourceLocation getTextureLocation(Zombie mob) { return skin(id); }
            }));
        FactoryMobs.COWS.forEach((id,type) -> event.registerEntityRenderer(type.get(), ctx ->
            CUSTOM.contains(id) ? FactoryRig.<Cow>renderer(ctx,id,skin(id)) : new CowRenderer(ctx) {
                @Override public ResourceLocation getTextureLocation(Cow mob) { return skin(id); }
            }));
        FactoryMobs.SPIDERS.forEach((id,type) -> event.registerEntityRenderer(type.get(), ctx ->
            CUSTOM.contains(id) ? FactoryRig.<Spider>renderer(ctx,id,skin(id)) : new SpiderRenderer<Spider>(ctx) {
                @Override public ResourceLocation getTextureLocation(Spider mob) { return skin(id); }
            }));
    }
}
