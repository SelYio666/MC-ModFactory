package factory.mod_@ID@;

import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.*;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.*;
import net.neoforged.neoforge.client.settings.KeyConflictContext;
import net.neoforged.neoforge.network.PacketDistributor;
import org.lwjgl.glfw.GLFW;
import static factory.mod_@ID@.FactoryRoles.*;

@EventBusSubscriber(modid=FactoryMod.ID,value=Dist.CLIENT)
public final class FactoryRoleClient {
    static KeyMapping swap,tree;
    @SubscribeEvent public static void keys(RegisterKeyMappingsEvent e){
        String k="key."+FactoryMod.ID+".";
        swap=new KeyMapping(k+"swap",KeyConflictContext.IN_GAME,InputConstants.Type.KEYSYM,GLFW.GLFW_KEY_Y,k+"category");
        tree=new KeyMapping(k+"tree",KeyConflictContext.IN_GAME,InputConstants.Type.KEYSYM,GLFW.GLFW_KEY_K,k+"category");
        e.register(swap);e.register(tree);
    }
    @SubscribeEvent public static void post(ClientTickEvent.Post e){
        var mc=Minecraft.getInstance();
        if(mc.player==null || swap==null)return;
        var f=CLIENT.get(mc.player);
        int i=f==null?-1:f.role();
        while(swap.consumeClick())if(mc.screen==null)PacketDistributor.sendToServer(new Request(i,-1));
        while(tree.consumeClick())if(mc.screen==null){
            if(i<0)mc.player.displayClientMessage(Component.translatable("role."+FactoryMod.ID+".select",swap.getTranslatedKeyMessage()),true);
            else mc.setScreen(new Talents(i));
        }
    }

    public static ResourceLocation skin(Player p) {
        var f=CLIENT.get(p);
        return f==null || f.role()<0?null:ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,
            "textures/characters/"+ALL[f.role()].id()+".png");
    }
    static void part(ModelPart part,Clip clip,String name,float t,boolean head){
        var keys=clip.tracks().get(name);
        if(keys==null)return;
        float x=FactoryMotion.angle(keys,t,1),y=FactoryMotion.angle(keys,t,2);
        part.xRot=head?part.xRot+x:x;
        part.yRot=head?part.yRot+y:y;
        part.zRot=FactoryMotion.angle(keys,t,3);
    }
    public static void pose(PlayerModel<?> model,LivingEntity entity,float weight,float age){
        if(!(entity instanceof Player p) || p.isSleeping() || p.isPassenger() || p.isFallFlying()
            || p.isSwimming() || p.isCrouching() || p.isUsingItem())return;
        var f=CLIENT.get(p);
        if(f==null || f.role()<0)return;
        var poses=ALL[f.role()].poses();
        float partial=Math.clamp(age-p.tickCount,0f,1f);
        String key=weight>.05f?"walk":"idle";
        float time=age%poses.get(key).length();
        if(p.swinging){
            key="attack";time=p.getAttackAnim(partial)*poses.get(key).length();
        }
        if(!f.action().isEmpty()) {
            var move=ALL[f.role()].clip(f.action());
            var clip=poses.get(move);
            float at=(float)(p.level().getGameTime()-f.start())+partial;
            if(clip!=null && (at<clip.length() || f.action().equals("charge"))){
                key=move;time=Math.clamp(at,0f,(float)clip.length());
            }
        }
        var clip=poses.get(key);
        part(model.head,clip,"head",time,true);
        part(model.body,clip,"body",time,false);
        part(model.rightArm,clip,"right_arm",time,false);
        part(model.leftArm,clip,"left_arm",time,false);
        part(model.rightLeg,clip,"right_leg",time,false);
        part(model.leftLeg,clip,"left_leg",time,false);
        model.hat.copyFrom(model.head);model.jacket.copyFrom(model.body);
        model.rightSleeve.copyFrom(model.rightArm);model.leftSleeve.copyFrom(model.leftArm);
        model.rightPants.copyFrom(model.rightLeg);model.leftPants.copyFrom(model.leftLeg);
    }

    static int tint(String color){return 0xff000000|Integer.parseInt(color.substring(1),16);}
    static void bar(GuiGraphics g,int x,int y,int w,float ratio,int color){
        g.fill(x,y,x+w,y+3,0xff394551);
        g.fill(x,y,x+(int)(w*Math.clamp(ratio,0f,1f)),y+3,color);
    }
    @SubscribeEvent public static void draw(RenderGuiEvent.Post e){
        var mc=Minecraft.getInstance();
        var p=mc.player;
        if(p==null || p.isSpectator() || mc.options.hideGui || mc.screen!=null)return;
        var f=CLIENT.get(p);
        if(f==null || f.role()<0)return;
        var role=ALL[f.role()];var h=role.hud();
        if(!h.enabled())return;
        var g=e.getGuiGraphics();
        int w=Math.min(h.width(),g.guiWidth()-4),height=19+(h.health()?16:0)+(h.energy()?16:0)+(h.points()?12:0)+(h.cooldown()?12:0);
        if(h.cooldown() && role.battle()!=null)height+=24;
        if(w<100 || height>g.guiHeight())return;
        int x=Math.clamp(h.anchor().endsWith("r")?g.guiWidth()-w-h.x():h.x(),0,g.guiWidth()-w);
        int y=Math.clamp(h.anchor().startsWith("b")?g.guiHeight()-height-h.y():h.y(),0,g.guiHeight()-height);
        int color=tint(h.color());
        g.fill(x,y,x+w,y+height,(h.alpha()*255/100<<24)|0x101821);
        g.fill(x,y,x+2,y+height,color);
        x+=7;y+=5;w-=14;
        g.drawString(mc.font,mc.font.plainSubstrByWidth(role.name(),w),x,y,color);y+=12;
        if(h.health()){
            g.drawString(mc.font,"HP  "+(int)Math.ceil(p.getHealth())+" / "+(int)p.getMaxHealth(),x,y,0xfff6f6f6);
            bar(g,x,y+10,w,p.getHealth()/p.getMaxHealth(),0xffff8276);y+=16;
        }
        if(h.energy()){
            g.drawString(mc.font,"EN  "+f.energy()+" / "+f.cap(),x,y,0xfff6f6f6);
            bar(g,x,y+10,w,f.energy()/(float)Math.max(1,f.cap()),color);y+=16;
        }
        if(h.points()){
            g.drawString(mc.font,"SP  "+f.points()+"    "+f.kills()+" / "+role.killsPerPoint(),x,y,0xffffd482);y+=12;
        }
        if(h.cooldown())g.drawString(mc.font,"ULT "+(f.ult()<0?"-":(f.ult()+19)/20+"s")+"   SW "+(f.swap()+19)/20+"s",x,y,0xffd8e8ff);
        if(h.cooldown() && role.battle()!=null){
            y+=12;
            g.drawString(mc.font,"CD "+(f.skill()+19)/20+"s   EV "+(f.dodge()+19)/20+"s",x,y,0xffc6d6ef);
            String text=f.window()>0?swap.getTranslatedKeyMessage().getString()+" ↗ "+f.window()+"t":
                "IN "+(f.entry()+19)/20+"s   LINK "+(f.link()+19)/20+"s";
            g.drawString(mc.font,text,x,y+12,f.window()>0?0xffffce67:0xffb8e2df);
        }
    }

    static final class Talents extends Screen {
        final int index;
        Frame state;
        Talents(int i){super(Component.literal(ALL[i].name()));index=i;}
        @Override public boolean isPauseScreen(){return false;}
        @Override protected void init(){
            state=CLIENT.get(minecraft.player);
            if(state==null || state.role()!=index)return;
            var r=ALL[index];
            int w=Math.min(width-16,396),x=(width-w)/2,step=Math.max(16,Math.min(23,(height-62)/8));
            for(int j=0;j<r.tree().length;j++){
                final int n=j;
                var node=r.tree()[j];
                boolean learned=(state.mask()&(1<<j))!=0;
                String parent="";
                boolean ready=node.parent().isEmpty();
                for(int k=0;k<j;k++)if(r.tree()[k].id().equals(node.parent())){
                    ready=(state.mask()&(1<<k))!=0;parent=r.tree()[k].name();
                }
                String effect=Component.translatable("role."+FactoryMod.ID+"."+node.effect(),node.value()).getString();
                String label=(learned?"✓ ":"["+node.cost()+" SP] ")+node.name()+" · "+effect+
                    (parent.isEmpty()?"":" ← "+parent);
                var button=Button.builder(Component.literal(label),b->PacketDistributor.sendToServer(new Request(index,n)))
                    .bounds(x,32+step*j,w,step-1).build();
                button.active=!learned && ready && state.points()>=node.cost();
                addRenderableWidget(button);
            }
            addRenderableWidget(Button.builder(Component.translatable("gui.done"),b->onClose())
                .bounds(width/2-50,height-24,100,20).build());
        }
        @Override public void tick(){
            var now=CLIENT.get(minecraft.player);
            if(now==null || now.role()!=index){onClose();return;}
            if(state==null || state.mask()!=now.mask() || state.points()!=now.points())rebuildWidgets();
        }
        @Override public void render(GuiGraphics g,int mx,int my,float delta){
            super.render(g,mx,my,delta);
            if(state!=null)g.drawCenteredString(font,ALL[index].name()+"    SP "+state.points(),width/2,13,0xff8de7ca);
        }
    }
}
