package factory.mod_@ID@;

import com.google.common.io.ByteStreams;
import com.google.gson.Gson;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.LivingEntityRenderer;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.item.ItemDisplayContext;
import net.neoforged.neoforge.client.event.RenderPlayerEvent;
import org.joml.Matrix4f;
import org.joml.Quaternionf;

/** Client-side indexed PMX mesh. Rest positions and pivots are in model space, in blocks. */
final class FactoryMesh {
    private record Material(int count, float[] rgba, String texture) {}
    private record Clip(float duration, Map<Integer,float[][]> tracks,
                        Map<Integer,float[][]> expressions, Map<Integer,float[][]> ikSwitch) {}
    private record Model(String engine, Boolean terrain, Integer solverIterations, int version, float[][] bones, float[][] vertices, int[] indices,
                         Material[] materials, Map<String,Clip> animations, Integer grip,
                         Map<Integer,float[]> deform, FactoryMorph.Morph[] morphs, float[][] grants,
                         FactoryIk.Chain[] ik, FactoryIk.Chain[] afterIk, FactoryDynamics.Body[] bodies,
                         FactoryDynamics.Joint[] joints, FactoryDynamics.Soft[] soft) {}
    private static final Map<String,Optional<FactoryMesh>> CACHE = new HashMap<>();
    private final Model model;
    private final int[] order, colors;
    private final ResourceLocation[] textures;
    // Scratch space is reused on the render thread. Every pose is rebuilt from rest.
    private final Matrix4f[] skin;
    private final Quaternionf rotation = new Quaternionf(), target = new Quaternionf();
    private final float[] posed;
    private final Map<Clip,float[][][]> curves = new IdentityHashMap<>();
    private final FactorySkinning skinner=new FactorySkinning();
    private final FactoryMorph morph;
    private final FactoryIk solver, afterSolver;
    private final float[][] extra, offsets;
    private final float[] expressionWeights;
    private final Quaternionf[] rotations;
    private final int[] counts;
    private final Map<net.minecraft.world.entity.player.Player,FactoryDynamics> simulations=new WeakHashMap<>();
    private float lastSeconds=Float.NaN;

    private FactoryDynamics simulation() {
        return new FactoryDynamics(model.bodies,model.joints,model.soft,model.bones,model.vertices,model.indices,counts,
                model.engine,!Boolean.FALSE.equals(model.terrain),model.solverIterations==null?14:model.solverIterations);
    }

    private static int validateCurves(Map<Integer,float[][]> map, int count, float duration, int remaining) {
        if(map==null)return remaining;
        for(var e:map.entrySet()){
            check(e.getKey()>=0 && e.getKey()<count, "expression or IK index");
            float last=-1;
            check(e.getValue().length>0,"empty auxiliary track");
            for(float[] pair:e.getValue()){
                row(pair,2);
                check(--remaining>=0 && pair[0]>=0 && pair[0]>last && pair[0]<=duration+.0001f, "auxiliary time");
                last=pair[0];
            }
        }
        return remaining;
    }
    private static java.lang.ref.WeakReference<Object> levelRef=new java.lang.ref.WeakReference<>(null);
    static void clear() {
        for(var entry:CACHE.values())entry.ifPresent(m->m.simulations.values().forEach(FactoryDynamics::close));
        CACHE.clear();FactoryGround.clear();
    }

    private static Optional<FactoryMesh> load(String id) {
        var path = ResourceLocation.fromNamespaceAndPath(FactoryMod.ID, "factory_mesh/"+id+".json");
        var file = Minecraft.getInstance().getResourceManager().getResource(path);
        if (file.isEmpty()) return Optional.empty();
        try (var in = file.get().open();
             var reader = new InputStreamReader(ByteStreams.limit(in, 64L*1024*1024), StandardCharsets.UTF_8)) {
            Model data = new Gson().fromJson(reader, Model.class);
            check(in.read() == -1, "mesh file too large");
            var mesh = new FactoryMesh(id, data);
            com.mojang.logging.LogUtils.getLogger().info("FactoryMesh loaded {} ({} triangles, clips {})",
                path, data.indices.length / 3, new TreeSet<>(data.animations.keySet()));
            return Optional.of(mesh);
        } catch (IOException | RuntimeException ex) {
            com.mojang.logging.LogUtils.getLogger().warn("Invalid player mesh {}", path, ex);
            return Optional.empty();
        }
    }

    private static void check(boolean ok, String error) {
        if (!ok) throw new IllegalArgumentException(error);
    }

    private static void row(float[] x, int count) {
        check(x.length == count, "row length");
        for (float v : x) check(Float.isFinite(v) && Math.abs(v) <= 10_000_000f, "mesh coordinate");
    }

    private static int channel(float x) {
        return Math.round(255f * Math.clamp(x, 0f, 1f));
    }

    private FactoryMesh(String id, Model data) {
        model = data;
        int n = data.bones.length, v = data.vertices.length;
        check((data.version==1 || data.version==2) && n > 0 && n <= 2048 && v > 0 && v <= 120000
              && data.indices.length > 0 && data.indices.length <= 540000
              && data.materials.length <= 256 && data.animations.size() <= 10, "mesh dimensions");
        check(data.grip == null || data.grip >= -1 && data.grip < n, "grip bone");
        order = new int[n];
        skin = new Matrix4f[n];
        posed = new float[v*6];
        for (float[] b : data.bones) {
            row(b, 4);
            check(b[0] == (int)b[0] && b[0] >= -1 && b[0] < n, "parent bone");
        }
        // Parents may follow children in PMX. Build a parent-first order once, without recursion.
        int size = 0;
        while (size < n) {
            int before = size;
            for (int i = 0; i < n; i++) {
                int p = (int)data.bones[i][0];
                if (skin[i] == null && (p < 0 || skin[p] != null)) {
                    order[size++] = i;
                    skin[i] = new Matrix4f();
                }
            }
            check(size > before, "bone cycle");
        }
        for (float[] vertex : data.vertices) {
            row(vertex, 16);
            float total = 0;
            for (int i = 8; i < 16; i += 2) {
                float bone = vertex[i], weight = vertex[i+1];
                check(weight >= 0 && (weight == 0 || bone == (int)bone && bone >= 0 && bone < n), "skin influence");
                total += weight;
            }
            check(total > 0, "unweighted vertex");
            for (int i = 9; i < 16; i += 2) vertex[i] /= total;
        }
        for (int index : data.indices) check(index >= 0 && index < v, "vertex index");
        colors = new int[data.materials.length];
        textures = new ResourceLocation[data.materials.length];
        int left = data.indices.length;
        for (int i = 0; i < data.materials.length; i++) {
            Material part = data.materials[i];
            check(part.count >= 0 && part.count <= left && part.count % 3 == 0, "triangle count");
            left -= part.count;
            float[] c = part.rgba;
            row(c, 4);
            colors[i] = channel(c[3]) << 24 | channel(c[0]) << 16 | channel(c[1]) << 8 | channel(c[2]);
            check(part.texture.startsWith("textures/factory_mesh/"+id+"/")
                  && !part.texture.contains("..") && part.texture.endsWith(".png"), "mesh texture");
            textures[i] = ResourceLocation.fromNamespaceAndPath(FactoryMod.ID, part.texture);
        }
        check(left == 0, "material coverage");
        extra=new float[v][];
        if(data.deform!=null)for(var e:data.deform.entrySet()){
            float[] d=e.getValue();
            check(e.getKey()>=0 && e.getKey()<v && d.length>0 && (d[0]==3||d[0]==4),"vertex deformation");
            row(d,d[0]==3?10:1);
            extra[e.getKey()]=d;
        }
        offsets=new float[n][3];
        rotations=new Quaternionf[n];
        for(int i=0;i<n;i++) rotations[i]=new Quaternionf();
        if(data.grants!=null)for(float[] grant:data.grants){
            row(grant,6);
            check(grant[0]>=0 && grant[0]<n && grant[1]>=0 && grant[1]<n,"append bone");
        }
        counts=Arrays.stream(data.materials).mapToInt(Material::count).toArray();
        morph=new FactoryMorph(data.morphs==null?new FactoryMorph.Morph[0]:data.morphs,
                data.vertices,Arrays.stream(data.materials).map(Material::rgba).toArray(float[][]::new),n);
        expressionWeights=morph.weights;
        solver=data.ik==null || data.ik.length==0?null:new FactoryIk(model.bones,order,data.ik);
        afterSolver=data.afterIk==null || data.afterIk.length==0?null:new FactoryIk(model.bones,order,data.afterIk);
        if(data.version==2)check(data.bodies!=null && data.joints!=null && data.soft!=null,"dynamics missing");
        int remaining = 300000;
        for (String name : data.animations.keySet()) check(name.matches("[a-z0-9_]{1,64}"), "clip name");
        for (Clip clip : data.animations.values()) {
            var byBone = new float[n][][];
            curves.put(clip, byBone);
            check(Float.isFinite(clip.duration) && clip.duration >= 0, "clip duration");
            remaining=validateCurves(clip.expressions,expressionWeights.length,clip.duration,remaining);
            remaining=validateCurves(clip.ikSwitch,n,clip.duration,remaining);
            for (var entry : clip.tracks.entrySet()) {
                check(entry.getKey() >= 0 && entry.getKey() < n, "animation bone");
                float[][] keys = byBone[entry.getKey()] = entry.getValue();
                check(keys.length > 0 && keys.length <= remaining, "key count");
                remaining -= keys.length;
                float prev = -1;
                for (float[] k : keys) {
                    row(k, k.length==24?24:8);
                    check(k[0] >= 0 && k[0] > prev && k[0] <= clip.duration + .0001f, "key time");
                    prev = k[0];
                    float len = rotation.set(k[4],k[5],k[6],k[7]).lengthSquared();
                    check(len > 1e-12f, "zero quaternion");
                    float scale = 1f/(float)Math.sqrt(len);
                    for (int j = 4; j < 8; j++) k[j] *= scale;
                }
            }
        }
    }

    private static float cubic(float a,float b,float t){
        float u=1-t;
        return 3*u*t*(u*a+t*b)+t*t*t;
    }

    // VMD stores controls for incoming X, Y, Z and rotation on the destination key.
    private static float blend(float[] k, int axis, float t) {
        if(k.length==8 || t<=0 || t>=1)return t;
        float x1=k[8+axis]/127f,x2=k[16+axis]/127f;
        float y1=k[12+axis]/127f,y2=k[20+axis]/127f;
        if(x1==y1 && x2==y2)return t;
        float l=0,h=1;
        for(int i=0;i<12;i++){
            float u=(l+h)*.5f;
            if(cubic(x1,x2,u)<t)l=u;else h=u;
        }
        return cubic(y1,y2,(l+h)*.5f);
    }

    private void evaluate(Clip clip,float seconds,FactoryDynamics dynamics,double worldSeconds,
                          double x,double y,double z,float yaw) {
        lastSeconds=seconds;
        var tracks=curves.get(clip);
        for(int i:order) {
            float[] move=offsets[i];
            Quaternionf spin=rotations[i];
            float[][] keys=tracks==null?null:tracks[i];
            if(keys==null) {
                Arrays.fill(move,0);spin.identity();
                continue;
            }
            int lo=0,hi=keys.length;
            while(lo<hi) {
                int mid=(lo+hi)>>>1;
                if(keys[mid][0]<=seconds)lo=mid+1;else hi=mid;
            }
            float[] a=keys[Math.max(0,lo-1)],b=keys[Math.min(keys.length-1,lo)];
            float t=a==b?0:(seconds-a[0])/(b[0]-a[0]);
            spin.set(a[4],a[5],a[6],a[7]);
            if(a!=b)spin.slerp(target.set(b[4],b[5],b[6],b[7]),blend(b,3,t)).normalize();
            for(int k=0;k<3;k++)move[k]=a[k+1]+blend(b,k,t)*(b[k+1]-a[k+1]);
        }
        float[][] impulses=morph.apply(clip==null?null:clip.expressions,seconds,offsets,rotations,colors);
        if(model.grants!=null)for(float[] g:model.grants) {
            int i=(int)g[0],src=(int)g[1];
            if(g[3]!=0)rotations[i].mul(rotation.identity().slerp(rotations[src],g[2])).normalize();
            if(g[4]!=0)for(int k=0;k<3;k++)offsets[i][k]+=g[2]*offsets[src][k];
        }
        for(int i:order) {
            float[] b=model.bones[i], d=offsets[i];
            Matrix4f m=skin[i];
            if(b[0]<0)m.identity();else m.set(skin[(int)b[0]]);
            m.translate(b[1]+d[0],b[2]+d[1],b[3]+d[2])
                .rotate(rotations[i]).translate(-b[1],-b[2],-b[3]);
        }
        Map<Integer,float[][]> switches=clip==null || clip.ikSwitch==null?Map.of():clip.ikSwitch;
        if(solver!=null)solver.solve(skin,switches,seconds);
        if(dynamics!=null)dynamics.step(worldSeconds,x,y,z,yaw,skin,impulses);
        if(afterSolver!=null)afterSolver.solve(skin,switches,seconds);
        skinner.update(skin);
        for(int i=0;i<morph.vertices.length;i++)
            skinner.apply(morph.vertices[i],extra[i],skin,posed,i*6);
        if(dynamics!=null)dynamics.cloth(posed);
    }

    private void pose(RenderPlayerEvent.Pre event, Clip clip, float seconds) {
        var p=event.getEntity();
        float dt=event.getPartialTick();
        boolean enabled=model.version>=2 && (model.bodies.length>0 || model.soft.length>0);
        var dynamics=enabled?simulations.computeIfAbsent(p,k->simulation()):null;
        if(dynamics!=null&&dynamics.terrainEnabled())dynamics.terrain(FactoryGround.sample(p));
        evaluate(clip,seconds,dynamics,(p.level().getGameTime()+(double)dt)/20,
            Mth.lerp(dt,p.xo,p.getX()),Mth.lerp(dt,p.yo,p.getY()),Mth.lerp(dt,p.zo,p.getZ()),
            Mth.rotLerp(dt,p.yBodyRotO,p.yBodyRot));
    }

    private void animate(RenderPlayerEvent.Pre event, FactoryRoles.Frame frame) {
        var player = event.getEntity();
        float dt = event.getPartialTick();
        long ticks = player.level().getGameTime();
        Map<String,Clip> clips = model.animations;
        Clip action = clips.get(frame.action());
        if (action != null) {
            float elapsed = Math.max(0, ticks - frame.start() + dt) / 20f;
            if (elapsed <= action.duration || frame.action().equals("charge")) {
                pose(event,action, elapsed);
                return;
            }
        }
        Clip attack = clips.get("attack");
        if (player.swinging && attack != null) {
            pose(event,attack, player.getAttackAnim(dt) * attack.duration);
            return;
        }
        Clip clip = player.walkAnimation.speed(dt) > .05f ? clips.get("walk") : null;
        if (clip == null) clip = clips.get("idle");
        // Keep long-running worlds in sync without losing sub-tick precision.
        float time = clip == null || clip.duration == 0 ? 0 : (float)(((ticks + (double)dt) / 20) % clip.duration);
        pose(event,clip,time);
    }

    private void emit(VertexConsumer out, PoseStack.Pose pose, int index, int color, int light, int overlay) {
        int k = 6*index;
        float[] v = morph.vertices[index];
        out.addVertex(pose,posed[k],posed[k+1],posed[k+2]).setColor(color)
            .setUv(v[6],v[7]).setOverlay(overlay).setLight(light)
            .setNormal(pose,posed[k+3],posed[k+4],posed[k+5]);
    }

    private void draw(RenderPlayerEvent.Pre event) {
        var player = event.getEntity();
        var stack = event.getPoseStack();
        var buffer = event.getMultiBufferSource();
        int light = event.getPackedLight(), overlay = LivingEntityRenderer.getOverlayCoords(player,0);
        stack.pushPose();
        try {
            // Unlike vanilla ModelPart, this mesh is Y-up and looks along +Z at zero yaw.
            stack.mulPose(Axis.YP.rotationDegrees(-Mth.rotLerp(event.getPartialTick(),player.yBodyRotO,player.yBodyRot)));
            PoseStack.Pose basis = stack.last();
            int at = 0;
            for (int i = 0; i < model.materials.length; i++) {
                int end = at + model.materials[i].count, color = colors[i];
                if (end == at || (color >>> 24) == 0) { at = end; continue; }
                VertexConsumer out = buffer.getBuffer(RenderType.entityTranslucent(textures[i]));
                while (at < end) {
                    // Entity render types consume QUADS. Degenerate the second triangle.
                    int a = model.indices[at++], b = model.indices[at++], c = model.indices[at++];
                    emit(out,basis,a,color,light,overlay);
                    emit(out,basis,b,color,light,overlay);
                    emit(out,basis,c,color,light,overlay);
                    emit(out,basis,c,color,light,overlay);
                }
            }
            if (model.grip != null && model.grip >= 0 && !player.getMainHandItem().isEmpty()) {
                int g = model.grip;
                float[] b = model.bones[g];
                stack.mulPose(skin[g]);
                stack.translate(b[1],b[2],b[3]);
                stack.mulPose(Axis.XP.rotationDegrees(90));
                stack.mulPose(Axis.YP.rotationDegrees(180));
                Minecraft.getInstance().getItemRenderer().renderStatic(player.getMainHandItem(),
                    ItemDisplayContext.THIRD_PERSON_RIGHT_HAND,light,overlay,stack,buffer,player.level(),player.getId());
            }
        } finally {
            stack.popPose();
        }
    }

    static boolean render(RenderPlayerEvent.Pre event, String id, FactoryRoles.Frame frame) {
        var level=event.getEntity().level();
        if(levelRef.get()!=level){clear();levelRef=new java.lang.ref.WeakReference<>(level);}
        var mesh = CACHE.computeIfAbsent(id, FactoryMesh::load).orElse(null);
        if (mesh == null) return false;
        mesh.animate(event, frame);
        mesh.draw(event);
        return true;
    }
}
