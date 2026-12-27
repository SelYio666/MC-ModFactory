package factory.mod_@ID@;

import java.util.Arrays;
import java.util.ArrayList;
import java.util.HashMap;
import org.joml.Vector3f;
import org.joml.Quaternionf;
import static factory.mod_@ID@.FactoryDynamics.*;

/** Per-material position-based soft body. Vertex numbers are remapped to a compact local solver. */
final class FactoryCloth {
    private static final class Node {
        final int index;
        final Vector3f p=new Vector3f(), rest, last=new Vector3f(), normal=new Vector3f();
        final Vector3f goal=new Vector3f(), start=new Vector3f(), speed=new Vector3f();
        State anchor;
        Vector3f offset;
        boolean pin;
        int next, cx, cy, cz;
        Node(int i,float[] v) {
            index=i;
            rest=new Vector3f(v[0],v[1],v[2]);
        }
        boolean fixed() { return pin || anchor!=null; }
    }
    private static final class Edge {
        final Node a,b;
        final float length;
        final boolean bend;
        Edge(Node a,Node b,boolean bend) {
            this.a=a; this.b=b; this.bend=bend;
            length=a.rest.distance(b.rest);
        }
    }

    /** Local shape matching. Fit a rigid rotation to a patch without locking it in world space. */
    private static final class Cluster {
        final int from,to;
        final Vector3f centre=new Vector3f(), restCentre=new Vector3f();
        final Vector3f[] covariance={new Vector3f(),new Vector3f(),new Vector3f()};
        final Quaternionf rotation=new Quaternionf();

        Cluster(Node[] nodes,int first,int limit) {
            from=first; to=limit;
            for (int i=from;i<to;i++) restCentre.add(nodes[i].rest);
            restCentre.div(to-from);
        }

        void match(Node[] nodes,float amount,Vector3f u,Vector3f v,Vector3f w) {
            if (amount<=0 || to-from<3) return;
            centre.zero();
            for (int i=from;i<to;i++) centre.add(nodes[i].p);
            centre.div(to-from);
            for (Vector3f column:covariance) column.zero();
            for (int i=from;i<to;i++) {
                Node a=nodes[i];
                a.p.sub(centre,u);
                a.rest.sub(restCentre,v);
                for (int j=0;j<3;j++) covariance[j].fma(v.get(j),u);
            }
            for (int pass=0;pass<3;pass++) {
                float trace=0;
                w.zero();
                for (int j=0;j<3;j++) {
                    rotation.transform(u.zero().setComponent(j,1));
                    trace+=u.dot(covariance[j]);
                    w.add(u.cross(covariance[j],v));
                }
                w.div(Math.abs(trace)+1e-8f);
                float angle=w.length();
                if (angle<1e-5f || !Float.isFinite(angle)) break;
                float half=.5f*Math.min(angle,.5f),scale=(float)Math.sin(half)/angle;
                rotation.premul(w.x*scale,w.y*scale,w.z*scale,(float)Math.cos(half)).normalize();
            }
            for (int i=from;i<to;i++) {
                Node a=nodes[i];
                if (!a.fixed()) a.p.lerp(rotation.transform(a.rest.sub(restCentre,u)).add(centre),amount);
            }
        }
    }

    private final Soft spec;
    private final Node[] nodes;
    private final int[] faces, table;
    private final Edge[] edges;
    private final float radius, stretch, bend, friction, drag, lift, massInv, damping, pose;
    private final int passes;
    private final Cluster[] patches;
    private final float restVolume, volume, coherence;
    private final Vector3f boundsLow=new Vector3f(),boundsHigh=new Vector3f();
    private final Vector3f u=new Vector3f(), v=new Vector3f(), n=new Vector3f(), t=new Vector3f();
    private boolean initialized;

    FactoryCloth(Soft s,float[][] vertices,int[] indices,int start,int count,State[] bodies) {
        spec=s;
        check(s.shape()==0 || s.shape()==1);
        check(start>=0 && count>0 && count%3==0 && start+count<=indices.length);
        check(s.group()>=0 && s.group()<16 && s.iterations().length==4);
        numbers(s.config(),12); numbers(s.stiffness(),3); numbers(s.cluster(),6);
        numbers(new float[]{s.margin(),s.mass()},2);
        check(s.pins().length<=vertices.length && s.anchors().length<=12000);
        int[] remap=new int[vertices.length];
        Arrays.fill(remap,-1);
        faces=new int[count];
        var list=new ArrayList<Node>();
        for (int i=0;i<count;i++) {
            int id=indices[start+i];
            if (remap[id]<0) {
                check(list.size()<12000);
                remap[id]=list.size();
                list.add(new Node(id,vertices[id]));
            }
            faces[i]=remap[id];
        }
        nodes=list.toArray(Node[]::new);
        for (int id:s.pins()) {
            check(id>=0 && id<vertices.length);
            if (remap[id]>=0) nodes[remap[id]].pin=true;
        }
        for (int[] a:s.anchors()) {
            check(a.length==3 && a[0]>=0 && a[0]<bodies.length && a[1]>=0 && a[1]<vertices.length);
            int id=remap[a[1]];
            if (id<0) continue;
            Node node=nodes[id];
            State body=node.anchor=bodies[a[0]];
            node.offset=body.rest.transformInverse(node.rest.sub(body.base,new Vector3f()));
        }
        var constraints=new ArrayList<Edge>();
        boolean closed=false;
        if (s.shape()==1) {
            // PMX ropes follow the order in which their nodes first appear in the material.
            for (int i=1;i<nodes.length;i++) {
                constraints.add(new Edge(nodes[i-1],nodes[i],false));
                int distance=Math.clamp(s.distance(),2,32);
                if ((s.flags()&1)!=0 && i>=distance)
                    constraints.add(new Edge(nodes[i-distance],nodes[i],true));
            }
        } else {
            var opposite=new HashMap<Long,Integer>();
            int shared=0;
            for (int i=0;i<count;i+=3) {
                for (int k=0;k<3;k++) {
                    int a=faces[i+k],b=faces[i+(k+1)%3],c=faces[i+(k+2)%3];
                    if (a==b) continue;
                    long key=((long)Math.min(a,b)<<32)|Math.max(a,b);
                    Integer other=opposite.putIfAbsent(key,c);
                    if (other==null) constraints.add(new Edge(nodes[a],nodes[b],false));
                    else {
                        shared++;
                        if (c!=other && (s.flags()&1)!=0) constraints.add(new Edge(nodes[c],nodes[other],true));
                    }
                }
            }
            closed=(shared*2==count && opposite.size()==shared);
        }
        edges=constraints.toArray(Edge[]::new);
        table=new int[Integer.highestOneBit(Math.max(4,nodes.length))*4];
        radius=Math.clamp(s.margin(),.0005f,.2f);
        passes=Math.clamp(s.iterations()[1],2,8);
        stretch=saturate(s.stiffness()[0]);
        bend=saturate(s.stiffness()[1]);
        friction=saturate(s.config()[6]);
        massInv=nodes.length/Math.max(.001f,s.mass());
        drag=Math.clamp(s.config()[2],0,10);
        lift=Math.clamp(s.config()[3],0,10);
        damping=(float)Math.pow(1-saturate(s.config()[1]),DT);
        pose=saturate(s.config()[7]);
        volume=closed?saturate(s.config()[5])*saturate(s.stiffness()[2]):0;
        float signed=0;
        if (volume>0) for (int i=0;i<count;i+=3)
            signed+=nodes[faces[i]].rest.dot(nodes[faces[i+1]].rest.cross(nodes[faces[i+2]].rest,n));
        restVolume=signed;
        int groups=(s.flags()&2)!=0 ? Math.clamp(s.clusters(),1,Math.max(1,nodes.length/3)):0;
        patches=new Cluster[groups];
        for (int i=0;i<groups;i++)
            patches[i]=new Cluster(nodes,i*nodes.length/groups,(i+1)*nodes.length/groups);
        coherence=saturate(s.cluster()[2])*(1-saturate(s.cluster()[5]))*saturate(s.stiffness()[1]);
    }

    int size() { return nodes.length; }

    private void targets(float[] posed,boolean reset,int steps,Vector3f shift,float turn) {
        for (Node a:nodes) {
            int k=6*a.index;
            if (a.anchor!=null && !a.pin) a.anchor.q.transform(a.offset,a.goal).add(a.anchor.p);
            else a.goal.set(posed[k],posed[k+1],posed[k+2]);
            if (reset) {
                a.p.set(a.goal); a.last.set(a.goal); a.speed.zero();
            } else if (steps>0) {
                a.p.rotateY(turn).sub(shift);
                a.speed.rotateY(turn);
                a.start.set(a.p);
            } else if (a.fixed()) a.p.set(a.goal);
        }
    }

    private void aerodynamic() {
        if (spec.shape()==1) return;
        float pressure=Math.clamp(spec.config()[4],-50,50);
        if (pressure==0 && drag==0 && lift==0) return;
        for (int j=0;j<faces.length;j+=3) {
            Node a=nodes[faces[j]],b=nodes[faces[j+1]],c=nodes[faces[j+2]];
            b.p.sub(a.p,u).cross(c.p.sub(a.p,v),n);
            float area=n.length()*.5f;
            if (area<1e-10f) continue;
            n.mul(.5f/area);
            u.set(a.speed).add(b.speed).add(c.speed).div(3);
            float normal=u.dot(n);
            // One-sided aero only acts on the front of the face.
            if (spec.aero()==1 || spec.aero()==3) normal=Math.max(0,normal);
            float magnitude=pressure-(drag*Math.abs(normal)+lift*u.length())*normal;
            n.mul(Math.clamp(magnitude*area*massInv*DT/3,-.5f,.5f));
            if (!a.fixed()) a.speed.add(n);
            if (!b.fixed()) b.speed.add(n);
            if (!c.fixed()) c.speed.add(n);
        }
    }

    private void stretch() {
        for (Edge edge:edges) {
            Node a=edge.a,b=edge.b;
            if (a.fixed() && b.fixed()) continue;
            b.p.sub(a.p,u);
            float distance=u.length();
            if (distance<1e-8f) continue;
            float amount=(1-edge.length/distance)*(edge.bend?bend:stretch);
            if (!a.fixed() && !b.fixed()) amount*=.5f;
            if (!a.fixed()) a.p.fma(amount,u);
            if (!b.fixed()) b.p.fma(-amount,u);
        }
    }

    // Preserve signed volume only on closed, consistently oriented triangle skins.
    private void conserveVolume() {
        if (volume<=0 || Math.abs(restVolume)<1e-9f) return;
        for (Node a:nodes) a.normal.zero();
        float current=0;
        for (int i=0;i<faces.length;i+=3) {
            Node a=nodes[faces[i]],b=nodes[faces[i+1]],c=nodes[faces[i+2]];
            current+=a.p.dot(b.p.cross(c.p,n));
            a.normal.add(n);
            b.normal.add(c.p.cross(a.p,n));
            c.normal.add(a.p.cross(b.p,n));
        }
        float denom=0;
        for (Node a:nodes) if (!a.fixed()) denom+=a.normal.lengthSquared();
        if (denom<1e-10f) return;
        float correction=(restVolume-current)*volume/denom;
        for (Node a:nodes) if (!a.fixed()) a.p.add(cap(a.normal.mul(correction),.08f));
    }

    private void contacts(State[] bodies) {
        if (bodies.length==0) return;
        boundsLow.set(Float.POSITIVE_INFINITY); boundsHigh.set(Float.NEGATIVE_INFINITY);
        for (Node a:nodes) { boundsLow.min(a.p); boundsHigh.max(a.p); }
        int remaining=100000;
        for (State b:bodies) {
            if (!intersects(spec.group(),spec.mask(),b.def)) continue;
            float bound=b.bound+radius;
            if (b.p.x+bound<boundsLow.x || b.p.y+bound<boundsLow.y || b.p.z+bound<boundsLow.z
                    || b.p.x-bound>boundsHigh.x || b.p.y-bound>boundsHigh.y || b.p.z-bound>boundsHigh.z) continue;
            for (Node a:nodes) {
                if (a.fixed() || a.p.distanceSquared(b.p)>=bound*bound) continue;
                if (--remaining<0) return;
                b.q.transformInverse(a.p.sub(b.p,u));
                float d;
                if (b.def.shape()==1) d=boxDepth(b.size,u,radius,n);
                else {
                    n.set(u);
                    n.y-=Math.clamp(n.y,-b.half,b.half);
                    float len=n.length();
                    if (len<1e-7f) n.set(1,0,0);
                    else n.div(len);
                    d=b.radius+radius-len;
                }
                if (d<=0) continue;
                b.q.transform(n);
                float h=saturate(spec.config()[b.movable?8:9]);
                float move=Math.min(.25f,d)*h;
                a.p.fma(move,n);
                // Damp slip relative to the obstacle, including its angular velocity.
                a.p.sub(b.p,u);
                v.set(a.p).sub(a.last).fma(-DT,b.velocityAt(u,t));
                v.fma(-v.dot(n),n);
                a.p.fma(-friction,v);
                if (b.movable && b.massInv>0) {
                    float impulse=Math.min(.1f,move/(DT*(massInv+b.effective(u,n))));
                    b.impulse(u,n,-impulse);
                }
            }
        }
    }

    private int hash(int x,int y,int z) {
        return (x*73856093^y*19349663^z*83492791)&(table.length-1);
    }
    private void separate() {
        if ((spec.mask()&(1<<spec.group()))!=0 || spec.config()[10]<=0) return;
        Arrays.fill(table,-1);
        float diameter=radius*2;
        int budget=nodes.length*64;
        // Look only at previously inserted neighbours to handle each pair once.
        for (int i=0;i<nodes.length;i++) {
            Node a=nodes[i];
            int x=(int)Math.floor(a.p.x/diameter),y=(int)Math.floor(a.p.y/diameter),z=(int)Math.floor(a.p.z/diameter);
            for (int dx=-1;dx<=1;dx++) for (int dy=-1;dy<=1;dy++) for (int dz=-1;dz<=1;dz++) {
                int slot=hash(x+dx,y+dy,z+dz);
                for (int j=table[slot];j>=0;j=nodes[j].next) {
                    if (--budget<0) return;
                    Node b=nodes[j];
                    if (b.cx!=x+dx || b.cy!=y+dy || b.cz!=z+dz || b.fixed() && a.fixed()) continue;
                    float d2=a.p.distanceSquared(b.p);
                    if (d2>=diameter*diameter || a.rest.distanceSquared(b.rest)<diameter*diameter) continue;
                    b.p.sub(a.p,n);
                    if (d2<1e-12f) n.set(b.rest).sub(a.rest);
                    n.normalize();
                    float amount=(diameter-(float)Math.sqrt(d2))*saturate(spec.config()[10]);
                    if (!a.fixed() && !b.fixed()) amount*=.5f;
                    if (!a.fixed()) a.p.fma(-amount,n);
                    if (!b.fixed()) b.p.fma(amount,n);
                }
            }
            int slot=hash(x,y,z);
            a.next=table[slot]; table[slot]=i;
            a.cx=x; a.cy=y; a.cz=z;
        }
    }

    private void output(float[] posed) {
        if (spec.shape()==0) {
            for (Node a:nodes) a.normal.zero();
            for (int i=0;i<faces.length;i+=3) {
                Node a=nodes[faces[i]],b=nodes[faces[i+1]],c=nodes[faces[i+2]];
                b.p.sub(a.p,u).cross(c.p.sub(a.p,v),n);
                a.normal.add(n); b.normal.add(n); c.normal.add(n);
            }
        }
        for (Node a:nodes) {
            int k=a.index*6;
            posed[k]=a.p.x; posed[k+1]=a.p.y; posed[k+2]=a.p.z;
            if (a.normal.lengthSquared()>1e-12f) {
                a.normal.normalize();
                posed[k+3]=a.normal.x; posed[k+4]=a.normal.y; posed[k+5]=a.normal.z;
            }
        }
    }

    FactoryTerrain terrain=FactoryTerrain.EMPTY;
    private final Vector3f groundNormal=new Vector3f();
    void solve(float[] posed,State[] bodies,boolean reset,int steps,Vector3f shift,float turn) {
        targets(posed,reset || !initialized,steps,shift,turn);
        if (reset) for (Cluster patch:patches) patch.rotation.identity();
        if (initialized && !reset) for (int i=1;i<=steps;i++) {
            aerodynamic();
            for (Node a:nodes) {
                a.last.set(a.p);
                if (a.fixed()) a.p.set(a.start).lerp(a.goal,(float)i/steps);
                else {
                    a.speed.y-=G*DT;
                    a.p.fma(DT,cap(a.speed.mul(damping),15)).lerp(a.goal,pose);
                }
            }
            for (Cluster patch:patches) patch.match(nodes,coherence,u,v,t);
            for (int k=0;k<passes;k++) stretch();
            conserveVolume();
            separate();
            contacts(bodies);
            if(terrain.boxes.length>0) for(Node node:nodes)
                if(!node.fixed())terrain.project(node.p,node.last,radius,groundNormal);
            for (Node a:nodes) {
                if (!a.p.isFinite() || a.p.distanceSquared(a.goal)>64) {
                    a.p.set(a.goal); a.speed.zero();
                } else cap(a.p.sub(a.last,a.speed).mul(1/DT),15);
            }
        }
        initialized=true;
        output(posed);
    }
}
