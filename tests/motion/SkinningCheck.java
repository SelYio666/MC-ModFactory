package factory.mod_sunmint;

import java.util.Map;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import factory.mod_sunmint.FactoryMorph.Morph;

final class SkinningCheck {
    static void check(boolean ok,String name) {
        if (!ok) throw new AssertionError(name);
        System.out.println("PASS "+name);
    }

    public static void main(String[] args) {
        FactorySkinning s=new FactorySkinning();
        var skin=new Matrix4f[]{new Matrix4f().translation(1,2,3).rotateZ(-1),new Matrix4f().translation(1,2,3).rotateZ(1)};
        float[] v={1,0,0,1,0,0,0,0,0,.5f,1,.5f,0,0,0,0};
        float[] out=new float[6];
        s.update(skin);
        for(float[] d:new float[][]{null,{3,0,0,0,0,0,0,0,0,0},{4}}) {
            s.apply(v,d,skin,out,0);
            check(Math.abs(out[0]-1-(d==null?Math.cos(1):1))<1e-5 && Math.abs(out[1]-2)<1e-5
                && Math.abs(out[2]-3)<1e-5 && Math.abs(out[3]-1)<1e-5,
                "opposing twist "+(d==null?"BDEF":d[0]==3?"SDEF":"QDEF")+" x="+out[0]);
        }
        float[] material=new float[30];
        material[0]=-1;material[1]=1;material[2]=-.5f;
        var defs=new Morph[]{
            new Morph(0,new float[][]{{1,1},{2,1},{3,1},{4,1},{5,1}}),
            new Morph(1,new float[][]{{0,2,0,0}}),
            new Morph(2,new float[][]{{0,.3f,0,0,0,0,1,0}}),
            new Morph(3,new float[][]{{0,0,.5f,0,0}}),
            new Morph(8,new float[][]{material}),
            new Morph(10,new float[][]{{0,1,3,0,0,0,4,0}}),
            new Morph(9,new float[][]{{1,1},{3,.25f}})
        };
        var morph=new FactoryMorph(defs,new float[][]{v},new float[][]{{1,1,1,1}},1);
        var q=new Quaternionf[]{new Quaternionf()};
        float[][] offsets={{0,0,0}};
        int[] colors={0};
        var impulses=morph.apply(Map.of(0,new float[][]{{0,0},{1,1}}),.5f,offsets,q,colors);
        check(morph.vertices[0][0]==2 && morph.vertices[0][7]==.25f && v[0]==1,"group, vertex and UV");
        check(offsets[0][0]==.15f && Math.abs(q[0].z)>.7f,"bone translation and rotation");
        check(colors[0]==0xFFBFFFFF && impulses[0][2]==1.5f && impulses[0][6]==2,"material and impulse");
        morph.apply(Map.of(6,new float[][]{{0,1}}),0,offsets,q,colors);
        check(morph.vertices[0][0]==1 && morph.vertices[0][7]==.125f && colors[0]==-1,"flip and reset");
        morph.apply(null,0,offsets,q,colors);
        check(morph.vertices[0][7]==0,"no accumulated UV offset");
    }
}
