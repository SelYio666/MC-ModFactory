package factory.mod_@ID@;

import java.util.Arrays;
import static factory.mod_@ID@.FactoryDynamics.*;

/** Compact PMX material topology. All native positions use the same floating origin as rigid bodies. */
final class FactorySoft {
    private static final int HEADER = 38;
    private final int[] ids, faces;
    private final boolean[] pinned;
    private final float[] data, xyz, normals;
    private final boolean rope;

    FactorySoft(Soft s,float[][] vertices,int[] indices,int[] materialCounts) {
        int start=0;
        check(s.material()>=0 && s.material()<materialCounts.length);
        for(int i=0;i<s.material();i++)start=Math.addExact(start,materialCounts[i]);
        int count=materialCounts[s.material()];
        check(start>=0 && count>0 && count<=180000 && count%3==0 && start<=indices.length-count);
        check(s.shape()==0 || s.shape()==1);
        check(s.group()>=0 && s.group()<16 && s.mask()>=0 && s.mask()<=65535);
        check(s.pins().length<=12000 && s.anchors().length<=12000);
        numbers(s.config(),12);
        numbers(s.cluster(),6);
        numbers(s.stiffness(),3);
        check(s.iterations().length==4);
        rope=s.shape()==1;

        int[] local=new int[vertices.length], order=new int[Math.min(vertices.length,12000)];
        Arrays.fill(local,-1);
        faces=new int[count];
        int n=0;
        for(int i=0;i<count;i++) {
            int id=indices[start+i];
            check(id>=0 && id<local.length);
            if(local[id]<0) {
                check(n<order.length);
                local[id]=n;
                order[n++]=id;
            }
            faces[i]=local[id];
        }
        ids=Arrays.copyOf(order,n);
        pinned=new boolean[n];
        xyz=new float[n*3];
        normals=rope?null:new float[n*3];
        // Packet format in native/Cloth.hpp: counts, PMX scalars, positions, local indices, pins and anchors.
        data=new float[HEADER+xyz.length+count+s.pins().length+s.anchors().length*3];
        int at=0;
        data[at++]=n; data[at++]=count; data[at++]=s.pins().length; data[at++]=s.anchors().length;
        data[at++]=s.shape(); data[at++]=s.group(); data[at++]=s.mask(); data[at++]=s.flags();
        data[at++]=Math.min(s.distance(),32); data[at++]=Math.min(s.clusters(),256);
        data[at++]=s.mass(); data[at++]=s.margin(); data[at++]=s.aero();
        for(float v:s.config())data[at++]=v;
        for(float v:s.cluster())data[at++]=v;
        for(int v:s.iterations())data[at++]=Math.min(v,32);
        for(float v:s.stiffness())data[at++]=v;
        check(at==HEADER);
        at+=xyz.length;
        for(int i:faces)data[at++]=i;
        for(int i:s.pins()) {
            check(i>=0 && i<local.length && local[i]>=0);
            pinned[local[i]]=true;
            data[at++]=local[i];
        }
        for(int[] anchor:s.anchors()) {
            check(anchor.length==3 && anchor[0]>=0 && anchor[0]<512 && (anchor[2]==0 || anchor[2]==1));
            int i=anchor[1];
            check(i>=0 && i<local.length && local[i]>=0);
            data[at++]=anchor[0]; data[at++]=local[i]; data[at++]=anchor[2];
        }
    }

    int size() { return ids.length; }

    float[] create(float[] posed,float dx,float dy,float dz,float yawRadians) {
        System.arraycopy(pins(posed,dx,dy,dz,yawRadians),0,data,HEADER,xyz.length);
        return data;
    }

    float[] pins(float[] posed,float dx,float dy,float dz,float yawRadians) {
        float c=(float)Math.cos(yawRadians),s=(float)Math.sin(yawRadians);
        for(int i=0,k=0;i<ids.length;i++) {
            int p=6*ids[i];
            float x=posed[p],z=posed[p+2];
            xyz[k++]=c*x-s*z+dx;
            xyz[k++]=posed[p+1]+dy;
            xyz[k++]=s*x+c*z+dz;
        }
        return xyz;
    }

    void read(float[] posed,float[] result,float dx,float dy,float dz,float yawRadians) {
        check(result.length==xyz.length);
        float c=(float)Math.cos(yawRadians),s=(float)Math.sin(yawRadians);
        // Preserve this render frame's skinned pin positions, even when no simulation step was due.
        for(int i=0;i<ids.length;i++) {
            if(pinned[i])continue;
            int p=6*ids[i],k=i*3;
            float x=result[k]-dx,y=result[k+1]-dy,z=result[k+2]-dz;
            check(Float.isFinite(x) && Float.isFinite(y) && Float.isFinite(z));
            posed[p]=c*x+s*z;
            posed[p+1]=y;
            posed[p+2]=c*z-s*x;
        }
        if(rope)return;
        Arrays.fill(normals,0);
        for(int i=0;i<faces.length;i+=3) {
            int a=6*ids[faces[i]],b=6*ids[faces[i+1]],d=6*ids[faces[i+2]];
            float x=posed[b]-posed[a],y=posed[b+1]-posed[a+1],z=posed[b+2]-posed[a+2];
            float u=posed[d]-posed[a],v=posed[d+1]-posed[a+1],w=posed[d+2]-posed[a+2];
            float nx=y*w-z*v,ny=z*u-x*w,nz=x*v-y*u;
            for(int j=i;j<i+3;j++) {
                int k=3*faces[j];
                normals[k]+=nx; normals[k+1]+=ny; normals[k+2]+=nz;
            }
        }
        for(int i=0;i<ids.length;i++) {
            int k=3*i,p=6*ids[i]+3;
            float x=normals[k],y=normals[k+1],z=normals[k+2];
            float len=x*x+y*y+z*z;
            if(len<1e-18f || !Float.isFinite(len))continue;
            float inv=1f/(float)Math.sqrt(len);
            posed[p]=x*inv; posed[p+1]=y*inv; posed[p+2]=z*inv;
        }
    }
}
