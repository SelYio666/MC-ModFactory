package factory.mod_@ID@;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.level.GameType;

final class FactorySmokeCombo {
    static void check(GameTestHelper t,String id,int count) {
        var p=t.makeMockPlayer(GameType.SURVIVAL);
        var item=BuiltInRegistries.ITEM.get(ResourceLocation.parse(id));
        var combo=FactoryCombo.ITEMS.get(item);
        t.assertTrue(combo!=null && combo.steps().length==count,id+" combo registration");
        p.setItemInHand(InteractionHand.MAIN_HAND,item.getDefaultInstance());
        var pos=t.absoluteVec(new net.minecraft.world.phys.Vec3(1,2,1));
        p.moveTo(pos.x,pos.y,pos.z,0,0);
        p.setOnGround(true);
        p.getAbilities().instabuild=true;
        p.getAttribute(Attributes.ATTACK_DAMAGE).setBaseValue(4);
        for (int i=0;i<count;i++) {
            var step=combo.steps()[i];
            var target=t.spawn(EntityType.COW,1f,2f,1.8f);
            target.getAttribute(Attributes.MAX_HEALTH).setBaseValue(100);
            target.setHealth(100);
            try {
                t.assertTrue(combo.next(p)==i,id+" wrong stage "+i);
                float f=p.getAttackStrengthScale(.5F);
                float expected=4*(.2F+f*f*.8F)*step.multiplier();
                p.attack(target);
                t.assertTrue(Math.abs(100-target.getHealth()-expected)<.001F,id+" stage damage "+i);
                t.assertTrue(combo.next(p)==(i+1)%count,id+" next hit");
                p.tickCount+=combo.window();
            } finally { target.discard(); }
        }
        var target=t.spawn(EntityType.COW,1f,2f,1.8f);
        try {
            p.attack(target);
            p.tickCount+=combo.window()+1;
            t.assertTrue(combo.next(p)==0,id+" timeout");
            p.getMainHandItem().hurtEnemy(target,p);
            p.setItemInHand(InteractionHand.MAIN_HAND,item.getDefaultInstance());
            t.assertTrue(combo.next(p)==0,id+" switch reset");
        } finally { target.discard();p.discard(); }
    }
}
