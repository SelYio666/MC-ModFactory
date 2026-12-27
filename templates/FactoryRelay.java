package factory.mod_@ID@;

import java.util.*;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import static factory.mod_@ID@.FactoryRoles.*;

@EventBusSubscriber(modid=FactoryMod.ID)
final class FactoryRelay {
    record Strike(boolean enabled,String name,int cost,int power,int radius,int cooldown,int delay,String particle){}
    record Profile(int capacity,int start,int regen,int gain,int cooldownPct,int window,String trigger,Strike entry,Strike link){}
    private record Window(int role,long until){}
    private record Pending(int role,long at,ServerLevel world,Strike move){}
    private static final Map<Player,Window> windows=new WeakHashMap<>();
    private static final Map<Player,Pending> attacks=new WeakHashMap<>();
    private static final Set<Player> striking=new HashSet<>();
    static Profile profile(Player p){
        int i=index(p);
        return i<0?null:ALL[i].battle();
    }
    static boolean active(Player p){return profile(p)!=null;}
    static CompoundTag bank(Player p){return child(progress(p,ALL[index(p)]),"battle");}
    static int energy(Player p){
        var tag=bank(p);
        var b=profile(p);
        return tag.contains("energy",3)?Math.clamp(tag.getInt("energy"),0,b.capacity):b.start;
    }
    static void change(Player p,int delta){
        bank(p).putInt("energy",Math.clamp(energy(p)+delta,0,profile(p).capacity));
    }
    static int duration(Player p,int ticks){
        var b=profile(p);
        return b==null?ticks:(ticks*b.cooldownPct+99)/100;
    }
    static int remaining(Player p,String key){
        return active(p)?(int)Math.clamp(bank(p).getLong(key)-p.level().getGameTime(),0,100000):0;
    }
    static int window(Player p){
        var w=windows.get(p);
        return w==null||index(p)!=w.role?0:(int)Math.max(0,w.until-p.level().getGameTime());
    }
    static void open(Player p,String trigger){
        var b=profile(p);
        if(b==null || !b.trigger.equals(trigger) || ALL.length<2 || !p.isAlive() || p.isSpectator()
            || striking.contains(p) || attacks.containsKey(p))return;
        int i=index(p);
        var next=ALL[(i+1)%ALL.length].battle();
        if(next==null || !next.link.enabled)return;
        windows.put(p,new Window(i,p.level().getGameTime()+b.window));
        p.displayClientMessage(Component.literal("↗ "+next.link.name+" · "+b.window+"t").withColor(0xffda82),true);
    }
    @SubscribeEvent public static void hit(LivingDamageEvent.Post e){
        if(e.getNewDamage()>0 && e.getSource().getEntity() instanceof Player p && !p.level().isClientSide()
           && e.getEntity() instanceof Enemy && !p.isAlliedTo(e.getEntity()))open(p,"hit");
    }
    static boolean enter(Player p,boolean link){
        var b=profile(p);
        if(b==null || !(p.level() instanceof ServerLevel world))return false;
        var s=link?b.link:b.entry;
        String key=link?"link":"entry";
        if(!s.enabled || remaining(p,key)>0 || energy(p)<s.cost){
            if(s.enabled)p.displayClientMessage(Component.literal(s.name+" · "+(remaining(p,key)>0?remaining(p,key)+"t":"◆ < "+s.cost)),true);
            return false;
        }
        long now=world.getGameTime();
        change(p,-s.cost);
        bank(p).putLong(key,now+s.cooldown);
        signal(p,key);
        p.displayClientMessage(Component.literal("✦ "+s.name).withColor(0xffda82),true);
        attacks.put(p,new Pending(index(p),now+s.delay,world,s));
        resolve(p);
        return true;
    }
    static void resolve(Player p){
        var q=attacks.get(p);
        if(q==null)return;
        if(!p.isAlive() || p.isSpectator() || q.world!=p.level() || index(p)!=q.role){clear(p);return;}
        if(q.world.getGameTime()<q.at)return;
        attacks.remove(p);
        var s=q.move;
        var w=q.world;
        var fx=switch(s.particle){
            case "flame" -> ParticleTypes.FLAME;
            case "soul" -> ParticleTypes.SOUL_FIRE_FLAME;
            case "crit" -> ParticleTypes.CRIT;
            default -> ParticleTypes.ELECTRIC_SPARK;
        };
        for(int i=0;i<32;i++){
            double a=Math.PI*i/16;
            w.sendParticles(fx,p.getX()+s.radius*Math.sin(a),p.getY()+.6,p.getZ()+s.radius*Math.cos(a),2,.08,.15,.08,.02);
        }
        striking.add(p);
        try{
            for(var target:w.getEntitiesOfClass(Mob.class,p.getBoundingBox().inflate(s.radius))){
                if(target instanceof Enemy && target.isAlive() && !p.isAlliedTo(target)
                   && p.distanceToSqr(target)<=s.radius*s.radius && p.hasLineOfSight(target))
                    target.hurt(p.damageSources().playerAttack(p),s.power);
            }
        }finally{striking.remove(p);}
    }
    static void clear(Player p){windows.remove(p);attacks.remove(p);}
    @SubscribeEvent public static void leave(PlayerEvent.PlayerLoggedOutEvent e){clear(e.getEntity());}
    @SubscribeEvent public static void travel(PlayerEvent.PlayerChangedDimensionEvent e){clear(e.getEntity());}
    static void tick(Player p){
        if(!p.isAlive() || p.isSpectator()){clear(p);return;}
        if(active(p) && p.tickCount%20==0)change(p,profile(p).regen);
        resolve(p);
    }
}
