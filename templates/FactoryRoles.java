package factory.mod_@ID@;

import com.google.gson.Gson;
import java.nio.charset.StandardCharsets;
import java.util.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.InteractionHand;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.entity.living.*;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

@EventBusSubscriber(modid=FactoryMod.ID)
final class FactoryRoles {
    record Node(String id,String name,String parent,int cost,String effect,int value) {}
    record Hud(String anchor,int x,int y,int width,int alpha,String color,
               boolean enabled,boolean health,boolean energy,boolean points,boolean cooldown) {}
    record Clip(int length,Map<String,float[][]> tracks) {}
    record Role(String id,String name,String color,int power,int guard,int switchTicks,int startPoints,
                int killsPerPoint,Node[] tree,Hud hud,Map<String,Clip> poses,Map<String,Integer> lengths,FactoryRelay.Profile battle) {
        String clip(String key){
            if(lengths!=null && lengths.containsKey(key))return key;
            return switch(key){
                case "entry" -> "attack";
                case "link" -> lengths!=null && !lengths.containsKey("ultimate")?"attack":"ultimate";
                default -> lengths!=null && !lengths.containsKey(key)?"idle":key;
            };
        }
        int duration(String key){return lengths==null?poses.get(clip(key)).length:lengths.get(clip(key));}
    }
    static final Gson GSON=new Gson();
    static Role read(String encoded) {
        return GSON.fromJson(new String(Base64.getDecoder().decode(encoded),StandardCharsets.UTF_8),Role.class);
    }
    static final Role[] ALL={@ROLE_DATA@};
    record Frame(int entity,int role,int points,int kills,int mask,int energy,int cap,int ult,int swap,
                 String action,long start,int window,int skill,int dodge,int entry,int link) {}
    record Action(String key,long at) {}
    private static final Map<Player,Action> MOVES=new WeakHashMap<>();
    private static final Map<Player,Frame> LAST=new WeakHashMap<>();
    static final Map<Player,Frame> CLIENT=new WeakHashMap<>();
    record Request(int expected,int node) implements CustomPacketPayload {
        static final Type<Request> TYPE=new Type<>(ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"role_request"));
        public Type<Request> type(){return TYPE;}
    }
    record Update(String json) implements CustomPacketPayload {
        static final Type<Update> TYPE=new Type<>(ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"role_update"));
        public Type<Update> type(){return TYPE;}
    }
    static void register(RegisterPayloadHandlersEvent event){
        var channel=event.registrar("2");
        channel.playToServer(Request.TYPE,StreamCodec.composite(ByteBufCodecs.VAR_INT,Request::expected,
            ByteBufCodecs.VAR_INT,Request::node,Request::new),(msg,ctx)->{
            var p=ctx.player();
            if(msg.expected==index(p)) {
                if(msg.node==-1)cycle(p);
                else learn(p,msg.node);
            }
            if(p instanceof ServerPlayer sp)sync(sp,false);
        });
        channel.playToClient(Update.TYPE,StreamCodec.composite(ByteBufCodecs.STRING_UTF8,Update::json,Update::new),
            (msg,ctx)->{
                Frame f=GSON.fromJson(msg.json,Frame.class);
                if(f.role>=-1 && f.role<ALL.length && ctx.player().level().getEntity(f.entity) instanceof Player p)
                    CLIENT.put(p,f);
            });
    }
    static CompoundTag child(CompoundTag t,String key){
        if(!t.contains(key,10))t.put(key,new CompoundTag());
        return t.getCompound(key);
    }
    static CompoundTag book(Player p){
        return child(child(p.getPersistentData(),Player.PERSISTED_NBT_TAG),FactoryMod.ID+":roles");
    }
    static int index(Player p){
        String id=book(p).getString("active");
        for(int i=0;i<ALL.length;i++)if(ALL[i].id.equals(id))return i;
        return -1;
    }
    static CompoundTag progress(Player p,Role r){
        var t=child(child(book(p),"profiles"),r.id);
        if(!t.contains("points",3))t.putInt("points",r.startPoints);
        return t;
    }
    static boolean known(CompoundTag t,String node){return t.getBoolean("skill:"+node);}
    static boolean learn(Player p,int n){
        int i=index(p);
        if(i<0 || !p.isAlive() || p.isSpectator() || n<0 || n>=ALL[i].tree.length)return false;
        var role=ALL[i];
        var node=role.tree[n];
        var save=progress(p,role);
        int points=save.getInt("points");
        if(known(save,node.id) || points<node.cost || !node.parent.isEmpty() && !known(save,node.parent))return false;
        save.putInt("points",points-node.cost);
        save.putBoolean("skill:"+node.id,true);
        return true;
    }
    static boolean cycle(Player p){
        var b=book(p);
        long now=p.level().getGameTime();
        if(!p.isAlive() || p.isSpectator() || p.isUsingItem() || now<b.getLong("ready"))return false;
        int old=index(p);
        boolean link=FactoryRelay.window(p)>0;
        int i=link?(old+1)%ALL.length:old+1;
        if(i>=ALL.length)i=-1;
        FactoryRelay.clear(p);
        @ROLE_CLEAR@
        MOVES.remove(p);
        b.putString("active",i<0?"":ALL[i].id);
        b.putLong("ready",now+(i<0?ALL[old]:ALL[i]).switchTicks);
        p.displayClientMessage(Component.literal(i<0?"◇ —":"◇ "+ALL[i].name),true);
        if(i>=0)FactoryRelay.enter(p,link);
        return true;
    }
    static boolean allowed(Player p,String effect){
        int i=index(p);
        if(i<0)return true;
        Role r=ALL[i];
        for(var node:r.tree)if(node.effect.equals(effect) && !known(progress(p,r),node.id)) {
            p.displayClientMessage(Component.literal("🔒 "+node.name),true);
            return false;
        }
        return true;
    }
    static int bonus(Player p,String key){
        int i=index(p);
        if(i<0)return 0;
        Role r=ALL[i];
        var t=progress(p,r);
        int total=key.equals("power")?r.power:key.equals("guard")?r.guard:0;
        for(var n:r.tree)if(n.effect.equals(key) && known(t,n.id))total+=n.value;
        return Math.min(key.equals("guard")?75:100,total);
    }
    static void kill(Player p) {
        int i=index(p);
        if(i<0 || !p.isAlive() || p.isSpectator())return;
        var r=ALL[i];
        var t=progress(p,r);
        FactoryRelay.open(p,"kill");
        int kills=t.getInt("kills")+1;
        if(kills>=r.killsPerPoint){
            kills=0;
            t.putInt("points",Math.min(999,t.getInt("points")+1));
        }
        t.putInt("kills",kills);
        int heal=bonus(p,"heal");
        if(heal>0)p.heal(heal);
    }
    @SubscribeEvent public static void defeated(LivingDeathEvent e){
        if(!e.getEntity().level().isClientSide() && e.getEntity() instanceof Enemy
            && e.getSource().getEntity() instanceof Player p && !p.isAlliedTo(e.getEntity()))kill(p);
    }
    @SubscribeEvent public static void damage(LivingIncomingDamageEvent e){
        if(e.getEntity().level().isClientSide())return;
        if(e.getEntity() instanceof Enemy && e.getSource().getEntity() instanceof Player p && !p.isAlliedTo(e.getEntity()))
            e.setAmount(e.getAmount()*(1+bonus(p,"power")/100f));
        if(e.getEntity() instanceof Player p && e.getSource().getEntity() instanceof Enemy)
            e.setAmount(e.getAmount()*(1-bonus(p,"guard")/100f));
    }
    static void signal(Player p,String action) {
        if(index(p)<0)return;
        MOVES.put(p,new Action(action,p.level().getGameTime()));
        if(p instanceof ServerPlayer sp)sync(sp,true);
    }
    static Frame snapshot(Player p){
        long now=p.level().getGameTime();
        int i=index(p),pts=0,kills=0,mask=0,energy=0,cap=0,ult=-1;
        var action=MOVES.get(p);
        if(i>=0) {
            var r=ALL[i];
            var t=progress(p,r);
            pts=t.getInt("points");kills=t.getInt("kills");
            for(int j=0;j<r.tree.length;j++)if(known(t,r.tree[j].id))mask|=1<<j;
            if(FactoryRelay.active(p)){
                energy=FactoryRelay.energy(p);cap=r.battle.capacity();
                ult=FactoryRelay.remaining(p,"ultimate");
            }
            @ROLE_METER@
            if(action!=null && !action.key.equals("charge") && now-action.at>=r.duration(action.key)){
                MOVES.remove(p);action=null;
            }
        }
        return new Frame(p.getId(),i,pts,kills,mask,energy,cap,ult,
            (int)Math.max(0,book(p).getLong("ready")-now),action==null?"":action.key,action==null?0:action.at,
            FactoryRelay.window(p),FactoryRelay.remaining(p,"skill"),FactoryRelay.remaining(p,"dodge"),
            FactoryRelay.remaining(p,"entry"),FactoryRelay.remaining(p,"link"));
    }
    static Update packet(Frame f,boolean owner){
        return new Update(GSON.toJson(owner?f:new Frame(f.entity,f.role,0,0,0,0,0,0,0,f.action,f.start,0,0,0,0,0)));
    }
    static void sync(ServerPlayer p,boolean force){
        var f=snapshot(p);
        var old=LAST.put(p,f);
        if(force || !f.equals(old))PacketDistributor.sendToPlayer(p,packet(f,true));
        if(force || old==null || old.role!=f.role || old.start!=f.start || !old.action.equals(f.action))
            PacketDistributor.sendToPlayersTrackingEntity(p,packet(f,false));
    }
    @SubscribeEvent public static void track(PlayerEvent.StartTracking e){
        if(e.getEntity() instanceof ServerPlayer observer && e.getTarget() instanceof ServerPlayer p)
            PacketDistributor.sendToPlayer(observer,packet(snapshot(p),false));
    }
    @SubscribeEvent public static void tick(PlayerTickEvent.Post e){
        if(e.getEntity() instanceof ServerPlayer p){
            FactoryRelay.tick(p);
            if(!p.isAlive() || p.isSpectator())MOVES.remove(p);
            if(p.tickCount%4==0)sync(p,p.tickCount%100==0);
        }
    }
}
