package factory.mod_sunmint;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import static factory.mod_sunmint.FactoryDynamics.*;
import static factory.mod_sunmint.DynamicsCheck.*;
import java.util.Locale;

public class AdvancedCheck {
    static Soft fabric(int[] pins,int flags,int groups,float margin) {
        return new Soft(0,0,0,0,flags,2,groups,1,margin,0,
                new float[]{1,.05f,.1f,.12f,.1f,.85f,.3f,0,1,1,1,1},new float[]{1,1,1,.4f,.4f,.35f},
                new int[]{1,6,1,0},new float[]{.8f,.65f,.85f},new int[0][],pins);
    }
    static void volume() {
        float[][] v={{0,.5f,0},{.2f,.5f,0},{0,.7f,0},{0,.5f,.2f}};
        int[] idx={0,2,1,0,1,3,0,3,2,1,2,3};
        var d=new FactoryDynamics(new Body[0],new Joint[0],new Soft[]{fabric(new int[]{0},3,1,.01f)},bones,v,idx,new int[]{idx.length});
        float[] p=new float[24];
        float vol=0;
        for(int i=0;i<300;i++){
            d.step(i/60.,Math.cos(i*.06f)*.2f,0,0,(float)Math.cos(i*.11f)*12,bind(),null);
            for(int j=0;j<4;j++)System.arraycopy(v[j],0,p,j*6,3);
            d.cloth(p);
            var a=new Vector3f(p[6],p[7]-.5f,p[8]);
            var b=new Vector3f(p[12],p[13]-.5f,p[14]);
            var c=new Vector3f(p[18],p[19]-.5f,p[20]);
            vol=a.dot(b.cross(c));
            near(vol,.008f,.0006f,"volume");
        }
        System.out.printf("PASS closed surface 300 frames cluster/volume, sixfold signed volume %.7f%n",vol);
    }
    static void collision() {
        float[][] v={{0,.5f,0},{.2f,.5f,0},{0,.5f,.2f}};
        int[] idx={0,1,2};
        var d=new FactoryDynamics(new Body[]{new Body(0,0,0,1,new float[]{1,.1f,1},zero,zero,1,0,0,0,.5f,0)},
                new Joint[0],new Soft[]{fabric(new int[0],1,0,.01f)},bones,v,idx,new int[]{3});
        float[] p=new float[18];
        for(int i=0;i<180;i++){
            d.step(i/60.,0,0,0,0,bind(),null);
            for(int j=0;j<3;j++)System.arraycopy(v[j],0,p,j*6,3);
            d.cloth(p);
        }
        for(int j=0;j<3;j++)near(p[6*j+1],.11f,.001f,"cloth contact");
        System.out.printf("PASS fabric/rigid contact, Y=%.5f%n",p[1]);
    }
    static void spring() {
        float[] spring={0,100,0};
        var d=new FactoryDynamics(new Body[]{body(0,0,1,0,0,0,1)},
            new Joint[]{new Joint(0,-1,0,zero,zero,zero,free,zero,free,spring,zero)},new Soft[0],bones,new float[0][],new int[0],new int[0]);
        float sum=0;
        for(int i=0;i<900;i++){
            float y=simulate(d,i)[0].m31();
            if (i>=700) sum+=y;
        }
        float equilibrium=sum/200;
        near(equilibrium,-.117f,.01f,"spring");
        System.out.printf("PASS sprung axis steady displacement %.6f%n",equilibrium);
    }
    static void variants(){
       for(int type=0;type<=5;type++){
           var d=new FactoryDynamics(new Body[]{body(2,0,0,0,0,0,1),body(1,1,1,0,-.8f,0,1)},
            new Joint[]{new Joint(type,0,1,new float[]{0,-.4f,0},zero,zero,zero,zero,zero,zero,zero)},new Soft[0],bones,new float[0][],new int[0],new int[0]);
           var m=bind();
           for(int i=0;i<=300;i++){
              m=bind(); m[0].translation(0,(float)Math.sin(.02*i)*.1f,0);
              d.step(i/60.,Math.sin(i*.01)*.1,0,0,0,m,i==60?new float[][]{{1,0,0,0,.5f,0,.1f,.1f}}:null);
              var a=m[0].transformPosition(new Vector3f(0,-.4f,0));
              var b=m[1].transformPosition(new Vector3f(0,-.4f,0));
              check(a.distance(b)<.04f,"joint anchor drift "+type);
           }
           System.out.printf("PASS joint type %d at 301 frames%n",type);
       }
    }
    public static void main(String[] args){
        Locale.setDefault(Locale.ROOT);
        volume();collision();spring();variants();
        System.out.println("ADVANCED_DYNAMICS_PASS");
    }
}
