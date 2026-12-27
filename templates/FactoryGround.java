package factory.mod_@ID@;

import java.lang.ref.WeakReference;
import java.util.WeakHashMap;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.AABB;

/** Client render-thread cache. Values never hold the player or its level alive. */
final class FactoryGround {
    private static final WeakHashMap<Player, Sample> CACHE = new WeakHashMap<>();
    private record Sample(WeakReference<Player> owner,long tick, BlockPos pos, FactoryTerrain terrain) {}

    static FactoryTerrain sample(Player player) {
        var level=player.level();
        var pos=player.blockPosition();
        long tick=level.getGameTime();
        Sample last=CACHE.get(player);
        // Entity.equals compares numeric IDs, which can recur across levels.
        if (last!=null && last.owner.get()!=player) { CACHE.remove(player); last=null; }
        if (last!=null && last.tick==tick && pos.equals(last.pos)) return last.terrain;

        // Level.getChunkForCollisions queries existing chunks with create=false.
        // Each shape is already in world space and respects the entity's collision context.
        int x=pos.getX(), y=pos.getY(), z=pos.getZ();
        var region=new AABB(x-3,y-2,z-3,x+4,y+4,z+4);
        var builder=new FactoryTerrain.Builder(player.getX(),player.getY()+.9,player.getZ());
        for (var shape:level.getBlockCollisions(player,region)) shape.forAllBoxes(builder::add);
        FactoryTerrain terrain=builder.finish(last==null ? null : last.terrain);
        CACHE.put(player,new Sample(new WeakReference<>(player),tick,pos.immutable(),terrain));
        return terrain;
    }

    static void clear() { CACHE.clear(); }
}
