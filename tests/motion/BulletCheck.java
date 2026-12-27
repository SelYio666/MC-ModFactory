package factory.mod_sunmint;

import org.joml.Matrix4f;
import static factory.mod_sunmint.FactoryDynamics.*;

final class BulletCheck {
    static void require(boolean ok,String msg){if(!ok)throw new AssertionError(msg);}
    static FactoryDynamics build(boolean nativePhysics) {
        float[] zero={0,0,0};
        Body sphere=new Body(0,1,65535,0,new float[]{.1f,0,0},new float[]{0,1,0},zero,
            1,.1f,.1f,0,.5f,1);
        return new FactoryDynamics(new Body[]{sphere},new Joint[0],new Soft[0],
            new float[][]{{-1,0,1,0}},new float[0][],new int[0],new int[0],
            nativePhysics?"bullet":"java",true,14);
    }
    static void drop(boolean nativePhysics){
        boolean supported=System.getProperty("os.name").startsWith("Windows")
            &&System.getProperty("os.arch").matches("amd64|x86_64");
        double origin=29_999_000.125;
        Matrix4f[] bones={new Matrix4f()};
        var simulation=build(nativePhysics);
        try{
            simulation.terrain(new FactoryTerrain(new double[]{origin-2,-1,-2,origin+2,.5,2}));
            for(int i=0;i<181;i++){
                simulation.step(i/60.,origin,0,0,73,bones,null);
                if(i<180)bones[0].identity();
            }
            require(simulation.bulletActive()==(supported&&nativePhysics),"wrong solver");
            if(simulation.bulletActive())require(simulation.bulletSteps()>=179,"no Bullet steps");
            require(Math.abs(bones[0].m31()+.4f)<.03f,"slab contact "+bones[0].m31());
            require(simulation.groundHits()>0,"no contact reported");
            simulation.terrain(FactoryTerrain.EMPTY);
            for(int i=181;i<211;i++)simulation.step(i/60.,origin,0,0,73,new Matrix4f[]{bones[0].identity()},null);
            require(bones[0].m31()<-1f,"block removal");
            simulation.step(211/60.,origin+400,0,0,90,new Matrix4f[]{bones[0].identity()},null);
            require(Math.abs(bones[0].m31())<.001f,"teleport reset");
            simulation.terrain(new FactoryTerrain(new double[]{origin+398,-1,.05,origin+402,3,1}));
            // The raw rest sphere penetrates this wall by .05 blocks on a >250 ms reset frame.
            for(double t:new double[]{4.0,4.42,4.421,4.44}){
                bones[0].identity();
                simulation.step(t,origin+400,0,0,0,bones,null);
                require(bones[0].m32()<=-.049f,"reset penetration at "+t+" z="+bones[0].m32());
            }
            System.out.println("PASS "+(simulation.bulletActive()?"Bullet":"Java")+" slab, block update, teleport, 420ms wall reset");
        }finally{simulation.close();}
    }
    public static void main(String[] args){drop(false);drop(true);}
}
