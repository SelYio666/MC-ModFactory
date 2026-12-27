package factory.mod_@ID@;

import java.util.*;
import java.nio.charset.StandardCharsets;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.*;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.*;
import net.minecraft.world.level.Level;

record FactoryArts(int capacity,int start,int gain,int regen,int cost,Fx fx,Air air,Branch[] branches,
                   Boolean persist,FactoryActions.Dodge dodge,FactoryActions.Charge charge,FactoryActions.Ultimate ultimate) {
    record Air(int window,FactoryCombo.Step[] steps) {}
    record Branch(String name,String trigger,int value,int cost,FactorySkill skill,Fx fx) {}
    // Session-only mode remains available for creators who prefer a death reset.
    private static final Map<Player,Map<Item,Integer>> ENERGY=new WeakHashMap<>();

    static FactoryArts read(String encoded) {
        var json=new String(Base64.getDecoder().decode(encoded),StandardCharsets.UTF_8);
        return new com.google.gson.Gson().fromJson(json,FactoryArts.class);
    }

    record Fx(String shape,String particle,int count) {
        void emit(ServerLevel level,Player p,double radius,int angle) {
            var kind=switch(particle) {
                case "flame" -> ParticleTypes.FLAME;
                case "soul" -> ParticleTypes.SOUL_FIRE_FLAME;
                case "snow" -> ParticleTypes.SNOWFLAKE;
                case "spark" -> ParticleTypes.ELECTRIC_SPARK;
                default -> ParticleTypes.END_ROD;
            };
            for(int i=0;i<count;i++) {
                double u=i/(count-1.0),r=radius==0?1:radius,y=.8;
                double a=i*Math.PI*2/count;
                if(shape.equals("arc")) a=Math.toRadians(p.getYRot()+(angle==0?120:angle)*(u-.5));
                if(shape.equals("helix")) { a=u*4*Math.PI; y=.15+2.2*u; r*=.55; }
                level.sendParticles(kind,p.getX()-r*Math.sin(a),p.getY()+y,p.getZ()+r*Math.cos(a),1,0,0,0,0);
            }
        }
    }

    static boolean airborne(Player p) {
        return !p.onGround() && !p.isInWaterOrBubble() && !p.isInLava() && !p.isPassenger()
            && !p.getAbilities().flying && !p.isFallFlying() && !p.onClimbable();
    }

    boolean saves() { return !Boolean.FALSE.equals(persist); }

    int energy(Player p,Item item) {
        @ROLE_ENERGY@
        if(saves()) {
            var tag=FactoryActions.data(p,item);
            return tag.contains("energy",3)?Math.clamp(tag.getInt("energy"),0,capacity):start;
        }
        var map=ENERGY.get(p);
        return map==null?start:map.getOrDefault(item,start);
    }

    void change(Player p,Item item,int delta) {
        @ROLE_PAY@
        int next=Math.clamp(energy(p,item)+delta,0,capacity);
        if(saves()) {
            FactoryActions.data(p,item).putInt("energy",next);
            return;
        }
        ENERGY.computeIfAbsent(p,k->new IdentityHashMap<>()).put(item,next);
    }

    String meter(Player p,Item item) {
        return "  ◆ "+energy(p,item)+" / "+@ROLE_CAP@;
    }

    static void tick(Player p,FactoryCombo combo) {
        FactoryActions.tick(p,combo);
        if(!p.isAlive()) { ENERGY.remove(p); return; }
        if(combo==null || combo.arts()==null || p.tickCount%20!=0) return;
        var a=combo.arts();
        var item=p.getMainHandItem().getItem();
        @ROLE_TICK@a.change(p,item,a.regen);
        if(FactoryActions.charging(p))return;
        var b=a.pick(p,combo);
        p.displayClientMessage(Component.literal((b==null?"":b.name)+a.meter(p,item)+FactoryActions.status(p,a)).withColor(0x60e5cb),true);
    }

    static void impulse(LivingEntity target,double y) {
        if(y>0 && !target.level().noCollision(target,target.getBoundingBox().expandTowards(0,y,0)))return;
        var v=target.getDeltaMovement();
        target.setDeltaMovement(v.x,y,v.z);
        target.hurtMarked=true;
    }

    void hit(Player p,LivingEntity victim,int airIndex) {
        change(p,p.getMainHandItem().getItem(),(@ROLE_HIT@gain)@ROLE_GAIN@);
        if(airIndex<0)return;
        boolean finisher=airIndex==air.steps.length-1;
        impulse(p,finisher?-.45:.23);
        if(victim instanceof Mob && victim.isAlive())impulse(victim,finisher?-.72:.28);
    }

    Branch pick(Player p,FactoryCombo combo) {
        int last=combo.last(p);
        int ground=combo.steps().length;
        for(var b:branches) {
            boolean match=switch(b.trigger) {
                case "sneak" -> p.isShiftKeyDown() && p.onGround();
                case "airborne" -> airborne(p);
                case "after" -> p.onGround() && last==b.value-1;
                case "aerial" -> airborne(p) && last==ground+b.value-1;
                case "charged" -> energy(p,p.getMainHandItem().getItem())>=b.value;
                default -> false;
            };
            if(match)return b;
        }
        return null;
    }

    InteractionResultHolder<ItemStack> use(FactoryCombo combo,FactorySkill base,Level level,Player p,InteractionHand hand) {
        var stack=p.getItemInHand(hand);
        var item=stack.getItem();
        if(hand!=InteractionHand.MAIN_HAND || FactorySkill.cooling(p,item))
            return InteractionResultHolder.fail(stack);
        if(level.isClientSide())return InteractionResultHolder.success(stack);
        if(FactoryActions.charging(p))return InteractionResultHolder.fail(stack);
        var b=pick(p,combo);
        int price=b==null?cost:b.cost;
        if(energy(p,item)<price) {
            p.displayClientMessage(Component.literal("◆ "+energy(p,item)+" < "+price).withColor(0xff9860),true);
            return InteractionResultHolder.fail(stack);
        }
        var skill=b==null?base:b.skill;
        var result=skill.cast(level,p,hand,b==null?fx:b.fx);
        if(result.getResult().consumesAction()) {
            change(p,item,-price);
            combo.clear(p);
            p.displayClientMessage(Component.literal((b==null?"":b.name)+meter(p,item)).withColor(0x60e5cb),true);
        }
        return result;
    }
}
