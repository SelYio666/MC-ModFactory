package factory.mod_@ID@;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.level.GameType;
import static factory.mod_@ID@.FactoryActions.*;

final class FactorySmokeActions {
    static void check(GameTestHelper t,String id) {
        var p=t.makeMockPlayer(GameType.SURVIVAL);
        var other=t.makeMockPlayer(GameType.SURVIVAL);
        var item=BuiltInRegistries.ITEM.get(ResourceLocation.parse(id));
        var combo=FactoryCombo.ITEMS.get(item);
        var a=combo.arts();
        var pos=t.absoluteVec(new net.minecraft.world.phys.Vec3(1,10,1));
        p.moveTo(pos.x,pos.y,pos.z,0,0);
        p.setItemInHand(InteractionHand.MAIN_HAND,item.getDefaultInstance());
        p.getAbilities().instabuild=true;
        p.setOnGround(true);
        try {
            a.change(p,item,a.start()==0?a.capacity():-a.capacity());
            int stored=a.energy(p,item);
            var nbt=p.saveWithoutId(new CompoundTag());
            other.load(nbt);
            t.assertTrue(a.energy(other,item)==(a.saves()?stored:a.start()),id+" NBT roundtrip");
            if(a.saves()){
                data(other,item).putInt("energy",9999);
                t.assertTrue(a.energy(other,item)==a.capacity(),id+" clamp");
            }
            a.change(p,item,a.capacity());
            if(a.dodge()!=null) {
                var d=a.dodge();
                var enemy=t.spawn(EntityType.ZOMBIE,1f,10f,2f);
                enemy.setPos(pos.add(0,0,2));
                try {
                    t.assertTrue(input(p,DODGE) && !input(p,DODGE),id+" dodge and cooldown");
                    t.assertTrue(Math.abs(p.getDeltaMovement().z-d.speed())<.001,id+" dodge movement");
                    float hp=p.getHealth();
                    p.hurt(p.damageSources().mobAttack(enemy),2);
                    p.hurt(p.damageSources().mobAttack(enemy),2);
                    int gain=d.perfect()==0?0:d.refund();
                    t.assertTrue(p.getHealth()==hp && a.energy(p,item)==Math.min(a.capacity(),a.capacity()-d.cost()+gain),
                        id+" protected with single refund");
                    p.tickCount+=d.frames();
                    p.hurt(p.damageSources().mobAttack(enemy),2);
                    t.assertTrue(p.getHealth()<hp,id+" dodge end");
                } finally {enemy.discard();}
            }
            if(a.charge()!=null) {
                var c=a.charge();
                a.change(p,item,a.capacity());
                t.assertTrue(input(p,BEGIN) && !input(p,END) && a.energy(p,item)==a.capacity(),id+" early release");
                t.assertTrue(input(p,BEGIN),id+" begin");
                p.tickCount+=c.full();
                p.setItemInHand(InteractionHand.MAIN_HAND,item.getDefaultInstance());
                t.assertTrue(!input(p,END) && a.energy(p,item)==a.capacity(),id+" cancel on switch");
                t.assertTrue(input(p,BEGIN),id+" restart");
                p.tickCount+=c.full();
                var cow=t.spawn(EntityType.COW,1f,10f,1.8f);
                var target=t.spawn(EntityType.ZOMBIE,1f,10f,1.8f);
                target.setPos(pos.add(0,0,.8));
                try {
                    t.assertTrue(input(p,END) && !input(p,END) && a.energy(p,item)==a.capacity()-c.cost(),id+" charge pay");
                    t.assertTrue(target.getHealth()<target.getMaxHealth() && cow.getHealth()==cow.getMaxHealth(),id+" charge target");
                    t.assertTrue(Math.abs(c.power(c.full())-c.skill().power()*c.boost())<.001,id+" full power");
                } finally {target.discard();cow.discard();}
                FactorySkill.lock(p,item,0);
            }
            if(a.ultimate()!=null) {
                var u=a.ultimate();
                if(u.cost()>0) {
                    a.change(p,item,-a.capacity());
                    t.assertTrue(!input(p,ULT) && !FactorySkill.cooling(p,item),id+" refuse");
                }
                a.change(p,item,a.capacity());
                p.setHealth(5);
                t.assertTrue(input(p,ULT) && a.energy(p,item)==a.capacity()-u.cost(),id+" ultimate");
                FactorySkill.lock(p,item,0);
                a.change(p,item,a.capacity());
                t.assertTrue(!input(p,ULT) && data(p,item).getLong("ultimate")==p.level().getGameTime()+u.recovery(),
                    id+" separate cooldown");
            }
            System.out.println("FACTORY_ACTIONS_PASS "+id);
        } finally {p.discard();other.discard();}
    }
}
