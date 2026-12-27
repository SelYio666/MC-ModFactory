package factory.mod_@ID@;

import java.util.*;
import com.mojang.math.Axis;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.LivingEntityRenderer;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemDisplayContext;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.minecraft.server.packs.resources.ResourceManagerReloadListener;
import net.neoforged.neoforge.client.event.RegisterClientReloadListenersEvent;
import net.neoforged.neoforge.client.event.RenderPlayerEvent;
import static factory.mod_@ID@.FactoryRoles.*;

@EventBusSubscriber(modid=FactoryMod.ID,value=Dist.CLIENT)
final class FactoryAvatar {
    private static final Map<String,FactoryRig<Player>> models=new HashMap<>();
    private static final Set<String> failed=new HashSet<>();

    @SubscribeEvent public static void reload(RegisterClientReloadListenersEvent event){
        event.registerReloadListener((ResourceManagerReloadListener) resources -> {
            FactoryMesh.clear();
            models.clear();
            failed.clear();
        });
    }

    static void animate(FactoryRig<Player> model,Role r,Frame f,float age,float weight,float swing,float elapsed){
        String key=swing>=0?"attack":weight>.05f?"walk":"idle";
        float t=swing>=0?swing*r.duration(key):age%r.duration(key);
        if(!f.action().isEmpty() && (elapsed<r.duration(f.action()) || f.action().equals("charge"))){
            key=r.clip(f.action());
            t=Math.clamp(elapsed,0f,(float)r.duration(key));
        }
        model.apply(key,t);
    }

    @SubscribeEvent public static void render(RenderPlayerEvent.Pre e){
        Player p=e.getEntity();
        var f=CLIENT.get(p);
        if(f==null || f.role()<0 || p.isSpectator() || p.isInvisible() || !p.isAlive()
            || p.isSleeping() || p.isPassenger() || p.isFallFlying() || p.isSwimming()
            || p.isCrouching() || p.isUsingItem() || p.isAutoSpinAttack())return;
        var r=ALL[f.role()];
        if(FactoryMesh.render(e,r.id(),f)){
            e.setCanceled(true);
            return;
        }
        if(r.lengths()==null)return;
        var mc=Minecraft.getInstance();
        if(failed.contains(r.id()))return;
        FactoryRig<Player> model;
        try{model=models.computeIfAbsent(r.id(),id->new FactoryRig<>(mc.getResourceManager(),"players/"+id));}
        catch(RuntimeException ex){
            failed.add(r.id());
            com.mojang.logging.LogUtils.getLogger().warn("Could not load character model {}",r.id(),ex);
            return;
        }
        float dt=e.getPartialTick();
        animate(model,r,f,p.tickCount+dt,p.walkAnimation.speed(dt),p.swinging?p.getAttackAnim(dt):-1,
            (float)(p.level().getGameTime()-f.start())+dt);
        var stack=e.getPoseStack();
        var texture=ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"textures/players/"+r.id()+".png");
        var buffer=e.getMultiBufferSource();
        int overlay=LivingEntityRenderer.getOverlayCoords(p,0);
        stack.pushPose();
        try{
            stack.mulPose(Axis.YP.rotationDegrees(180-Mth.rotLerp(dt,p.yBodyRotO,p.yBodyRot)));
            stack.scale(-1,-1,1);
            stack.translate(0,-1.5,0);
            model.renderToBuffer(stack,buffer.getBuffer(RenderType.entityCutoutNoCull(texture)),e.getPackedLight(),overlay,-1);
            if(!p.getMainHandItem().isEmpty() && model.socket(stack,"grip")){
                stack.mulPose(Axis.XP.rotationDegrees(-90));
                stack.mulPose(Axis.YP.rotationDegrees(180));
                mc.getItemRenderer().renderStatic(p.getMainHandItem(),ItemDisplayContext.THIRD_PERSON_RIGHT_HAND,
                    e.getPackedLight(),overlay,stack,buffer,p.level(),p.getId());
            }
        }finally{stack.popPose();}
        e.setCanceled(true);
    }
}
