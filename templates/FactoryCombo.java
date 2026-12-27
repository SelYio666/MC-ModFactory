package factory.mod_@ID@;

import java.util.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.*;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.level.Level;
import net.minecraft.network.chat.Component;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;

@EventBusSubscriber(modid=FactoryMod.ID)
record FactoryCombo(int window, Step[] steps, FactoryArts arts) {
    record Step(int length, float multiplier, float[][] keys) {}
    record State(ItemStack stack,int start,int stage) {}
    static final Map<Item, FactoryCombo> ITEMS = new IdentityHashMap<>();
    static final Map<Player, State> SERVER = new WeakHashMap<>();
    static final Map<Player, State> CLIENT = new WeakHashMap<>();

    // Clients receive only a confirmed stage. No damage value is sent by a client.
    record Hit(int entity,int weapon,int stage) implements CustomPacketPayload {
        static final Type<Hit> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"hit"));
        @Override public Type<Hit> type() { return TYPE; }
    }
    static void register(RegisterPayloadHandlersEvent event) {
        event.registrar("1").playToClient(Hit.TYPE, StreamCodec.composite(
            ByteBufCodecs.VAR_INT,Hit::entity,ByteBufCodecs.VAR_INT,Hit::weapon,
            ByteBufCodecs.VAR_INT,Hit::stage,Hit::new), (h,ctx) -> {
            if (ctx.player().level().getEntity(h.entity) instanceof Player player) {
                var stack=player.getMainHandItem();
                var combo=ITEMS.get(stack.getItem());
                if (combo!=null && BuiltInRegistries.ITEM.getId(stack.getItem())==h.weapon
                        && h.stage>=0 && h.stage<combo.total())
                    CLIENT.put(player,new State(stack,player.tickCount,h.stage));
            }
        });
    }

    @SubscribeEvent
    public static void tick(PlayerTickEvent.Post event) {
        Player p=event.getEntity();
        boolean client=p.level().isClientSide();
        var states=client?CLIENT:SERVER;
        var state=states.get(p);
        var current=p.getMainHandItem();
        var combo=ITEMS.get(current.getItem());
        if (!client) FactoryArts.tick(p,combo);
        if (state==null) return;
        if (!p.isAlive() || combo==null || current.getItem()!=state.stack.getItem()
                || (!client && current!=state.stack)
                || (client ? p.tickCount-state.start>combo.step(state.stage).length : combo.last(p)<0))
            states.remove(p);
    }

    int total() { return steps.length+(arts==null || arts.air()==null?0:arts.air().steps().length); }
    Step step(int n) { return n<steps.length?steps[n]:arts.air().steps()[n-steps.length]; }
    boolean inAir(Player p) { return total()>steps.length && FactoryArts.airborne(p); }
    void clear(Player p) { SERVER.remove(p); }

    int last(Player p) {
        State s=SERVER.get(p);
        if (s==null || s.stack!=p.getMainHandItem() || (s.stage>=steps.length)!=inAir(p))return -1;
        int limit=s.stage<steps.length?window:arts.air().window();
        return p.tickCount-s.start>limit?-1:s.stage;
    }

    int next(Player p) {
        int stage=last(p);
        if(inAir(p))return stage<0 || stage+1>=total()?steps.length:stage+1;
        return (stage+1)%steps.length;
    }

    private float bonus(Entity target,float base,DamageSource source) {
        if (source.getEntity() instanceof Player p && !p.level().isClientSide()
                && target instanceof LivingEntity && ITEMS.get(p.getMainHandItem().getItem())==this)
            return base*(step(next(p)).multiplier-1);
        return 0;
    }

    private void landed(ItemStack stack, LivingEntity owner, LivingEntity victim) {
        if (owner instanceof Player p && !p.level().isClientSide() && p.getMainHandItem()==stack) {
            int stage=next(p);
            SERVER.put(p,new State(stack,p.tickCount,stage));
            if(arts!=null)arts.hit(p,victim,stage-steps.length);
            if (p instanceof ServerPlayer sp) {
                PacketDistributor.sendToPlayersTrackingEntityAndSelf(sp,
                    new Hit(p.getId(),BuiltInRegistries.ITEM.getId(stack.getItem()),stage));
                int offset=stage>=steps.length?steps.length:0;
                int length=offset==0?steps.length:total()-offset;
                sp.displayClientMessage(Component.translatable("combo."+FactoryMod.ID+"."+
                    BuiltInRegistries.ITEM.getKey(stack.getItem()).getPath()+"."+stage,stage+1-offset,length)
                    .append(arts==null?"":arts.meter(p,stack.getItem())),true);
            }
        }
    }

    Item create(boolean axe,Tier tier,Item.Properties props,FactorySkill skill) {
        Item item=axe?new AxeItem(tier,props) {
            @Override public float getAttackDamageBonus(Entity target,float base,DamageSource source) {
                return bonus(target,base,source);
            }
            @Override public boolean hurtEnemy(ItemStack s,LivingEntity victim,LivingEntity owner) {
                landed(s,owner,victim);
                return super.hurtEnemy(s,victim,owner);
            }
            @Override public InteractionResultHolder<ItemStack> use(Level l,Player p,InteractionHand h) {
                return arts!=null?arts.use(FactoryCombo.this,skill,l,p,h):skill==null?super.use(l,p,h):skill.cast(l,p,h);
            }
            @Override public void appendHoverText(ItemStack s,TooltipContext c,List<Component> lines,TooltipFlag f) {
                super.appendHoverText(s,c,lines,f);
                if(skill!=null)skill.tooltip(lines);
            }
        }:new SwordItem(tier,props) {
            @Override public float getAttackDamageBonus(Entity target,float base,DamageSource source) {
                return bonus(target,base,source);
            }
            @Override public boolean hurtEnemy(ItemStack s,LivingEntity victim,LivingEntity owner) {
                landed(s,owner,victim);
                return super.hurtEnemy(s,victim,owner);
            }
            @Override public InteractionResultHolder<ItemStack> use(Level l,Player p,InteractionHand h) {
                return arts!=null?arts.use(FactoryCombo.this,skill,l,p,h):skill==null?super.use(l,p,h):skill.cast(l,p,h);
            }
            @Override public void appendHoverText(ItemStack s,TooltipContext c,List<Component> lines,TooltipFlag f) {
                super.appendHoverText(s,c,lines,f);
                if(skill!=null)skill.tooltip(lines);
            }
        };
        ITEMS.put(item,this);
        return item;
    }
}
