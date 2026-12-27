package factory.mod_sunmint;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import static factory.mod_sunmint.FactoryDynamics.*;
import java.util.Arrays;
import java.util.Locale;

public class DynamicsCheck {
    static final float[] zero={0,0,0};
    static final float[] free={-1,-1,-1};
    static final float[][] bones={{-1,0,0,0},{0,0,-.8f,0},{1,0,-1,0}};
    static Matrix4f[] bind(){return new Matrix4f[]{new Matrix4f(),new Matrix4f(),new Matrix4f()};}
    static Body body(int shape,int id,int mode,float x,float y,float z,int mask){
        return new Body(id,0,mask,shape,new float[]{.2f,.2f,.2f},new float[]{x,y,z},zero,1,.04f,.2f,.3f,.3f,mode);
    }
    static void check(boolean state,String msg){if(!state)throw new AssertionError(msg);}
    static void near(float a,float b,float e,String msg){check(Math.abs(a-b)<e,msg+" "+a+" != "+b);}
    static FactoryDynamics sim(Body...b){
        return new FactoryDynamics(b,new Joint[0],new Soft[0],bones,new float[0][],new int[0],new int[0]);
    }
    static Matrix4f[] simulate(FactoryDynamics d,int t){
       var m=bind();
       d.step(t/60.,0,0,0,0,m,null);
       for(Matrix4f s:m) check(s.isFinite(),"nan");
       return m;
    }
    static void freefall(){
       var d=sim(body(0,0,1,0,0,0,0));
       var m=simulate(d,0);
       for(int i=1;i<=30;i++)m=simulate(d,i);
       near(m[0].m31(),-1.25f,.03f,"gravity");
       near(m[2].m31(),m[0].m31(),1e-6f,"child");
       float y=m[0].m31();
       d.step(.5,0,0,0,0,m=bind(),null);
       near(m[0].m31(),y,.00001f,"duplicate");
       d.step(.55,6,0,0,0,m=bind(),null);
       near(m[0].m31(),0,.00001f,"teleport");
       d.step(.60,6.2,0,0,0,m=bind(),null);
       near(m[0].m30(),-.2f,.00001f,"translation");
       d.step(.61,6.2,0,0,0,m=bind(),null);
       near(m[0].m30(),-.2f,.00001f,"substep");
       System.out.printf("PASS gravity %.4f child inheritance, duplicate, teleport, movement, substep%n",y);
    }
    static void collisions(){
       for (int a=0;a<3;a++)for(int b=0;b<3;b++){
           var sim=sim(body(a,0,0,0,0,0,0),body(b,1,1,0,.9f,0,0));
           Matrix4f[] m=bind();
           for(int i=0;i<=60;i++) m=simulate(sim,i);
           float h=.9f+m[1].m31();
           float expected=.4f+(a==2?.1f:0)+(b==2?.1f:0);
           near(h,expected,.01f,"contact "+a+" vs "+b);
           System.out.printf("PASS contact %d/%d height %.5f%n",a,b,h);
       }
       var skip=sim(body(2,0,0,0,0,0,1),body(1,1,1,0,.9f,0,0));
       for(int i=0;i<60;i++)simulate(skip,i);
       check(simulate(skip,60)[1].m31()<-3,"mask");
       System.out.println("PASS PMX exclusion mask");
    }
    static void limit(){
       var d=new FactoryDynamics(new Body[]{body(0,0,0,0,0,0,1),body(0,1,1,0,-.8f,0,1)},
         new Joint[]{new Joint(0,0,1,new float[]{0,-.4f,0},zero,zero,zero,zero,zero,zero,zero)},new Soft[0],bones,new float[0][],new int[0],new int[0]);
       Matrix4f[] m=bind();
       for(int i=0;i<120;i++){
         m=bind(); m[0].translation((float)i*.01f,0,0);
         d.step(i/60.,0,0,0,0,m,i==5?new float[][]{{1,0,.1f,.1f,0,0,0,.1f}}:null);
       }
       var p=m[1].transformPosition(new Vector3f(0,-.8f,0));
       System.out.println("joint p="+p);
       near(p.x,1.19f,.02f,"joint follow");
       near(p.y,-.8f,.02f,"joint gravity");
       float[] range={.3f,.3f,.3f};
       int frames=30;
       d=new FactoryDynamics(new Body[]{body(0,1,1,0,-.8f,0,1)},
         new Joint[]{new Joint(0,-1,0,new float[]{0,-.8f,0},zero,zero,zero,new float[]{-.3f,-.3f,-.3f},range,zero,zero)},new Soft[0],bones,new float[0][],new int[0],new int[0]);
       for(int i=0;i<frames;i++){
          m=bind(); d.step(i/60.,0,0,0,0,m,i==1?new float[][]{{0,0,0,0,0,0,0,.13f}}:null);
       }
       float angle=m[1].getEulerAnglesXYZ(new Vector3f()).z;
       System.out.println("angle="+angle);
       check(Math.abs(angle)<=.31f && Math.abs(angle)>.01f,"angular limit");
       System.out.println("PASS world anchor and angle limit");
       d=sim(body(0,1,2,0,-.8f,0,0));
       simulate(d,0);
       m=bind();m[1].translation(0,.15f,0);
       d.step(.05,0,0,0,0,m,new float[][]{{0,1,.7f,0,0,0,0,.08f}});
       p=m[1].transformPosition(new Vector3f(0,-.8f,0));
       near(p.y,-.65f,.00001f,"mode2 follow");
       check(Math.abs(m[1].m01())>.01f,"mode 2 torque");
       System.out.println("PASS mode 2 translation tracks animation + local impulse");
    }
    static void cloth(int shape){
       float[][] vert={{0,1,0},{.5f,1,0},{0,1,.5f},{.5f,1,.5f}};
       var soft=new Soft(shape,0,0,1,1,2,0,.4f,.015f,0,
           new float[]{1,.1f,.1f,.01f,0,0,.3f,0,1,1,1,1},new float[6],new int[]{0,6,0,0},
           new float[]{.99f,.1f,0},new int[][]{{0,0,0}},new int[]{1});
       var d=new FactoryDynamics(new Body[]{body(0,0,0,0,1,0,0)},new Joint[0],new Soft[]{soft},bones,vert,new int[]{0,1,2,2,1,3},new int[]{6});
       float[] p=new float[24];
       for(int i=0;i<=60;i++){
           var m=bind(); m[0].translation(0,i/600f,0);
           d.step(i/60.,0,0,0,0,m,null);
           for(int j=0;j<4;j++) System.arraycopy(vert[j],0,p,j*6,3);
           d.cloth(p);
       }
       for(float f:p)check(Float.isFinite(f),"cloth NaN");
       near(p[1],1.1f,.00001f,"anchor");
       near(p[7],1,.00001f,"pin");
       check(p[13]<.95f,"cloth movement");
       System.out.printf("PASS soft %d anchor %.3f pin %.3f free %.3f%n",shape,p[1],p[7],p[13]);
    }
    public static void main(String[] args){
       Locale.setDefault(Locale.ROOT);
       freefall(); collisions(); limit(); cloth(0); cloth(1);
       System.out.println("DYNAMICS_CHECK_OK");
    }
}
