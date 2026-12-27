package factory.mod_@ID@;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.PriorityQueue;
import org.joml.Vector3f;

/** A player's nearby world-space collision boxes and Java fallback sphere sweeps. */
final class FactoryTerrain {
    static final FactoryTerrain EMPTY=new FactoryTerrain(new double[0]);
    private static final int LIMIT=256;
    final double[] boxes;
    private double x,y,z,cos=1,sin;
    private final Hit hit=new Hit();

    FactoryTerrain(double[] bounds) {
        if (bounds.length%6!=0 || bounds.length>LIMIT*6)
            throw new IllegalArgumentException("Terrain box count");
        for (int i=0;i<bounds.length;i+=6) for (int j=i;j<i+3;j++) {
            if (!Double.isFinite(bounds[j]) || !Double.isFinite(bounds[j+3]) || bounds[j]>=bounds[j+3])
                throw new IllegalArgumentException("Invalid terrain box");
        }
        boxes=bounds.clone();
    }

    /** Bound intermediate storage for modded shapes, then merge only rectangular unions. */
    static final class Builder {
        private record Box(double[] bounds,double distance) {}
        private static final Comparator<Box> NEAREST=Comparator.comparingDouble(Box::distance)
                .thenComparing((a,b)->Arrays.compare(a.bounds,b.bounds));
        private static final int CAP=2048;
        private final PriorityQueue<Box> queue=new PriorityQueue<>(NEAREST.reversed());
        private final double x,y,z;

        Builder(double x,double y,double z) { this.x=x; this.y=y; this.z=z; }

        void add(double x0,double y0,double z0,double x1,double y1,double z1) {
            if (!(x1>x0 && y1>y0 && z1>z0) || !Double.isFinite(x0+y0+z0+x1+y1+z1)) return;
            double dx=x-Math.clamp(x,x0,x1), dy=y-Math.clamp(y,y0,y1), dz=z-Math.clamp(z,z0,z1);
            double d=dx*dx+dy*dy+dz*dz;
            if (queue.size()>=CAP && d>queue.peek().distance) return;
            queue.add(new Box(new double[]{x0,y0,z0,x1,y1,z1},d));
            if (queue.size()>CAP) queue.poll();
        }

        private static int crossSection(Box a,Box b,int axis) {
            for (int i=0;i<6;i++) if (i%3!=axis) {
                int cmp=Double.compare(a.bounds[i],b.bounds[i]);
                if (cmp!=0) return cmp;
            }
            return 0;
        }

        private static void merge(ArrayList<Box> list,int axis) {
            list.sort((a,b)->{
                int cmp=crossSection(a,b,axis);
                return cmp!=0 ? cmp : Double.compare(a.bounds[axis],b.bounds[axis]);
            });
            int size=0;
            for (Box b:list) {
                if (size>0) {
                    Box a=list.get(size-1);
                    if (crossSection(a,b,axis)==0 && a.bounds[axis+3]>=b.bounds[axis]) {
                        a.bounds[axis+3]=Math.max(a.bounds[axis+3],b.bounds[axis+3]);
                        if (a.distance>b.distance) list.set(size-1,new Box(a.bounds,b.distance));
                        continue;
                    }
                }
                list.set(size++,b);
            }
            list.subList(size,list.size()).clear();
        }

        FactoryTerrain finish(FactoryTerrain previous) {
            if (queue.isEmpty()) return EMPTY;
            var list=new ArrayList<>(queue);
            queue.clear();
            merge(list,0);
            merge(list,2);
            merge(list,1);
            list.sort(NEAREST);
            int n=Math.min(LIMIT,list.size());
            double[] bounds=new double[6*n];
            for (int i=0;i<n;i++) System.arraycopy(list.get(i).bounds,0,bounds,6*i,6);
            if (previous!=null && Arrays.equals(previous.boxes,bounds)) return previous;
            return new FactoryTerrain(bounds);
        }
    }

    void frame(double x,double y,double z,float yawDegrees) {
        if (boxes.length==0) return;
        this.x=x; this.y=y; this.z=z;
        double a=Math.toRadians(yawDegrees);
        cos=Math.cos(a); sin=Math.sin(a);
    }

    // Reused by the render thread. Only the hit test needs mutable temporary storage.
    private static final class Hit {
        double t,depth,nx,ny,nz;
        void keep(double time,double overlap,double x,double y,double z) {
            if (time<t || time==t && overlap>depth) {
                t=time; depth=overlap; nx=x; ny=y; nz=z;
            }
        }
    }

    private void sweep(int i,double sx,double sy,double sz,double dx,double dy,double dz,double r) {
        double x0=boxes[i], y0=boxes[i+1], z0=boxes[i+2];
        double x1=boxes[i+3], y1=boxes[i+4], z1=boxes[i+5];
        // Advance by the signed distance to the supporting plane of the rounded box.
        // This leaves the empty space outside a rounded edge available for sliding.
        double time=0;
        for (int j=0;j<20 && time<=1 && time<=hit.t;j++) {
            double px=sx+time*dx, py=sy+time*dy, pz=sz+time*dz;
            double nx=px-Math.clamp(px,x0,x1), ny=py-Math.clamp(py,y0,y1), nz=pz-Math.clamp(pz,z0,z1);
            double d=Math.sqrt(nx*nx+ny*ny+nz*nz);
            if (d<1e-12) {
                // A block can be placed through a previously unobstructed vertex.
                double depth=px-x0; nx=-1; ny=0; nz=0;
                if (x1-px<depth) { depth=x1-px; nx=1; }
                if (py-y0<depth) { depth=py-y0; nx=0; ny=-1; }
                if (y1-py<depth) { depth=y1-py; nx=0; ny=1; }
                if (pz-z0<depth) { depth=pz-z0; nx=ny=0; nz=-1; }
                if (z1-pz<depth) { depth=z1-pz; nx=ny=0; nz=1; }
                hit.keep(time,depth+r,nx,ny,nz);
                return;
            }
            nx/=d; ny/=d; nz/=d;
            double closing=-(nx*dx+ny*dy+nz*dz);
            if (d<=r+1e-8) {
                if (d<r || closing>1e-9) hit.keep(time,Math.max(0,r-d),nx,ny,nz);
                return;
            }
            if (closing<=1e-9) return;
            time+=(d-r)/closing;
        }
    }

    /** Project a moving sphere, keeping tangential motion and the original previous point.
     * Both input points and the returned normal use the current model frame. */
    boolean project(Vector3f point,Vector3f previous,float radius,Vector3f normal) {
        normal.zero();
        if (boxes.length==0 || !Float.isFinite(radius) || radius<0 ||
                !point.isFinite() || !previous.isFinite()) return false;
        // Apply the renderer's -yaw rotation. Keep doubles through subtraction at the world border.
        double sx=x+cos*previous.x-sin*previous.z, sy=y+previous.y, sz=z+sin*previous.x+cos*previous.z;
        double tx=x+cos*point.x-sin*point.z, ty=y+point.y, tz=z+sin*point.x+cos*point.z;
        double r=Math.max(radius,1e-6);
        boolean touched=false;
        for (int pass=0;pass<6;pass++) {
            double dx=tx-sx, dy=ty-sy, dz=tz-sz;
            double lx=Math.min(sx,tx)-r, ly=Math.min(sy,ty)-r, lz=Math.min(sz,tz)-r;
            double hx=Math.max(sx,tx)+r, hy=Math.max(sy,ty)+r, hz=Math.max(sz,tz)+r;
            hit.t=2; hit.depth=0;
            for (int i=0;i<boxes.length;i+=6) {
                if (lx>boxes[i+3] || hx<boxes[i] || ly>boxes[i+4] || hy<boxes[i+1] ||
                        lz>boxes[i+5] || hz<boxes[i+2]) continue;
                sweep(i,sx,sy,sz,dx,dy,dz,r);
            }
            if (hit.t>1) break;
            touched=true;
            double skin=hit.depth+2e-6;
            sx+=hit.t*dx+skin*hit.nx;
            sy+=hit.t*dy+skin*hit.ny;
            sz+=hit.t*dz+skin*hit.nz;
            // Clip the remaining segment against the hit plane, then check the slid segment.
            double inward=(tx-sx)*hit.nx+(ty-sy)*hit.ny+(tz-sz)*hit.nz;
            if (inward<0) {
                tx-=inward*hit.nx; ty-=inward*hit.ny; tz-=inward*hit.nz;
            }
            normal.set((float)(cos*hit.nx+sin*hit.nz),(float)hit.ny,(float)(cos*hit.nz-sin*hit.nx));
        }
        if (touched) {
            double ox=tx-x, oz=tz-z;
            point.set((float)(cos*ox+sin*oz),(float)(ty-y),(float)(cos*oz-sin*ox));
        }
        return touched;
    }
}
