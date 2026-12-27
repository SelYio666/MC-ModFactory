package factory.mod_@ID@;

import java.util.Arrays;
import java.util.Comparator;
import java.util.ArrayList;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * Per-player PMX simulation, in the same Y-up, metre-sized frame as the mesh.
 * Predict positions, project joint limits and contacts, then solve contact velocities.
 * No client or server globals. The only inputs are the animated pose and game clock.
 */
final class FactoryDynamics {
    record Body(int bone,int group,int mask,int shape,float[] size,float[] pos,float[] rot,
                float mass,float linear,float angular,float bounce,float friction,int mode) {}
    record Joint(int type,int a,int b,float[] pos,float[] rot,float[] min,float[] max,
                 float[] rmin,float[] rmax,float[] spring,float[] twist) {}
    record Soft(int shape,int material,int group,int mask,int flags,int distance,int clusters,
                float mass,float margin,int aero,float[] config,float[] cluster,int[] iterations,
                float[] stiffness,int[][] anchors,int[] pins) {}

    static final float DT=1f/60f, G=9.80665f;
    private static final int SUBSTEPS=10, PASSES=5;
    static void check(boolean ok) {
        if (!ok) throw new IllegalArgumentException("Invalid PMX dynamics data");
    }
    static void numbers(float[] values,int count) {
        check(values!=null && values.length==count);
        for (float f:values) check(Float.isFinite(f) && Math.abs(f)<1e8f);
    }
    static Vector3f vec(float[] xyz) {
        numbers(xyz,3);
        return new Vector3f(xyz[0],xyz[1],xyz[2]);
    }
    static float saturate(float x) { return Math.clamp(x,0f,1f); }
    static Vector3f cap(Vector3f v,float bound) {
        if (!v.isFinite()) v.zero();
        else if (v.lengthSquared()>bound*bound) v.normalize(bound);
        return v;
    }
    private static Quaternionf rotation(float[] xyz) {
        numbers(xyz,3);
        return new Quaternionf().rotationXYZ(xyz[0],xyz[1],xyz[2]);
    }
    private static void rotate(Quaternionf q, Vector3f delta) {
        float angle=delta.length();
        if (angle>1e-8f && Float.isFinite(angle)) {
            float half=.5f*Math.min(.45f,angle), f=(float)Math.sin(half)/angle;
            q.premul(delta.x*f,delta.y*f,delta.z*f,(float)Math.cos(half)).normalize();
        }
    }

    static final class State {
        final Body def;
        final Vector3f base, size, inertia=new Vector3f();
        final Quaternionf rest, q=new Quaternionf(), startQ=new Quaternionf(), goalQ=new Quaternionf();
        final Vector3f p=new Vector3f(), v=new Vector3f(), w=new Vector3f();
        final Vector3f start=new Vector3f(), goal=new Vector3f();
        final Vector3f old=new Vector3f(), temp=new Vector3f();
        final Quaternionf oldQ=new Quaternionf(), delta=new Quaternionf();
        final Vector3f[] axes={new Vector3f(), new Vector3f(), new Vector3f()};
        final float massInv, radius, half, bound, drag, damping;
        final boolean movable;
        float left;
        State(Body d,int n) {
            def=d;
            check(d.bone>=-1 && d.bone<n && d.shape>=0 && d.shape<=2 && d.mode>=0 && d.mode<=2);
            check(d.group>=0 && d.group<16);
            numbers(new float[]{d.mass,d.linear,d.angular,d.bounce,d.friction},5);
            base=vec(d.pos);
            rest=rotation(d.rot);
            size=vec(d.size).absolute().max(new Vector3f(.0001f));
            radius=size.x;
            half=d.shape==2 ? size.y*.5f : 0;
            bound=d.shape==1 ? size.length() : radius+half;
            movable=d.mode!=0 && d.mass>0;
            float inv=movable ? 1f/Math.max(d.mass,.0001f) : 0;
            massInv=d.mode==2 ? 0 : inv;
            drag=(float)Math.pow(1-saturate(d.linear),DT);
            damping=(float)Math.pow(1-saturate(d.angular),DT);
            float x=size.x*size.x,y=size.y*size.y,z=size.z*size.z;
            if (d.shape==0) inertia.set(.4f*x);
            else if (d.shape==1) inertia.set((y+z)/3,(x+z)/3,(x+y)/3);
            else {
                // Cylinder plus hemispherical caps about the local Y axis.
                float fc=3*half/(3*half+2*radius);
                float i=fc*(x/4+half*half/3)+(1-fc)*(.4f*x+half*half+.75f*half*radius);
                inertia.set(i,(.4f+.1f*fc)*x,i);
            }
            inertia.set(inv/Math.max(1e-7f,inertia.x),inv/Math.max(1e-7f,inertia.y),inv/Math.max(1e-7f,inertia.z));
        }
        void target(Matrix4f[] skin) {
            if (def.bone<0) {
                goal.set(base);
                goalQ.set(rest);
            } else {
                Matrix4f m=skin[def.bone];
                m.transformPosition(base,goal);
                goalQ.setFromNormalized(m).mul(rest).normalize();
            }
        }
        void reset() {
            p.set(goal); q.set(goalQ); v.zero(); w.zero();
            old.set(p); oldQ.set(q); start.set(p); startQ.set(q);
            axes();
        }
        boolean resolveInitial(FactoryTerrain terrain) {
            if(terrain.boxes.length==0 || !movable || def.mode()!=1)return false;
            // Use the sphere or the inscribed radius of a box. Sample both cap centres as well.
            float r=def.shape()==1?Math.min(size.x,Math.min(size.y,size.z)):radius;
            boolean changed=terrain.project(p,p,r,temp);
            if(def.shape()==2)for(int end:new int[]{-1,1}){
                var offset=q.transform(new Vector3f(0,end*half,0));
                var centre=offset.add(p,new Vector3f());
                if(terrain.project(centre,centre,r,temp)){
                    p.set(centre).sub(offset);
                    changed=true;
                }
            }
            if(changed){old.set(p);start.set(p);axes();}
            return changed;
        }
        void move(Vector3f shift,float turn) {
            p.rotateY(turn).sub(shift);
            q.rotateLocalY(turn);
            v.rotateY(turn); w.rotateY(turn);
            start.set(p); startQ.set(q);
        }
        void predict(float fraction) {
            old.set(p); oldQ.set(q);
            if (massInv>0) {
                v.y-=G*DT;
                p.fma(DT,cap(v.mul(drag),25));
            } else p.set(start).lerp(goal,fraction);
            if (movable) rotate(q,temp.set(cap(w.mul(damping),24)).mul(DT));
            else q.set(startQ).slerp(goalQ,fraction);
        }
        void velocity() {
            cap(p.sub(old,v).mul(1/DT),25);
            oldQ.conjugate(delta).premul(q);
            float s=delta.w<0 ? -2/DT : 2/DT;
            cap(w.set(delta.x*s,delta.y*s,delta.z*s),24);
            if (!q.isFinite() || !p.isFinite() || p.distanceSquared(goal)>256) reset();
        }
        void axes() {
            q.transform(1,0,0,axes[0]);
            q.transform(0,1,0,axes[1]);
            q.transform(0,0,1,axes[2]);
            left=p.x-bound;
        }
        float extent(Vector3f n) {
            if (def.shape!=1) return radius+half*Math.abs(n.dot(axes[1]));
            return Math.abs(axes[0].dot(n))*size.x+Math.abs(axes[1].dot(n))*size.y+Math.abs(axes[2].dot(n))*size.z;
        }
        // Inverse inertia in the current orientation; the diagonal is in rest space.
        Vector3f inverse(Vector3f a) {
            q.transformInverse(a).mul(inertia);
            return q.transform(a);
        }
        float angular(Vector3f axis) {
            return movable ? inverse(temp.set(axis)).dot(axis) : 0;
        }
        float effective(Vector3f r,Vector3f n) {
            if (!movable) return 0;
            q.transformInverse(r.cross(n,temp));
            return massInv+temp.x*temp.x*inertia.x+temp.y*temp.y*inertia.y+temp.z*temp.z*inertia.z;
        }
        void twist(Vector3f axis,float length) {
            if (movable) rotate(q,inverse(temp.set(axis)).mul(length));
        }
        void project(Vector3f r,Vector3f n,float lambda) {
            if (!movable) return;
            p.fma(lambda*massInv,n);
            rotate(q,inverse(r.cross(n,temp)).mul(lambda));
        }
        void impulse(Vector3f r,Vector3f n,float lambda) {
            if (!movable) return;
            v.fma(lambda*massInv,n);
            w.fma(lambda,inverse(r.cross(n,temp)));
        }
        Vector3f velocityAt(Vector3f arm,Vector3f dest) {
            return w.cross(arm,dest).add(v);
        }
    }

    private static final class Link {
        final State a,b;
        final Joint def;
        final Vector3f ra,rb;
        final Quaternionf qa,qb;
        Link(Joint d,State a,State b) {
            this.a=a; this.b=b; def=d;
            check(d.type>=0 && d.type<=5);
            numbers(d.min,3); numbers(d.max,3); numbers(d.rmin,3); numbers(d.rmax,3);
            numbers(d.spring,3); numbers(d.twist,3);
            ra=a.rest.transformInverse(vec(d.pos).sub(a.base));
            rb=b.rest.transformInverse(vec(d.pos).sub(b.base));
            qa=a.rest.difference(rotation(d.rot),new Quaternionf());
            qb=b.rest.difference(rotation(d.rot),new Quaternionf());
        }
    }

    private static final class Contact {
        final Vector3f normal=new Vector3f(), hit=new Vector3f(), ra=new Vector3f(), rb=new Vector3f();
        float penetration;
    }

    private final State[] bodies, sorted;
    private FactoryBullet nativeWorld;
    private FactoryTerrain terrain=FactoryTerrain.EMPTY;
    private boolean groundEnabled;
    private final Vector3f normal=new Vector3f();
    private int javaHits;
    boolean bulletActive(){return nativeWorld!=null;}
    int bulletSteps(){return bulletActive()?nativeWorld.ticks:0;}
    int bulletVersion(){return bulletActive()?326:0;}
    int terrainBoxes(){return terrain.boxes.length/6;}
    int groundHits(){return bulletActive()?nativeWorld.groundHits:javaHits;}
    int clothHits(){return bulletActive()?nativeWorld.clothHits:0;}
    void terrain(FactoryTerrain boxes){terrain=groundEnabled?boxes:FactoryTerrain.EMPTY;}
    boolean terrainEnabled(){return groundEnabled;}
    void close(){if(nativeWorld!=null){nativeWorld.close();nativeWorld=null;}}
    private void fallback(Throwable cause){
        close();
        System.getLogger("factory.mod_@ID@.physics").log(System.Logger.Level.WARNING,
            "Bullet simulation failed, switching to Java constraints",cause);
        time=Double.NaN;
    }
    private final Link[] joints;
    private final FactoryCloth[] cloths;
    private final float[][] bones;
    private final State[] controlled;
    private final int[] order;
    private final Matrix4f[] before;
    private final Matrix4f correction=new Matrix4f();
    private final boolean[] modified;
    private final Contact contact=new Contact();
    private final Vector3f shift=new Vector3f(), t0=new Vector3f(), t1=new Vector3f(), t2=new Vector3f();
    private final Vector3f t3=new Vector3f(), t4=new Vector3f();
    private final Quaternionf q0=new Quaternionf(),q1=new Quaternionf();
    private double time=Double.NaN,x0,y0,z0;
    private int steps;
    private float turn,yaw0;
    private boolean reset;
    private static final Comparator<State> BY_X = Comparator.comparingDouble(s->s.left);

    FactoryDynamics(Body[] defs,Joint[] links,Soft[] soft,float[][] bones,float[][] vertices,int[] indices,int[] materialCounts) {
        check(defs.length<=512 && links.length<=1024 && soft.length<=64 && bones.length<=2048);
        this.bones=bones;
        controlled=new State[bones.length];
        modified=new boolean[bones.length];
        before=new Matrix4f[bones.length];
        order=new int[bones.length];
        // Parents can follow children in PMX. Resolve the order only once.
        int k=0;
        while (k<bones.length) {
            int count=k;
            for (int i=0;i<bones.length;i++) {
                int parent=(int)bones[i][0];
                check(parent>=-1 && parent<bones.length);
                if (before[i]==null && (parent<0 || before[parent]!=null)) {
                    order[k++]=i;
                    before[i]=new Matrix4f();
                }
            }
            check(count!=k);
        }
        bodies=new State[defs.length];
        for (int i=0;i<bodies.length;i++) {
            State s=bodies[i]=new State(defs[i],bones.length);
            if (s.movable && s.def.bone>=0) controlled[s.def.bone]=s;
        }
        sorted=bodies.clone();
        State world=new State(new Body(-1,0,0,0,new float[3],new float[3],new float[3],0,0,0,0,0,0),0);
        joints=new Link[links.length];
        for (int i=0;i<links.length;i++) {
            Joint j=links[i];
            check(j.a>=-1 && j.a<bodies.length && j.b>=-1 && j.b<bodies.length);
            joints[i]=new Link(j,j.a==-1?world:bodies[j.a],j.b==-1?world:bodies[j.b]);
        }
        var list=new ArrayList<FactoryCloth>();
        int budget=12000,faceBudget=180000;
        for (Soft s:soft) {
            check(s.material>=0 && s.material<materialCounts.length);
            int start=0;
            for (int i=0;i<s.material;i++) start+=materialCounts[i];
            int count=materialCounts[s.material];
            if (count==0) continue;
            faceBudget-=count;
            check(faceBudget>=0);
            var cloth=new FactoryCloth(s,vertices,indices,start,count,bodies);
            budget-=cloth.size();
            check(budget>=0);
            list.add(cloth);
        }
        cloths=list.toArray(FactoryCloth[]::new);
    }
    FactoryDynamics(Body[] defs,Joint[] links,Soft[] soft,float[][] bones,float[][] vertices,int[] indices,
                    int[] counts,String backend,boolean ground,int iterations) {
        this(defs,links,soft,bones,vertices,indices,counts);
        groundEnabled=ground;
        if(!"java".equals(backend)){
            try{
                if(FactoryBullet.available())
                    nativeWorld=new FactoryBullet(bodies,links,soft,vertices,indices,counts,Math.clamp(iterations,4,48));
            }catch(RuntimeException|LinkageError ex){fallback(ex);}
        }
    }

    private static float correction(float value,float low,float high,float stiffness,float inverseMass) {
        float target=low<=high ? Math.clamp(value,low,high) : value;
        float c=Math.max(stiffness,0)*DT*DT*inverseMass/PASSES;
        // Stable implicit spring toward the bind frame even at low body mass.
        return value-target+target*(c/(1+c));
    }
    private void constrain(Link l) {
        State a=l.a,b=l.b;
        if (a==b || (!a.movable && !b.movable)) return;
        Joint d=l.def;
        a.q.mul(l.qa,q0);
        b.q.mul(l.qb,q1);
        q0.difference(q1,q1).normalize().getEulerAnglesXYZ(t0);
        for (int i=0;i<3;i++) {
            q0.transform(t1.zero().setComponent(i,1));
            boolean point=d.type==2, cone=d.type==3, slider=d.type==4, hinge=d.type==5;
            if (!point) {
                float w=a.angular(t1)+b.angular(t1);
                if (w>0) {
                    boolean lock=slider && i!=0 || hinge && i!=2;
                    float c=correction(t0.get(i),lock?0:d.rmin[i],lock?0:d.rmax[i],d.type==0?d.twist[i]:0,w);
                    // Rigid bodies rotate around the joint frame, not the model origin.
                    float angle=Math.clamp(c,-.45f,.45f)*.82f/w;
                    a.twist(t1,angle);
                    b.twist(t1,-angle);
                }
            }
            a.q.transform(l.ra,t2);
            b.q.transform(l.rb,t3);
            float w=a.effective(t2,t1)+b.effective(t3,t1);
            if (w<=0) continue;
            float delta=t4.set(b.p).add(t3).sub(a.p).sub(t2).dot(t1);
            boolean lock=point || cone || hinge || slider && i!=0;
            float c=correction(delta,lock?0:d.min[i],lock?0:d.max[i],d.type==0?d.spring[i]:0,w);
            float lambda=Math.clamp(c,-.35f,.35f)*.84f/w;
            a.project(t2,t1,lambda);
            b.project(t3,t1,-lambda);
        }
    }

    static boolean intersects(int group,int mask,Body b) {
        return (mask&(1<<b.group))==0 && (b.mask&(1<<group))==0;
    }
    private boolean separating(Vector3f axis,State a,State b) {
        if (axis.lengthSquared()<1e-10f) return false;
        t3.set(axis).normalize();
        float dist=t0.dot(t3);
        float depth=a.extent(t3)+b.extent(t3)-Math.abs(dist);
        if (depth<=0) return true;
        if (depth<contact.penetration) {
            contact.penetration=depth;
            contact.normal.set(t3).mul(dist>=0?1:-1);
        }
        return false;
    }
    private boolean boxes(State a,State b) {
        // SAT: six face axes, then all nine edge cross products.
        b.p.sub(a.p,t0);
        contact.penetration=Float.POSITIVE_INFINITY;
        for (Vector3f n:a.axes) if (separating(n,a,b)) return false;
        for (Vector3f n:b.axes) if (separating(n,a,b)) return false;
        for (Vector3f n:a.axes) for (Vector3f m:b.axes) if (separating(n.cross(m,t2),a,b)) return false;
        // Approximate the contact patch centroid by mutual closest points.
        a.q.transformInverse(t0,t1);
        b.q.transformInverse(t0,t2).negate();
        for (int i=0;i<3;i++) {
            t1.setComponent(i,Math.clamp(t1.get(i),-a.size.get(i),a.size.get(i)));
            t2.setComponent(i,Math.clamp(t2.get(i),-b.size.get(i),b.size.get(i)));
        }
        contact.hit.set(a.q.transform(t1)).add(a.p).add(b.q.transform(t2)).add(b.p).mul(.5f);
        return true;
    }
    private boolean capsules(State a,State b) {
        // Closest segment points; a sphere is a zero-length capsule.
        Vector3f u=a.axes[1],v=b.axes[1];
        a.p.sub(b.p,t0);
        float uv=u.dot(v),ax=u.dot(t0),bx=v.dot(t0);
        float den=1-uv*uv;
        float s=den>1e-6f?Math.clamp((uv*bx-ax)/den,-a.half,a.half):0;
        float t=Math.clamp(bx+uv*s,-b.half,b.half);
        s=Math.clamp(uv*t-ax,-a.half,a.half);
        t1.set(a.p).fma(s,u);
        t2.set(b.p).fma(t,v);
        Vector3f n=t2.sub(t1,contact.normal);
        float len=n.length();
        contact.penetration=a.radius+b.radius-len;
        if (contact.penetration<=0) return false;
        if (len<1e-6f) {
            u.cross(v,n);
            if (n.lengthSquared()<1e-6f) n.set(a.axes[0]);
            n.normalize();
        } else n.div(len);
        contact.hit.set(t1).fma(a.radius-contact.penetration*.5f,n);
        return true;
    }
    // Signed sphere-vs-shape penetration and outward body normal. Coordinates in body space.
    static float boxDepth(Vector3f size,Vector3f point,float radius,Vector3f n) {
        n.set(point);
        for (int i=0;i<3;i++) {
            float h=size.get(i),p=point.get(i);
            n.setComponent(i,p-Math.clamp(p,-h,h));
        }
        float l=n.length();
        if (l>1e-7f) {
            n.div(l);
            return radius-l;
        }
        float nearest=Float.POSITIVE_INFINITY;
        int face=0;
        for (int i=0;i<3;i++) {
            float d=size.get(i)-Math.abs(point.get(i));
            if (d<nearest) { nearest=d; face=i; }
        }
        n.zero().setComponent(face,point.get(face)>=0?1:-1);
        return radius+nearest;
    }
    private boolean boxCapsule(State a,State b) {
        b.q.transformInverse(a.p.sub(b.p,t0));
        b.q.transformInverse(a.axes[1],t1);
        float lo=-a.half,hi=a.half;
        // Squared distance from a segment to the AABB is convex along the segment.
        if (a.half>0) for (int k=0;k<12;k++) {
            float mid=.5f*(lo+hi);
            t2.set(t0).fma(mid,t1);
            float derivative=0;
            for (int i=0;i<3;i++) {
                float v=t2.get(i),s=b.size.get(i);
                derivative+=(v-Math.clamp(v,-s,s))*t1.get(i);
            }
            if (Math.abs(derivative)<1e-7f) { lo=hi=mid; break; }
            if (derivative<0) lo=mid; else hi=mid;
        }
        t2.set(t0).fma(.5f*(lo+hi),t1);
        float d=boxDepth(b.size,t2,a.radius,contact.normal);
        if (d<=0) return false;
        b.q.transform(contact.normal).negate();
        b.q.transform(t2,contact.hit).add(b.p).fma(a.radius-d*.5f,contact.normal);
        contact.penetration=d;
        return true;
    }
    private void collide(State a,State b) {
        if (a.def.shape==1 && b.def.shape!=1) { State swap=a; a=b; b=swap; }
        if (!(a.def.shape==1?boxes(a,b):b.def.shape==1?boxCapsule(a,b):capsules(a,b))) return;
        Vector3f n=contact.normal,ra=contact.ra,rb=contact.rb;
        contact.hit.sub(a.p,ra);
        contact.hit.sub(b.p,rb);
        float w=a.effective(ra,n)+b.effective(rb,n);
        if (w<1e-10f) return;
        float dp=Math.max(0,Math.min(.2f,contact.penetration-.00001f))*.85f/w;
        // Split positional correction out of the velocity update.
        a.project(ra,n,-dp); b.project(rb,n,dp);
        Vector3f rel=b.velocityAt(rb,t0).sub(a.velocityAt(ra,t1));
        float closing=rel.dot(n);
        if (closing>=0) return;
        float e=closing<-.3f?saturate(a.def.bounce*b.def.bounce):0;
        float j=-closing*(1+e)/w;
        a.impulse(ra,n,-j); b.impulse(rb,n,j);
        rel.fma(-closing,n);
        float speed=rel.length();
        if (speed>1e-6f) {
            rel.div(speed);
            float denom=a.effective(ra,rel)+b.effective(rb,rel);
            if (denom>0) {
                float friction=(float)Math.sqrt(Math.max(0,a.def.friction*b.def.friction));
                float jt=Math.min(friction*j,speed/denom);
                a.impulse(ra,rel,jt); b.impulse(rb,rel,-jt);
            }
        }
    }

    private void integrate(float fraction) {
        for (State b:bodies) b.predict(fraction);
        for (int pass=0;pass<PASSES;pass++) for (Link joint:joints) constrain(joint);
        for(State b:bodies){
            boolean hit=b.movable&&b.def.mode()==1&&terrain.boxes.length>0&&
                    terrain.project(b.p,b.old,b.radius,normal);
            b.velocity();
            if(hit){
                javaHits++;
                float speed=normal.dot(b.v);
                if(speed<0)b.v.fma(-(1+saturate(b.def.bounce()))*speed,normal);
            }
            b.axes();
        }
        Arrays.sort(sorted,BY_X);
        int budget=12000;
        outer:for (int i=0;i<sorted.length;i++) {
            State a=sorted[i];
            for (int j=i+1;j<sorted.length;j++) {
                State b=sorted[j];
                if (b.left>a.p.x+a.bound) break;
                if ((!a.movable && !b.movable) || !intersects(a.def.group,a.def.mask,b.def)) continue;
                float reach=a.bound+b.bound;
                if (a.p.distanceSquared(b.p)>=reach*reach) continue;
                if (--budget<0) break outer;
                collide(a,b);
            }
        }
    }
    private void driveBones(Matrix4f[] skin) {
        for (int i:order) {
            State s=controlled[i];
            int parent=(int)bones[i][0];
            boolean inherit=parent>=0 && modified[parent];
            modified[i]=s!=null || inherit;
            if (!modified[i]) continue;
            Matrix4f m=skin[i];
            before[i].set(m);
            if (inherit) {
                before[parent].invertAffine(correction);
                correction.mul(m);
                skin[parent].mul(correction,m);
            }
            if (s==null) continue;
            // Undo the rigid bind transform. Mode 2 leaves the animated joint centre in place.
            s.rest.conjugate(q0).premul(s.q).normalize();
            float[] b=bones[i];
            if (s.def.mode==2) {
                t0.set(b[1],b[2],b[3]);
                m.transformPosition(t0,t1);
            } else {
                t0.set(s.base);
                t1.set(s.p);
            }
            m.translation(t1).rotate(q0).translate(-t0.x,-t0.y,-t0.z);
        }
    }

    void step(double seconds,double x,double y,double z,float yaw,Matrix4f[] skin,float[][] impulses) {
        check(Double.isFinite(seconds) && Double.isFinite(x) && Double.isFinite(y)
              && Double.isFinite(z) && Float.isFinite(yaw));
        for (State b:bodies) b.target(skin);
        double elapsed=seconds-time;
        shift.set((float)(x-x0),(float)(y-y0),(float)(z-z0)).rotateY((float)Math.toRadians(yaw));
        turn=(float)Math.toRadians(Math.IEEEremainder(yaw-yaw0,360));
        reset=!Double.isFinite(elapsed) || elapsed<-.001 || elapsed>.25 || shift.lengthSquared()>16;
        if(terrain.boxes.length>0)terrain.frame(x,y,z,yaw);
        if(nativeWorld!=null){
            try{
                steps=reset?0:Math.clamp((int)Math.floor(elapsed*60+1e-5),0,SUBSTEPS);
                nativeWorld.advance(reset,steps,x,y,z,yaw,terrain,impulses);
                if(reset||steps>0){
                    time=reset||elapsed*60>SUBSTEPS?seconds:time+steps/60.0;
                    x0=x;y0=y;z0=z;yaw0=yaw;
                }
                driveBones(skin);
                return;
            }catch(RuntimeException|LinkageError ex){fallback(ex);reset=true;}
        }
        steps=0;
        if (reset) {
            time=seconds;
            for(State b:bodies){b.reset();b.resolveInitial(terrain);}
        } else {
            steps=Math.clamp((int)Math.floor(elapsed*60+1e-5),0,SUBSTEPS);
            if (steps>0) {
                time=elapsed*60>SUBSTEPS?seconds:time+steps/60.0;
                for (State b:bodies) b.move(shift,turn);
                if (impulses!=null) for (float[] a:impulses) {
                    numbers(a,8);
                    check(a[0]>=0 && a[0]<bodies.length);
                    State b=bodies[(int)a[0]];
                    if (!b.movable) continue;
                    t0.set(a[2],a[3],a[4]); t1.set(a[5],a[6],a[7]);
                    if (a[1]!=0) { b.q.transform(t0); b.q.transform(t1); }
                    b.v.fma(b.massInv,t0);
                    b.w.add(b.inverse(t1));
                }
                for (int i=1;i<=steps;i++) integrate((float)i/steps);
            }
        }
        if (steps>0 || reset) { x0=x; y0=y; z0=z; yaw0=yaw; }
        driveBones(skin);
    }

    void cloth(float[] posed) {
        if(nativeWorld!=null){
            try{nativeWorld.cloth(posed);return;}
            catch(RuntimeException|LinkageError ex){fallback(ex);reset=true;}
        }
        for (FactoryCloth cloth:cloths){
            cloth.terrain=terrain;
            cloth.solve(posed,bodies,reset,steps,shift,turn);
        }
    }
}
