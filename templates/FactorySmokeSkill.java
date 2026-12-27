package factory.mod_@ID@;

import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.level.GameType;

final class FactorySmokeSkill {
    static void check(GameTestHelper t, String id, FactorySkill skill) {
        var p = t.makeMockPlayer(GameType.SURVIVAL);
        var item = BuiltInRegistries.ITEM.get(ResourceLocation.parse(id));
        var stack = item.getDefaultInstance();
        p.setItemInHand(InteractionHand.MAIN_HAND,stack);
        var pos = t.absoluteVec(new net.minecraft.world.phys.Vec3(1,2,1));
        p.moveTo(pos.x,pos.y,pos.z,0,0);
        p.setHealth(8);
        var front = t.spawn(EntityType.ZOMBIE,1f,2f,1.8f);
        var rear = t.spawn(EntityType.ZOMBIE,1f,2f,0.2f);
        var cow = t.spawn(EntityType.COW,1f,2f,1.6f);
        front.setPos(pos.add(0,0,.8));
        rear.setPos(pos.add(0,0,-.8));
        try {
            boolean heal = skill.type().equals("heal");
            var result = skill.cast(t.getLevel(),p,InteractionHand.MAIN_HAND);
            t.assertTrue(result.getResult().consumesAction() && FactorySkill.cooling(p,item),id+" cast");
            t.assertTrue((front.getHealth()<front.getMaxHealth())==!heal
                && (rear.getHealth()<rear.getMaxHealth())==skill.type().equals("pulse")
                && cow.getHealth()==cow.getMaxHealth() && (p.getHealth()>8)==heal, id+" targets");
            t.assertTrue(stack.isEmpty() || stack.getDamageValue()==skill.cost(),id+" durability");
            if(!stack.isEmpty()) {
                var again = skill.cast(t.getLevel(),p,InteractionHand.MAIN_HAND);
                t.assertTrue(!again.getResult().consumesAction(), id+" cooldown");
            }
        } finally {
            front.discard(); rear.discard(); cow.discard(); p.discard();
        }
    }
}
