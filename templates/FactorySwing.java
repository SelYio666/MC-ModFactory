package factory.mod_@ID@;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.extensions.common.*;

@EventBusSubscriber(modid=FactoryMod.ID, value=Dist.CLIENT)
public final class FactorySwing implements IClientItemExtensions {
    @SubscribeEvent public static void register(RegisterClientExtensionsEvent e) {
        for (var item : FactoryCombo.ITEMS.keySet()) e.registerItem(new FactorySwing(),item);
    }

    private static float[] angles(Player p,float partial,float swing) {
        var item=p.getMainHandItem().getItem();
        var combo=FactoryCombo.ITEMS.get(item);
        if (combo==null) return null;
        var s=FactoryCombo.CLIENT.get(p);
        FactoryCombo.Step step;
        float t;
        if (s!=null && s.stack().getItem()==item) {
            step=combo.step(s.stage());
            t=p.tickCount-s.start()+partial;
            if (t<0 || t>=step.length())return null;
        } else {
            if (swing<=0 || p.swingingArm!=InteractionHand.MAIN_HAND)return null;
            step=combo.step(combo.inAir(p)?combo.steps().length:0);
            t=swing*step.length();
        }
        float sign=p.getMainArm()==HumanoidArm.RIGHT?1:-1;
        return new float[]{FactoryMotion.angle(step.keys(),t,1),
            sign*FactoryMotion.angle(step.keys(),t,2),sign*FactoryMotion.angle(step.keys(),t,3)};
    }
    @Override public boolean applyForgeHandTransform(PoseStack pose,LocalPlayer p,HumanoidArm arm,
            ItemStack stack,float partial,float equip,float swing) {
        if (arm!=p.getMainArm() || !stack.is(p.getMainHandItem().getItem()))return false;
        float[] r=angles(p,partial,swing);
        if(r==null)return false;
        int side=arm==HumanoidArm.RIGHT?1:-1;
        pose.translate(side*.56F,-.52F-equip*.6F,-.72F);
        pose.mulPose(Axis.ZP.rotation(r[2]));
        pose.mulPose(Axis.YP.rotation(r[1]));
        pose.mulPose(Axis.XP.rotation(r[0]));
        return true;
    }

    public static void apply(HumanoidModel<?> model, LivingEntity owner, float age) {
        if (!(owner instanceof Player p)) return;
        float partial=Math.max(0,Math.min(1,age-p.tickCount));
        float[] r=angles(p,partial,p.getAttackAnim(partial));
        if(r==null)return;
        var arm=p.getMainArm()==HumanoidArm.RIGHT?model.rightArm:model.leftArm;
        arm.xRot=-.42F+r[0]; arm.yRot=r[1]; arm.zRot=r[2];
    }
}
