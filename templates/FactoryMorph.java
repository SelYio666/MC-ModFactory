package factory.mod_@ID@;

import java.util.*;
import org.joml.Quaternionf;

/** PMX offsets evaluated on the render thread, starting from bind data each frame. */
final class FactoryMorph {
    record Morph(int type, float[][] rows) {}
    private final Morph[] morphs;
    final float[] weights;
    final float[][] vertices;
    private final float[][] rest, base;
    private final float[][] mult, plus;
    private final int[] order, dirty;
    private int changed;
    private final boolean[] touched;
    private final Quaternionf delta=new Quaternionf(), spin=new Quaternionf();
    private final ArrayList<float[]> forces=new ArrayList<>();

    FactoryMorph(Morph[] defs, float[][] v, float[][] colors, int bones) {
        morphs=defs;
        base=colors;
        rest=v;
        vertices=v.clone();
        touched=new boolean[v.length];
        dirty=new int[v.length];
        weights=new float[defs.length];
        mult=new float[base.length][8];
        plus=new float[base.length][8];
        order=new int[defs.length];
        int[] degree=new int[defs.length];
        int[] sizes={2,4,8,5,5,5,5,5,30,2,8};
        int remaining=6_000_000;
        for (Morph m:defs) {
            if(m.type<0 || m.type>=sizes.length) throw new IllegalArgumentException("morph type");
            int max=switch(m.type) {
                case 0,9 -> defs.length;
                case 2 -> bones;
                case 8 -> colors.length;
                case 10 -> 512;
                default -> v.length;
            };
            for(float[] row:m.rows) {
                if((remaining-=row.length)<0 || row.length!=sizes[m.type]
                    || row[0]!=(int)row[0] || row[0]<(m.type==8?-1:0) || row[0]>=max)
                    throw new IllegalArgumentException("morph indices");
                for(float x:row) if(!Float.isFinite(x)) throw new IllegalArgumentException("morph value");
                if(m.type==0 || m.type==9) degree[(int)row[0]]++;
            }
        }
        // Group weights always propagate before their children, including forward references.
        int n=0;
        for(int i=0;i<degree.length;i++) if(degree[i]==0) order[n++]=i;
        for(int i=0;i<n;i++) {
            Morph m=defs[order[i]];
            if(m.type==0 || m.type==9) for(float[] r:m.rows)
                if(--degree[(int)r[0]]==0) order[n++]=(int)r[0];
        }
        if(n!=defs.length) throw new IllegalArgumentException("morph cycle");
    }

    static float sample(float[][] frames, float t) {
        if(t<=frames[0][0]) return frames[0][1];
        int a=0,b=frames.length-1;
        if(t>=frames[b][0])return frames[b][1];
        while(a+1<b) {
            int m=(a+b)>>>1;
            if(frames[m][0]<=t)a=m;else b=m;
        }
        float w=(t-frames[a][0])/(frames[b][0]-frames[a][0]);
        return frames[a][1]+w*(frames[b][1]-frames[a][1]);
    }

    private void material(int i,float[] r,float w) {
        for(int k=0;k<8;k++) {
            // Diffuse RGBA and primary texture RGBA affect the entity shader.
            float value=r[k<4?2+k:14+k];
            if(r[1]==0)mult[i][k]*=1+w*(value-1);
            else plus[i][k]+=w*value;
        }
    }

    private int channel(int i,int j) {
        float color=(base[i][j]*mult[i][j]+plus[i][j])*(mult[i][j+4]+plus[i][j+4]);
        return Math.round(255*Math.clamp(color,0f,1f));
    }

    float[][] apply(Map<Integer,float[][]> curves,float time,float[][] offsets,
                    Quaternionf[] rotations,int[] colors) {
        for(int k=0;k<changed;k++) {
            int i=dirty[k];
            System.arraycopy(rest[i],0,vertices[i],0,8);
            touched[i]=false;
        }
        changed=0;
        forces.clear();
        Arrays.fill(weights,0);
        if(curves!=null)for(var e:curves.entrySet())
            weights[e.getKey()]=sample(e.getValue(),time);
        for(int i=0;i<colors.length;i++) {
            Arrays.fill(mult[i],1);
            Arrays.fill(plus[i],0);
        }
        for(int id:order) {
            float w=weights[id]=Math.clamp(weights[id],-16f,16f);
            if(w==0)continue;
            Morph m=morphs[id];
            if(m.type==9) {
                // A flip selects a single discrete entry, zero leaves all targets idle.
                int k=Math.round(Math.clamp(w,0f,1f)*m.rows.length)-1;
                if(k>=0) weights[(int)m.rows[k][0]]+=m.rows[k][1];
                continue;
            }
            for(float[] r:m.rows) {
                int i=(int)r[0];
                switch(m.type) {
                    case 0 -> weights[i]+=w*r[1];
                    case 1,3 -> {
                        if(vertices[i]==rest[i]) vertices[i]=rest[i].clone();
                        if(!touched[i]){dirty[changed++]=i;touched[i]=true;}
                        int at=m.type==1?0:6;
                        for(int j=0;j<(at==0?3:2);j++)vertices[i][at+j]+=w*r[1+j];
                    }
                    case 2 -> {
                        for(int j=0;j<3;j++)offsets[i][j]+=r[1+j]*w;
                        delta.set(r[4],r[5],r[6],r[7]).normalize();
                        rotations[i].mul(spin.identity().slerp(delta,w)).normalize();
                    }
                    case 8 -> {
                        if(i==-1)for(int j=0;j<base.length;j++)material(j,r,w);
                        else material(i,r,w);
                    }
                    case 10 -> {
                        float[] force=r.clone();
                        for(int j=2;j<8;j++)force[j]*=w;
                        forces.add(force);
                    }
                    default -> { /* Extended UV sets are not sampled by the entity shader. */ }
                }
            }
        }
        for(int i=0;i<colors.length;i++)
            colors[i]=channel(i,3)<<24 | channel(i,0)<<16 | channel(i,1)<<8 | channel(i,2);
        return forces.isEmpty()?null:forces.toArray(float[][]::new);
    }
}
