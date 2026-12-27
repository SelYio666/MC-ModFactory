package factory.mod_@ID@;

import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.effect.*;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.*;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.entity.player.AttackEntityEvent;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;

@EventBusSubscriber(modid=FactoryMod.ID)
final class FactoryActions {
    record Dodge(String name,int cost,int cooldown,double speed,int frames,int perfect,int refund,FactoryArts.Fx fx) {}
    record Charge(String name,int cost,int min,int full,float boost,FactorySkill skill,FactoryArts.Fx fx) {
        float power(int ticks) {
            float progress=Math.clamp((ticks-min)/(float)(full-min),0,1);
            return skill.power()*(1+(boost-1)*progress);
        }
    }
    record Ultimate(String name,int cost,int recovery,String buff,int duration,FactorySkill skill,FactoryArts.Fx fx) {}
    record Active(ItemStack stack,int start) {}
    static final int DODGE=0,BEGIN=1,END=2,ULT=3,CANCEL=4;
    private static final Map<Player,Active> HOLD=new WeakHashMap<>(),EVADE=new WeakHashMap<>();
    private static final Map<Player,Integer> REWARDED=new WeakHashMap<>();

    // Only intent and weapon identity travel from the client. Use server time for every window.
    record Intent(int action,int item) implements CustomPacketPayload {
        static final Type<Intent> TYPE=new Type<>(ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"action"));
        public Type<Intent> type(){return TYPE;}
    }
    static void register(RegisterPayloadHandlersEvent event) {
        event.registrar("1").playToServer(Intent.TYPE,StreamCodec.composite(
            ByteBufCodecs.VAR_INT,Intent::action,ByteBufCodecs.VAR_INT,Intent::item,Intent::new),(msg,ctx)->{
            var p=ctx.player();
            if(msg.action==CANCEL || BuiltInRegistries.ITEM.getId(p.getMainHandItem().getItem())==msg.item)
                input(p,msg.action);
        });
    }

    private static CompoundTag child(CompoundTag tag,String key) {
        if(!tag.contains(key,10))tag.put(key,new CompoundTag());
        return tag.getCompound(key);
    }
    static CompoundTag data(Player p,Item item) {
        @ROLE_BANK@
        var saved=child(p.getPersistentData(),Player.PERSISTED_NBT_TAG);
        return child(child(saved,FactoryMod.ID+":arts"),BuiltInRegistries.ITEM.getKey(item).toString());
    }

    static void reset(Player p) {
        HOLD.remove(p);EVADE.remove(p);REWARDED.remove(p);
        FactoryCombo.SERVER.remove(p);
    }
    static int duration(Player p,int ticks){return @ROLE_DURATION@;}
    static boolean charging(Player p) {return HOLD.containsKey(p);}
    private static void tell(Player p,String text){
        p.displayClientMessage(Component.literal(text).withColor(0x79e7d0),true);
    }
    static String status(Player p,FactoryArts a) {
        if(a.ultimate()==null)return "";
        var item=p.getMainHandItem().getItem();
        long remaining=data(p,item).getLong("ultimate")-p.level().getGameTime();
        return "  ✦ "+a.ultimate().name+" "+(remaining>0?(remaining+19)/20+"s":a.ultimate().cost+"◆");
    }

    static void tick(Player p,FactoryCombo combo) {
        var stack=p.getMainHandItem();
        var a=combo==null?null:combo.arts();
        if(!p.isAlive() || p.isSpectator() || a==null) {
            HOLD.remove(p);EVADE.remove(p);REWARDED.remove(p);
            return;
        }
        var active=EVADE.get(p);
        if(active!=null && (active.stack!=stack || a.dodge()==null || p.tickCount-active.start>=a.dodge().frames)) {
            EVADE.remove(p);REWARDED.remove(p);
        }
        var h=HOLD.get(p);
        if(h==null)return;
        int t=p.tickCount-h.start;
        Charge c=a.charge();
        if(h.stack!=stack || c==null || t>c.full+60 || p.isUsingItem()) {
            HOLD.remove(p);
            return;
        }
        if(t%4==0)tell(p,c.name+"  "+Math.min(t,c.full)+" / "+c.full+"  "+a.meter(p,stack.getItem()));
        if(t==c.full && p.level() instanceof ServerLevel world)c.fx.emit(world,p,1,90);
    }

    @SubscribeEvent public static void attack(AttackEntityEvent e) {
        if(charging(e.getEntity()))e.setCanceled(true);
    }
    @SubscribeEvent public static void evade(LivingIncomingDamageEvent e) {
        if(!(e.getEntity() instanceof Player p) || p.level().isClientSide() || !p.isAlive()
                || !(e.getSource().getEntity() instanceof LivingEntity attacker) || attacker==p
                || e.getSource().is(DamageTypeTags.BYPASSES_INVULNERABILITY))return;
        var active=EVADE.get(p);
        if(active==null || active.stack!=p.getMainHandItem())return;
        var item=active.stack.getItem();
        var a=FactoryCombo.ITEMS.get(item).arts();
        int t=p.tickCount-active.start;
        var d=a.dodge();
        if(t<0 || t>=d.frames)return;
        e.setCanceled(true);
        if(t<d.perfect && REWARDED.putIfAbsent(p,active.start)==null) {
            a.change(p,item,d.refund); @ROLE_PERFECT@
            tell(p,"✧ "+d.name+" +"+d.refund+a.meter(p,item));
        }
    }

    static boolean input(Player p,int action) {
        if(!(p.level() instanceof ServerLevel world))return false;
        if(action==CANCEL)return HOLD.remove(p)!=null;
        var stack=p.getMainHandItem();
        var item=stack.getItem();
        var combo=FactoryCombo.ITEMS.get(item);
        if(combo==null || combo.arts()==null || !p.isAlive() || p.isSpectator() || p.isUsingItem()) {
            HOLD.remove(p);
            return false;
        }
        var a=combo.arts();
        var tag=data(p,item);
        long now=world.getGameTime();
        @ROLE_GATE@
        if(action==DODGE && a.dodge()!=null) {
            var d=a.dodge();
            if(!p.onGround() || p.isPassenger() || p.isInWaterOrBubble() || p.getAbilities().flying
                    || now<tag.getLong("dodge") || !canPay(p,a,d.cost))return false;
            double yaw=Math.toRadians(p.getYRot()), speed=p.isShiftKeyDown()?-d.speed:d.speed;
            double x=-Math.sin(yaw)*speed,z=Math.cos(yaw)*speed;
            if(!world.noCollision(p,p.getBoundingBox().expandTowards(x,0,z)))return false;
            HOLD.remove(p);
            combo.clear(p);
            p.setDeltaMovement(x,p.getDeltaMovement().y,z);
            p.hurtMarked=true;
            a.change(p,item,-d.cost);
            tag.putLong("dodge",now+Math.max(d.frames+1,duration(p,d.cooldown)));
            EVADE.put(p,new Active(stack,p.tickCount));
            REWARDED.remove(p);
            d.fx.emit(world,p,1,100); @DODGE_POSE@
            tell(p,d.name+a.meter(p,item));
            return true;
        }
        Active h=action==END?HOLD.remove(p):null;
        if(FactorySkill.cooling(p,item) || charging(p))return false;
        if(action==BEGIN && a.charge()!=null && canPay(p,a,a.charge().cost)) {
            HOLD.put(p,new Active(stack,p.tickCount)); @CHARGE_POSE@
            tell(p,a.charge().name+" 0 / "+a.charge().full);
            return true;
        }
        if(action==END && a.charge()!=null && h!=null && h.stack==stack) {
            var c=a.charge();
            int elapsed=p.tickCount-h.start;
            if(elapsed<c.min || elapsed>c.full+60)return false;
            var s=c.skill;
            var hit=new FactorySkill(s.type(),c.power(elapsed),s.cooldown(),s.cost(),s.radius(),s.angle());
            return cast(p,combo,hit,c.fx,c.cost,c.name);
        }
        if(action==ULT && a.ultimate()!=null) {
            var u=a.ultimate();
            if(now<tag.getLong("ultimate")) {tell(p,status(p,a));return false;}
            if(!cast(p,combo,u.skill,u.fx,u.cost,u.name))return false;
            tag.putLong("ultimate",now+duration(p,u.recovery)); @ULTIMATE_POSE@
            var effect=switch(u.buff){
                case "strength" -> MobEffects.DAMAGE_BOOST;
                case "speed" -> MobEffects.MOVEMENT_SPEED;
                case "resistance" -> MobEffects.DAMAGE_RESISTANCE;
                default -> null;
            };
            if(effect!=null)p.addEffect(new MobEffectInstance(effect,u.duration,0));
            return true;
        }
        return false;
    }

    private static boolean canPay(Player p,FactoryArts a,int price) {
        int energy=a.energy(p,p.getMainHandItem().getItem());
        if(energy>=price)return true;
        tell(p,"◆ "+energy+" < "+price);
        return false;
    }

    private static boolean cast(Player p,FactoryCombo combo,FactorySkill skill,FactoryArts.Fx fx,int price,String name) {
        var a=combo.arts();
        var item=p.getMainHandItem().getItem();
        if(!canPay(p,a,price))return false;
        if(!skill.cast(p.level(),p,InteractionHand.MAIN_HAND,fx).getResult().consumesAction())return false;
        a.change(p,item,-price);
        combo.clear(p);
        p.swing(InteractionHand.MAIN_HAND,true);
        tell(p,name+a.meter(p,item));
        return true;
    }
}
