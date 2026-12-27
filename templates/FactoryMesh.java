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
    private record Clip(float duration, Map<Integer,float[][]> tracks) {}
    private record Model(int version, float[][] bones, float[][] vertices, int[] indices,
                         Material[] materials, Map<String,Clip> animations, Integer grip) {}
    private static final Map<String,Optional<FactoryMesh>> CACHE = new HashMap<>();
    private final Model model;
    private final int[] order, colors;
    private final ResourceLocation[] textures;
    // Scratch space is reused on the render thread. Every pose is rebuilt from rest.
    private final Matrix4f[] skin;
    private final Quaternionf rotation = new Quaternionf(), target = new Quaternionf();
    private final float[] posed;
    private final Map<Clip,float[][][]> curves = new IdentityHashMap<>();
    private Clip lastClip;
    private float lastSeconds = Float.NaN;

    static void clear() { CACHE.clear(); }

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
        check(data.version == 1 && n > 0 && n <= 2048 && v > 0 && v <= 120000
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
        int remaining = 300000;
        for (String name : data.animations.keySet()) check(name.matches("[a-z0-9_]{1,64}"), "clip name");
        for (Clip clip : data.animations.values()) {
            var byBone = new float[n][][];
            curves.put(clip, byBone);
            check(Float.isFinite(clip.duration) && clip.duration >= 0, "clip duration");
            for (var entry : clip.tracks.entrySet()) {
                check(entry.getKey() >= 0 && entry.getKey() < n, "animation bone");
                float[][] keys = byBone[entry.getKey()] = entry.getValue();
                check(keys.length > 0 && keys.length <= remaining, "key count");
                remaining -= keys.length;
                float prev = -1;
                for (float[] k : keys) {
                    row(k, 8);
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

    // Times are seconds. C = P * T(pivot + displacement) * R * T(-pivot).
    private void pose(Clip clip, float seconds) {
        if (clip == lastClip && seconds == lastSeconds) return;
        lastClip = clip;
        lastSeconds = seconds;
        var tracks = curves.get(clip);
        for (int i : order) {
            float[] b = model.bones[i];
            Matrix4f m = skin[i];
            if (b[0] < 0) m.identity(); else m.set(skin[(int)b[0]]);
            float[][] keys = tracks == null ? null : tracks[i];
            if (keys == null) continue;
            int lo = 0, hi = keys.length;
            while (lo < hi) {
                int mid = (lo + hi) >>> 1;
                if (keys[mid][0] <= seconds) lo = mid + 1; else hi = mid;
            }
            float[] a = keys[Math.max(0, lo-1)], z = keys[Math.min(keys.length-1, lo)];
            float t = a == z ? 0 : (seconds-a[0])/(z[0]-a[0]);
            rotation.set(a[4],a[5],a[6],a[7]);
            if (a != z) rotation.slerp(target.set(z[4],z[5],z[6],z[7]), t).normalize();
            m.translate(b[1]+a[1]+t*(z[1]-a[1]), b[2]+a[2]+t*(z[2]-a[2]), b[3]+a[3]+t*(z[3]-a[3]))
             .rotate(rotation).translate(-b[1],-b[2],-b[3]);
        }
        // Skin shared vertices once. Translation never contributes to normals.
        int off = 0;
        for (float[] v : model.vertices) {
            float x = 0, y = 0, z = 0, nx = 0, ny = 0, nz = 0;
            for (int j = 8; j < 16; j += 2) {
                float w = v[j+1];
                if (w == 0) continue;
                Matrix4f m = skin[(int)v[j]];
                x += w*(m.m00()*v[0]+m.m10()*v[1]+m.m20()*v[2]+m.m30());
                y += w*(m.m01()*v[0]+m.m11()*v[1]+m.m21()*v[2]+m.m31());
                z += w*(m.m02()*v[0]+m.m12()*v[1]+m.m22()*v[2]+m.m32());
                nx += w*(m.m00()*v[3]+m.m10()*v[4]+m.m20()*v[5]);
                ny += w*(m.m01()*v[3]+m.m11()*v[4]+m.m21()*v[5]);
                nz += w*(m.m02()*v[3]+m.m12()*v[4]+m.m22()*v[5]);
            }
            float len = nx*nx + ny*ny + nz*nz;
            if (len < 1e-12f) { nx = nz = 0; ny = len = 1; }
            float inv = 1f/(float)Math.sqrt(len);
            posed[off++] = x; posed[off++] = y; posed[off++] = z;
            posed[off++] = nx*inv; posed[off++] = ny*inv; posed[off++] = nz*inv;
        }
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
                pose(action, elapsed);
                return;
            }
        }
        Clip attack = clips.get("attack");
        if (player.swinging && attack != null) {
            pose(attack, player.getAttackAnim(dt) * attack.duration);
            return;
        }
        Clip clip = player.walkAnimation.speed(dt) > .05f ? clips.get("walk") : null;
        if (clip == null) clip = clips.get("idle");
        // Keep long-running worlds in sync without losing sub-tick precision.
        float time = clip == null || clip.duration == 0 ? 0 : (float)(((ticks + (double)dt) / 20) % clip.duration);
        pose(clip, time);
    }

    private void emit(VertexConsumer out, PoseStack.Pose pose, int index, int color, int light, int overlay) {
        int k = 6*index;
        float[] v = model.vertices[index];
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
        var mesh = CACHE.computeIfAbsent(id, FactoryMesh::load).orElse(null);
        if (mesh == null) return false;
        mesh.animate(event, frame);
        mesh.draw(event);
        return true;
    }
}
