package factory.mod_sunmint;

import java.util.Arrays;
import static factory.mod_sunmint.FactoryDynamics.Soft;

/** Standalone checks for the Bullet material packet and root-relative rendering transform. */
final class SoftCheck {
    static Soft settings(int shape,int[] pins) {
        return new Soft(shape,1,7,0x8000,3,2,3,.2f,.006f,4,
                new float[]{1,.1f,.1f,.2f,0,0,.3f,0,1,1,1,.95f},
                new float[]{1,1,1,.5f,.5f,.5f},new int[]{0,8,0,1},
                new float[]{.9f,.3f,.7f},new int[][]{{2,3,1}},pins);
    }

    static void check(boolean ok,String message) {
        if(!ok)throw new AssertionError(message);
    }

    public static void main(String[] args) {
        float[][] vertices=new float[5][];
        int[] counts={3,6},indices={0,1,2, 1,2,4, 2,3,4};
        var cloth=new FactorySoft(settings(0,new int[]{1}),vertices,indices,counts);
        check(cloth.size()==4,"per-material distinct vertices");
        float[] posed=new float[5*6];
        posed[0]=17;
        posed[6]=1;posed[12]=2;posed[18]=2;posed[19]=1;posed[24]=1;posed[25]=1;
        float yaw=(float)(Math.PI*.5);
        float[] packet=cloth.create(posed,10,20,30,yaw);
        check(packet.length==60 && packet[0]==4 && packet[1]==6 && packet[2]==1 && packet[3]==1,"header counts");
        check(packet[5]==7 && packet[6]==32768 && packet[12]==4 && packet[32]==8,"PMX fields");
        check(Math.abs(packet[38]-10)<1e-5 && packet[39]==20 && packet[40]==31,"-yaw and translation");
        check(Arrays.equals(Arrays.copyOfRange(packet,50,60),new float[]{0,1,2,1,3,2,0,2,3,1}),"indices, pin and anchor remap");
        float[] result=cloth.pins(posed,10,20,30,yaw);
        result[1]+=2;
        result[10]+=1;
        cloth.read(posed,result,10,20,30,yaw);
        check(posed[0]==17 && posed[7]==0 && posed[19]==2,"other material intact, current skinned pin retained");
        check(Math.abs(posed[18]-2)<1e-5 && Math.abs(posed[20])<1e-5,"inverse transform");
        for(int i=1;i<=4;i++)check(Math.abs(posed[i*6+5]-1)<1e-5,"normal winding and normalization");
        var rope=new FactorySoft(settings(1,new int[]{1}),vertices,indices,counts);
        posed[21]=.125f;
        for(float a:new float[]{0,.42f,-.7f,3.14f}) {
            float[] saved=posed.clone();
            rope.read(posed,rope.pins(posed,-2,3,-4,a),-2,3,-4,a);
            for(int k=0;k<posed.length;k++)check(Math.abs(saved[k]-posed[k])<1e-5,"rope transform round-trip");
        }
        boolean rejected=false;
        try {new FactorySoft(settings(0,new int[]{0}),vertices,indices,counts);}
        catch(IllegalArgumentException ex){rejected=true;}
        check(rejected,"pin outside material");
        System.out.println("PASS Bullet cloth packet, pin and anchor remap, transforms, normals, rope");
    }
}
