package factory.mod_@ID@;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.level.GameType;

final class FactorySmokeArts {
    static void check(GameTestHelper t,String id,FactorySkill base) {
        var p=t.makeMockPlayer(GameType.SURVIVAL);
        var item=BuiltInRegistries.ITEM.get(ResourceLocation.parse(id));
        var combo=FactoryCombo.ITEMS.get(item);
        var a=combo.arts();
        var hand=InteractionHand.MAIN_HAND;
        p.setItemInHand(hand,item.getDefaultInstance());
        p.getAbilities().instabuild=true;
        var pos=t.absoluteVec(new net.minecraft.world.phys.Vec3(1,10,1));
        p.moveTo(pos.x,pos.y,pos.z,0,0);
        p.setOnGround(true);
        var enemy=t.spawn(EntityType.ZOMBIE,1f,10f,1.8f);
        enemy.setPos(pos.add(0,0,.8));
        try {
            // A solid ceiling immediately above the head must cancel upward motion.
            p.moveTo(pos.x,pos.y-9,pos.z,0,0);
            var ceiling=p.blockPosition().above(2);
            var world=t.getLevel();
            var previous=world.getBlockState(ceiling);
            try {
                world.setBlockAndUpdate(ceiling,net.minecraft.world.level.block.Blocks.STONE.defaultBlockState());
                FactoryArts.impulse(p,.58);
                t.assertTrue(p.getDeltaMovement().y==0,id+" ceiling");
            } finally {
                world.setBlockAndUpdate(ceiling,previous);
                p.moveTo(pos.x,pos.y,pos.z,0,0);
                p.setOnGround(true);
            }
            t.assertTrue(a.energy(p,item)==a.start(),id+" initial energy");
            a.change(p,item,-a.capacity());
            p.tickCount=20;
            FactoryArts.tick(p,combo);
            t.assertTrue(a.energy(p,item)==a.regen(),id+" regen");
            a.change(p,item,a.capacity());
            t.assertTrue(a.energy(p,item)==a.capacity(),id+" cap");
            p.setShiftKeyDown(true);
            var rule=a.pick(p,combo);
            int price=rule==null?a.cost():rule.cost();
            var skill=rule==null?base:rule.skill();
            p.setHealth(8);
            if(price>0) {
                a.change(p,item,-a.capacity());
                var failed=p.getMainHandItem().use(t.getLevel(),p,hand);
                t.assertTrue(!failed.getResult().consumesAction() && !FactorySkill.cooling(p,item)
                    && a.energy(p,item)==0,id+" refused cast");
                a.change(p,item,a.capacity());
            }
            var result=p.getMainHandItem().use(t.getLevel(),p,hand);
            t.assertTrue(result.getResult().consumesAction() && a.energy(p,item)==a.capacity()-price,id+" payment");
            if(skill.type().equals("launch"))t.assertTrue(p.getDeltaMovement().y>0 && enemy.getDeltaMovement().y>0,id+" launch "+p.getDeltaMovement()+" "+enemy.getDeltaMovement()+" hp "+enemy.getHealth());
            p.getMainHandItem().use(t.getLevel(),p,hand);
            t.assertTrue(a.energy(p,item)==a.capacity()-price,id+" cooldown double payment");
            p.setShiftKeyDown(false);
            if(a.air()!=null) {
                p.setOnGround(false);
                a.change(p,item,-a.capacity());
                int offset=combo.steps().length;
                for(int i=0;i<a.air().steps().length;i++) {
                    var victim=t.spawn(EntityType.COW,1f,10f,1.8f);
                    try {
                        t.assertTrue(combo.next(p)==offset+i,id+" air stage "+i);
                        victim.setPos(pos.add(0,0,.8));
                        p.attack(victim);
                        t.assertTrue(combo.last(p)==offset+i && a.energy(p,item)==Math.min(a.capacity(),a.gain()*(i+1)),id+" air hit");
                        t.assertTrue((p.getDeltaMovement().y<0)==(i+1==a.air().steps().length),id+" finisher");
                        if(a.branches().length>0 && a.branches()[0].trigger().equals("aerial") && a.branches()[0].value()==i+1)
                            t.assertTrue(a.pick(p,combo)==a.branches()[0],id+" air branch");
                    } finally { victim.discard(); }
                }
                p.setOnGround(true);
                t.assertTrue(combo.last(p)==-1 && combo.next(p)==0,id+" landing");
            }
            System.out.println("FACTORY_ARTS_PASS "+id);
        } finally { enemy.discard(); p.discard(); }
    }
}
