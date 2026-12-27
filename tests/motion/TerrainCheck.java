package factory.mod_sunmint;

import java.util.Random;
import org.joml.Vector3f;

final class TerrainCheck {
    private static void check(boolean ok,String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static void near(float actual,float expected,String msg) {
        check(Math.abs(actual-expected)<.00005f,msg+" expected "+expected+" got "+actual);
    }

    public static void main(String[] args) {
        var n=new Vector3f();
        var a=new Vector3f(0,2,0);
        var b=new Vector3f(.45f,-3,.25f);
        var slab=new FactoryTerrain(new double[]{-.5,0,-.5,.5,.5,.5});
        check(slab.project(b,a,.05f,n),"sweep across half slab");
        near(b.y,.55f,"slab height"); near(n.y,1,"up normal");
        near(b.x,.45f,"slide x"); near(b.z,.25f,"slide z"); near(a.y,2,"previous point preserved");
        System.out.println("PASS slab sweep and sliding");
        a.set(.4f,1,0); b.set(.4f,-1,0);
        var steps=new FactoryTerrain(new double[]{-1,0,-1,1,.5,1, 0,.5,-1,1,1,1});
        check(steps.project(b,a,.03f,n),"tread"); near(b.y,1.03f,"tread height");
        b.set(-.4f,-1,0); a.set(-.4f,1,0);
        check(steps.project(b,a,.03f,n),"low tread"); near(b.y,.53f,"low tread height");
        a.set(-.8f,.8f,0); b.set(.8f,-.2f,.4f);
        check(steps.project(b,a,.03f,n),"corner slide");
        near(b.x,-.03f,"stair riser"); near(b.y,.53f,"corner height"); near(b.z,.4f,"stair slide");
        System.out.println("PASS separate stair treads and riser");
        a.set(.54f,1,.54f); b.set(.54f,-1,.54f);
        check(!slab.project(b,a,.05f,n),"clear rounded corner");
        check(n.lengthSquared()==0,"clear normal");
        a.set(.53f,1,.53f); b.set(.53f,.51f,.53f);
        check(slab.project(b,a,.05f,n) && b.distance(.5f,.5f,.5f)>=.04999f,"rounded corner");
        near(n.length(),1,"unit normal"); check(n.x>0 && n.y>0 && n.z>0,"diagonal");
        a.set(0,.48f,0); b.set(a);
        check(slab.project(b,a,.02f,n),"block appeared");
        near(b.y,.52f,"initial overlap resolved");
        check(!FactoryTerrain.EMPTY.project(b,a,.02f,n),"empty space");
        System.out.println("PASS spherical corner clearance, initial overlap and empty terrain");
        double wx=29_999_980.25, wz=-29_999_980.25;
        var fence=new FactoryTerrain(new double[]{wx+.5,63,wz-1, wx+.625,65,wz+1});
        fence.frame(wx,64,wz,90);
        a.zero(); b.set(0,.25f,-10);
        check(fence.project(b,a,.02f,n),"thin rotated fence");
        near(b.z,-.48f,"local z at world border"); near(n.z,1,"model normal");
        near(b.y,.25f,"vertical slide");
        System.out.println("PASS 90 degree yaw, thin wall and far world precision");
        var builder=new FactoryTerrain.Builder(0,0,0);
        for (int x=-3;x<4;x++) for (int z=-3;z<4;z++) for (int y=-2;y<0;y++)
            builder.add(x,y,z,x+1,y+1,z+1);
        builder.add(0,0,0,1,.5,1);
        builder.add(0,.5,0,.5,1,1);
        builder.add(0,0,0,0,0,0);
        builder.add(Double.NaN,0,0,1,1,1);
        var combined=builder.finish(null);
        check(combined.boxes.length==18,"flat merging retains both stair shapes");
        var repeat=new FactoryTerrain.Builder(0,0,0);
        var boxes=combined.boxes;
        for (int i=boxes.length-6;i>=0;i-=6)
            repeat.add(boxes[i],boxes[i+1],boxes[i+2],boxes[i+3],boxes[i+4],boxes[i+5]);
        check(repeat.finish(combined)==combined,"reuses unchanged sample");
        var dense=new FactoryTerrain.Builder(0,0,0);
        for (int i=3000;i>=0;i--) dense.add(i,0,0,i+.5,.5,.5);
        var nearest=dense.finish(null).boxes;
        check(nearest.length==256*6 && nearest[0]==0 && nearest[255*6]==255,"nearest box limit");
        System.out.println("PASS merge, shape filtering, sample reuse and 256-box bound");
        var random=new Random(27);
        for (int i=0;i<512;i++) {
            float yaw=random.nextInt(360);
            float radians=(float)Math.toRadians(yaw);
            fence.frame(wx,64,wz,yaw);
            b.set(10,.13f,.22f).rotateY(radians);
            check(fence.project(b,a,.015f,n),"swept random wall "+i);
            b.rotateY(-radians); n.rotateY(-radians);
            near(b.x,.485f,"random wall clearance"); near(b.z,.22f,"random wall slide");
            near(n.x,-1,"random wall normal");
        }
        System.out.println("PASS 512 deterministic yaw sweeps");
    }
}
