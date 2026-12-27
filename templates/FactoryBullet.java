package factory.mod_@ID@;

import com.sun.jna.Library;
import com.sun.jna.Native;
import com.sun.jna.Pointer;
import java.io.IOException;
import java.lang.ref.Cleaner;
import java.lang.ref.Reference;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.joml.Quaternionf;
import org.joml.Vector3f;
import static factory.mod_@ID@.FactoryDynamics.*;

/** Native coordinates stay close to a fixed world origin, even at the world border. */
final class FactoryBullet implements AutoCloseable {
    public interface Api extends Library {
        int mf_version();
        Pointer mf_create(int iterations);
        void mf_destroy(Pointer world);
        int mf_body(Pointer world,float[] def);
        int mf_joint(Pointer world,int a,int b,float[] data);
        int mf_reset(Pointer world,float[] poses,int count);
        int mf_terrain(Pointer world,float[] boxes,int count);
        int mf_fabric(Pointer world,float[] data,int size);
        int mf_pin(Pointer world,int id,float[] xyz,int count);
        int mf_step(Pointer world,float[] poses,int count,float[] impulses,int n);
        int mf_read(Pointer world,int id,float[] xyz,int count);
    }
    private static final String HASH="@BULLET_HASH@";
    private static final Cleaner CLEANER=Cleaner.create();
    private static final System.Logger LOG=System.getLogger("factory.mod_@ID@.bullet");
    private static final Api API=load();
    private static Api load(){
        try {
            if(!System.getProperty("os.name","").startsWith("Windows")||
                    !System.getProperty("os.arch","").matches("amd64|x86_64"))
                throw new IOException("Windows x64 required");
            try(var input=FactoryBullet.class.getResourceAsStream("factorybullet.dll")){
                if(input==null)throw new IOException("native library missing");
                byte[] bytes=input.readNBytes(16*1024*1024);
                String digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
                if(!digest.equals(HASH)||input.read()!=-1)throw new IOException("native library digest mismatch");
                var file=Files.createTempFile("mc-modfactory-@ID@-", ".dll");
                file.toFile().deleteOnExit();
                Files.write(file,bytes);
                Api lib=Native.load(file.toAbsolutePath().toString(),Api.class);
                if(lib.mf_version()!=326)throw new IOException("unexpected Bullet version");
                LOG.log(System.Logger.Level.INFO,"MC-ModFactory Bullet 3.26 active, native SHA-256 "+HASH);
                return lib;
            }
        } catch(Exception|LinkageError ex) {
            LOG.log(System.Logger.Level.WARNING,"Bullet unavailable, using Java simulation",ex);
            return null;
        }
    }

    static boolean available(){return API!=null;}
    private static final class Handle implements Runnable {
        Pointer ptr;
        @Override public void run(){if(ptr!=null){API.mf_destroy(ptr);ptr=null;}}
    }
    private final Handle handle=new Handle();
    private final Cleaner.Cleanable clean=CLEANER.register(this,handle);
    private final State[] bodies;
    private final Joint[] joints;
    private final FactorySoft[] fabrics;
    private final float[][] nodes;
    private final float[] targets,poses,previous;
    private float[] impulseData=new float[8];
    private final Vector3f v=new Vector3f();
    private final Quaternionf q=new Quaternionf(),end=new Quaternionf();
    private final int iterations;
    private double ox,oy,oz;
    private float dx,dy,dz,yaw;
    private FactoryTerrain lastTerrain;
    private boolean pending,ready;
    private int steps;
    int ticks,groundHits,clothHits;

    FactoryBullet(State[] states,Joint[] links,Soft[] soft,float[][] verts,int[] idx,int[] counts,int solverIterations) {
        check(available());
        iterations=solverIterations;
        bodies=states;joints=links;
        fabrics=new FactorySoft[soft.length];
        nodes=new float[soft.length][];
        for(int i=0;i<soft.length;i++){
            fabrics[i]=new FactorySoft(soft[i],verts,idx,counts);
            nodes[i]=new float[fabrics[i].size()*3];
        }
        targets=new float[Math.max(1,7*states.length)];
        poses=new float[targets.length];
        previous=new float[targets.length];
    }
    private void transform(float[] a,int j,Vector3f pos,Quaternionf rot) {
        v.set(pos).rotateY(-yaw).add(dx,dy,dz);
        q.set(rot).rotateLocalY(-yaw).normalize();
        a[j]=v.x;a[j+1]=v.y;a[j+2]=v.z;
        a[j+3]=q.x;a[j+4]=q.y;a[j+5]=q.z;a[j+6]=q.w;
    }
    private void initialize(){
        handle.run();
        handle.ptr=API.mf_create(iterations);
        check(handle.ptr!=null);
        lastTerrain=null;
        pending=true;ready=false;
        for(int i=0;i<bodies.length;i++){
            var b=bodies[i]; var d=b.def;
            float[] data={d.shape(),d.mode(),d.group(),d.mask(),b.size.x,b.size.y,b.size.z,
                d.mass(),d.linear(),d.angular(),d.bounce(),d.friction(),0,0,0,0,0,0,1};
            transform(data,12,b.base,b.rest);
            check(API.mf_body(handle.ptr,data)==i);
        }
        for(var j:joints){
            if(j.a()==j.b())continue;
            float[] d=new float[26];
            transform(d,0,vec(j.pos()),new Quaternionf().rotationXYZ(j.rot()[0],j.rot()[1],j.rot()[2]));
            d[7]=j.type();
            int p=8;
            for(var a:new float[][]{j.min(),j.max(),j.rmin(),j.rmax(),j.spring(),j.twist()}){
                System.arraycopy(a,0,d,p,3);p+=3;
            }
            check(API.mf_joint(handle.ptr,j.a(),j.b(),d)==1);
        }
        System.arraycopy(targets,0,previous,0,targets.length);
        check(API.mf_reset(handle.ptr,targets,bodies.length)==1);
    }
    private void terrain(FactoryTerrain t){
        if(lastTerrain==t)return;
        double[] boxes=t.boxes;
        float[] packed=new float[Math.max(1,boxes.length)];
        for(int i=0;i<boxes.length;i+=3){
            packed[i]=(float)(boxes[i]-ox);packed[i+1]=(float)(boxes[i+1]-oy);packed[i+2]=(float)(boxes[i+2]-oz);
        }
        check(API.mf_terrain(handle.ptr,packed,boxes.length/6)==1);
        lastTerrain=t;
    }
    private int forces(float[][] rows) {
        if(rows==null)return 0;
        int n=rows.length;
        if(n>60000)throw new IllegalArgumentException("impulse limit");
        if(impulseData.length<n*8)impulseData=new float[n*8];
        for(int i=0;i<n;i++){
            float[] r=rows[i];
            System.arraycopy(r,0,impulseData,i*8,8);
            if(r[1]==0)for(int k=2;k<8;k+=3){
                v.set(r[k],r[k+1],r[k+2]).rotateY(-yaw);
                int j=i*8+k;impulseData[j]=v.x;impulseData[j+1]=v.y;impulseData[j+2]=v.z;
            }
        }
        return n;
    }
    void advance(boolean reset,int count,double x,double y,double z,float degrees,FactoryTerrain t,float[][] impulses) {
        try{
            reset=reset||handle.ptr==null||Math.max(Math.abs(x-ox),Math.max(Math.abs(y-oy),Math.abs(z-oz)))>96;
            if(reset){ox=x;oy=y;oz=z;}
            dx=(float)(x-ox);dy=(float)(y-oy);dz=(float)(z-oz);
            yaw=(float)Math.toRadians(degrees%360);
            for(int i=0;i<bodies.length;i++)transform(targets,7*i,bodies[i].goal,bodies[i].goalQ);
            if(reset){
                // A teleport or a stalled render has no physics step. Correct the seed
                // before both drawing and mf_reset, so the next substep starts outside terrain.
                for(int i=0;i<bodies.length;i++){
                    State b=bodies[i];
                    b.reset();
                    if(b.resolveInitial(t))transform(targets,7*i,b.p,b.q);
                }
                initialize();
            }
            terrain(t);
            steps=reset?0:count;
            if(steps>0){
                int n=forces(impulses);
                for(int step=1;step<=steps;step++){
                    float f=(float)step/steps;
                    for(int i=0;i<bodies.length;i++){
                        int j=i*7;
                        for(int k=j;k<j+3;k++)poses[k]=previous[k]+f*(targets[k]-previous[k]);
                        q.set(previous[j+3],previous[j+4],previous[j+5],previous[j+6]);
                        end.set(targets[j+3],targets[j+4],targets[j+5],targets[j+6]);
                        q.slerp(end,f).normalize();
                        poses[j+3]=q.x;poses[j+4]=q.y;poses[j+5]=q.z;poses[j+6]=q.w;
                    }
                    int hits=API.mf_step(handle.ptr,poses,bodies.length,impulseData,step==1?n:0);
                    check(hits>=0);
                    groundHits+=hits;ticks++;ready=true;
                }
                System.arraycopy(targets,0,previous,0,targets.length);
            }
            if(!reset&&ready)for(int i=0;i<bodies.length;i++){
                State b=bodies[i];
                if(!b.movable)continue;
                int j=i*7;
                b.p.set(poses[j]-dx,poses[j+1]-dy,poses[j+2]-dz).rotateY(yaw);
                b.q.set(poses[j+3],poses[j+4],poses[j+5],poses[j+6]).rotateLocalY(yaw).normalize();
            }
        } finally { Reference.reachabilityFence(this); }
    }
    void cloth(float[] posed) {
        try {
            for(int i=0;i<fabrics.length;i++){
                var f=fabrics[i];
                if(pending){
                    float[] data=f.create(posed,dx,dy,dz,yaw);
                    check(API.mf_fabric(handle.ptr,data,data.length)==i);
                }
                float[] pins=f.pins(posed,dx,dy,dz,yaw);
                check(API.mf_pin(handle.ptr,i,pins,f.size())==1);
                int hits=API.mf_read(handle.ptr,i,nodes[i],f.size());
                check(hits>=0);
                if(steps>0)clothHits+=hits;
                f.read(posed,nodes[i],dx,dy,dz,yaw);
            }
            pending=false;
        } finally { Reference.reachabilityFence(this); }
    }
    @Override public void close(){clean.clean();}
}
