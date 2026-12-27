package factory.mod_@ID@;

import java.util.List;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.*;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.*;
import net.minecraft.world.level.Level;

record FactorySkill(String type, float power, int cooldown, int cost, double radius, int angle) {
    static boolean cooling(Player p,Item item){
        @ROLE_COOL@
        return p.getCooldowns().isOnCooldown(item);
    }
    static void lock(Player p,Item item,int ticks){
        @ROLE_LOCK@
        if(ticks==0)p.getCooldowns().removeCooldown(item);
        else p.getCooldowns().addCooldown(item,ticks);
    }
    void tooltip(List<Component> lines) {
        lines.add(Component.translatable("skill."+FactoryMod.ID+"."+type, power, cooldown/20f).withColor(0x63dfbe));
    }

    InteractionResultHolder<ItemStack> cast(Level level, Player player, InteractionHand hand) {
        return cast(level,player,hand,null);
    }

    InteractionResultHolder<ItemStack> cast(Level level, Player player, InteractionHand hand,FactoryArts.Fx fx) {
        var stack = player.getItemInHand(hand);
        var item = stack.getItem();
        if (hand!=InteractionHand.MAIN_HAND || FactorySkill.cooling(player,item))
            return InteractionResultHolder.fail(stack);
        boolean heal = type.equals("heal");
        if (heal && player.getHealth()>=player.getMaxHealth()) return InteractionResultHolder.fail(stack);
        if (level instanceof ServerLevel server) {
            lock(player,item,cooldown);
            boolean launch=type.equals("launch"),slam=type.equals("slam");
            if(fx!=null)fx.emit(server,player,radius,angle);
            if(launch || slam) FactoryArts.impulse(player,launch?.58:-.7);
            if (heal) {
                player.heal(power);
                if(fx==null)server.sendParticles(ParticleTypes.HEART,player.getX(),player.getY()+1.6,player.getZ(),6,.4,.25,.4,0);
            } else {
                boolean arc = type.equals("sweep");
                var facing = player.getLookAngle().multiply(1,0,1).normalize();
                double minCos = Math.cos(Math.toRadians(angle/2.0));
                for (Mob target : server.getEntitiesOfClass(Mob.class,player.getBoundingBox().inflate(radius))) {
                    if (!(target instanceof Enemy) || !target.isAlive() || player.isAlliedTo(target)
                            || player.distanceToSqr(target)>radius*radius || !player.hasLineOfSight(target)) continue;
                    var direction = target.position().subtract(player.position()).multiply(1,0,1).normalize();
                    if (arc && facing.dot(direction)<minCos) continue;
                    if (target.hurt(player.damageSources().playerAttack(player),power)) {
                        if(launch || slam)FactoryArts.impulse(target,launch?.62:-.85);
                        if(fx==null)server.sendParticles(ParticleTypes.CRIT,target.getX(),target.getY()+1,target.getZ(),10,.3,.3,.3,.1);
                    }
                }
                if(fx==null)for(int i=0;i<24;i++) {
                    double degrees = arc ? player.getYRot()+angle*(i/23.0-.5) : 15*i;
                    double a = Math.toRadians(degrees);
                    server.sendParticles(ParticleTypes.END_ROD,player.getX()-radius*Math.sin(a),
                        player.getY()+.7,player.getZ()+radius*Math.cos(a),1,0,0,0,0);
                }
            }
            if (cost>0 && !player.getAbilities().instabuild) stack.hurtAndBreak(cost,player,EquipmentSlot.MAINHAND);
        }
        return InteractionResultHolder.sidedSuccess(stack,level.isClientSide());
    }

    Item make(boolean axe, Tier tier, Item.Properties props) {
        return axe ? new AxeItem(tier,props) {
            @Override public InteractionResultHolder<ItemStack> use(Level l,Player p,InteractionHand h) {
                return cast(l,p,h);
            }
            @Override public void appendHoverText(ItemStack s,TooltipContext c,List<Component> lines,TooltipFlag flag) {
                super.appendHoverText(s,c,lines,flag);
                tooltip(lines);
            }
        } : new SwordItem(tier,props) {
            @Override public InteractionResultHolder<ItemStack> use(Level l,Player p,InteractionHand h) {
                return cast(l,p,h);
            }
            @Override public void appendHoverText(ItemStack s,TooltipContext c,List<Component> lines,TooltipFlag flag) {
                super.appendHoverText(s,c,lines,flag);
                tooltip(lines);
            }
        };
    }
}
