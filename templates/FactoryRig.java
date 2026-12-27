package factory.mod_@ID@;

import com.google.gson.Gson;
import java.io.*;
import com.mojang.blaze3d.vertex.*;
import java.util.*;
import net.minecraft.client.model.HierarchicalModel;
import net.minecraft.client.model.geom.*;
import net.minecraft.client.model.geom.builders.*;
import net.minecraft.client.renderer.entity.*;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.LivingEntity;

/** Only referenced by the client renderer registration. Model coordinates use pixels. */
final class FactoryRig<T extends LivingEntity> extends HierarchicalModel<T> {
    private record Box(float[] at, float[] size, String color, Map<String,float[]> faces) {}
    private record Bone(String id, String parent, float[] pivot, float[] rotation, Box[] boxes) {}
    private record Clip(int length, Map<String,float[][]> tracks,Map<String,float[][]> positions,Map<String,float[][]> scales) {}
    private record Rig(Bone[] bones, Map<String,Clip> clips, List<String> palette, boolean textured) {}
    private final Map<String,Box[]> boxes=new HashMap<>();
    private final Rig rig;
    private final ModelPart root;
    private final Map<String, ModelPart> parts = new HashMap<>();

    static <E extends Mob> MobRenderer<E,FactoryRig<E>> renderer(EntityRendererProvider.Context ctx,
            String id, ResourceLocation skin) {
        var model = new FactoryRig<E>(ctx.getResourceManager(),id);
        return new MobRenderer<E,FactoryRig<E>>(ctx,model,0.45F) {
            @Override public ResourceLocation getTextureLocation(E mob) { return skin; }
        };
    }

    FactoryRig(net.minecraft.server.packs.resources.ResourceProvider source, String id) {
        var path = ResourceLocation.fromNamespaceAndPath(FactoryMod.ID,"rigs/"+id+".json");
        try (Reader in = source.openAsReader(path)) {
            rig = new Gson().fromJson(in,Rig.class);
        } catch(IOException e) {
            throw new UncheckedIOException(e);
        }
        var mesh = new MeshDefinition();
        var defs = new HashMap<String,PartDefinition>();
        defs.put("",mesh.getRoot());
        for(var node : rig.bones) {
            boxes.put(node.id,node.boxes);
            var cubes = CubeListBuilder.create();
            for (var b : node.boxes) {
                int i = rig.palette.indexOf(b.color.toUpperCase(Locale.ROOT));
                cubes.texOffs(i%4*64,i/4*64).addBox(b.at[0],b.at[1],b.at[2],b.size[0],b.size[1],b.size[2]);
            }
            float[] p = node.pivot;
            float[] r=node.rotation==null?new float[3]:node.rotation;
            var pose = PartPose.offsetAndRotation(p[0],p[1]+(node.parent.isEmpty()?24:0),p[2],
                (float)Math.toRadians(r[0]),(float)Math.toRadians(r[1]),(float)Math.toRadians(r[2]));
            defs.put(node.id,defs.get(node.parent).addOrReplaceChild(node.id,cubes,pose));
        }
        root = LayerDefinition.create(mesh,256,256).bakeRoot();
        parts.put("",root);
        for (var node : rig.bones) parts.put(node.id, parts.get(node.parent).getChild(node.id));
    }

    @Override public ModelPart root() { return root; }

    // Java face order in down-positive model coordinates. Corner bits are X, Y, Z.
    private static final String[] SIDE={"north","south","up","down","west","east"};
    private static final int[][] CORNER={{1,3,2,0},{4,6,7,5},{0,4,5,1},{6,2,3,7},{0,2,6,4},{5,7,3,1}};
    private static final int[][] NORMAL={{0,0,-1},{0,0,1},{0,-1,0},{0,1,0},{-1,0,0},{1,0,0}};

    @Override public void renderToBuffer(PoseStack stack,VertexConsumer out,int light,int overlay,int color) {
        if (!rig.textured) {
            super.renderToBuffer(stack,out,light,overlay,color);
            return;
        }
        root.visit(stack,(pose,path,index,cube)->{
            var faces=boxes.get(path.substring(path.lastIndexOf('/')+1))[index].faces;
            for(int i=0;i<SIDE.length;i++) {
                float[] f=faces.get(SIDE[i]);
                if(f==null) continue;
                int[] n=NORMAL[i];
                for(int j=3;j>=0;j--) {
                    int c=CORNER[i][j], k=(j+(int)f[4]/90)%4;
                    float x=(c&1)==0?cube.minX:cube.maxX;
                    float y=(c&2)==0?cube.minY:cube.maxY;
                    float z=(c&4)==0?cube.minZ:cube.maxZ;
                    out.addVertex(pose,x/16,y/16,z/16).setColor(color)
                        .setUv(f[k<2?0:2]/16,f[k==0||k==3?1:3]/16)
                        .setOverlay(overlay).setLight(light).setNormal(pose,n[0],n[1],n[2]);
                }
            }
        });
    }

    @Override public void setupAnim(T mob,float stride,float weight,float age,float yaw,float pitch) {
        boolean hit = attackTime>0;
        String key=hit?"attack":weight>0.04F?"walk":"idle";
        float length=rig.clips.get(key).length;
        apply(key,hit?attackTime*length:age%length);
    }
    boolean socket(PoseStack stack,String id){
        if(!parts.containsKey(id))return false;
        for(var bone:rig.bones)if(bone.id.equals(id)){
            if(!bone.parent.isEmpty())socket(stack,bone.parent);
            parts.get(id).translateAndRotate(stack);
            return true;
        }
        return false;
    }
    void apply(String key,float t){
        for(var part:parts.values()){
            part.resetPose();
            part.xScale=part.yScale=part.zScale=1;
        }
        var clip=rig.clips.get(key);
        if (clip.positions!=null) clip.positions.forEach((id,k) -> {
            var part=parts.get(id);
            part.x+=FactoryMotion.sample(k,t,1);
            part.y+=FactoryMotion.sample(k,t,2);
            part.z+=FactoryMotion.sample(k,t,3);
        });
        if (clip.scales!=null) clip.scales.forEach((id,k) -> {
            var part=parts.get(id);
            part.xScale=FactoryMotion.sample(k,t,1);
            part.yScale=FactoryMotion.sample(k,t,2);
            part.zScale=FactoryMotion.sample(k,t,3);
        });
        clip.tracks.forEach((id, keys) -> {
            var part = parts.get(id);
            part.xRot += FactoryMotion.angle(keys,t,1);
            part.yRot += FactoryMotion.angle(keys,t,2);
            part.zRot += FactoryMotion.angle(keys,t,3);
        });
    }
}
