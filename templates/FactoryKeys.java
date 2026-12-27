package factory.mod_@ID@;

import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.*;
import net.neoforged.neoforge.client.settings.KeyConflictContext;
import net.neoforged.neoforge.network.PacketDistributor;
import org.lwjgl.glfw.GLFW;

@EventBusSubscriber(modid=FactoryMod.ID,value=Dist.CLIENT)
public final class FactoryKeys {
    private static KeyMapping dodge,charge,ultimate;
    private static Item held;
    private static KeyMapping add(RegisterKeyMappingsEvent e,String label,int code) {
        String prefix="key."+FactoryMod.ID+".";
        var key=new KeyMapping(prefix+label,KeyConflictContext.IN_GAME,InputConstants.Type.KEYSYM,code,prefix+"category");
        e.register(key);
        return key;
    }
    @SubscribeEvent public static void register(RegisterKeyMappingsEvent e) {
        dodge=add(e,"dodge",GLFW.GLFW_KEY_V);
        charge=add(e,"charge",GLFW.GLFW_KEY_C);
        ultimate=add(e,"ultimate",GLFW.GLFW_KEY_G);
    }
    private static void send(int action,Item item) {
        PacketDistributor.sendToServer(new FactoryActions.Intent(action,BuiltInRegistries.ITEM.getId(item)));
    }
    @SubscribeEvent public static void post(ClientTickEvent.Post e) {
        if(dodge==null)return;
        var mc=Minecraft.getInstance();
        var p=mc.player;
        if(p==null){held=null;return;}
        var item=p.getMainHandItem().getItem();
        var combo=FactoryCombo.ITEMS.get(item);
        var a=combo==null?null:combo.arts();
        boolean play=mc.screen==null && mc.isWindowActive() && p.isAlive() && !p.isSpectator() && a!=null;
        if(held!=null && (!play || held!=item || !charge.isDown())) {
            send(play && held==item?FactoryActions.END:FactoryActions.CANCEL,held);
            held=null;
        }
        while(dodge.consumeClick())if(play && a.dodge()!=null){send(FactoryActions.DODGE,item);held=null;}
        while(charge.consumeClick())if(play && held==null && a.charge()!=null && charge.isDown()){
            send(FactoryActions.BEGIN,item);held=item;
        }
        while(ultimate.consumeClick())if(play && a.ultimate()!=null)send(FactoryActions.ULT,item);
    }
}
