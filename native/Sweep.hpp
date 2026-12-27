#pragma once
#include <BulletCollision/NarrowPhaseCollision/btContinuousConvexCollision.h>
#include <BulletCollision/NarrowPhaseCollision/btGjkEpaPenetrationDepthSolver.h>
#include <BulletCollision/NarrowPhaseCollision/btVoronoiSimplexSolver.h>

// Post-solve CCD. Bullet's swept sphere underestimates the ends of a thin PMX box or capsule.
// Keep the ordinary contact/friction solver for resting contacts and use full convex casts
// to catch fast transit between two solves. Shapes here are all convex PMX primitives.
namespace sweep {
struct Bounds {
    btVector3 lo,hi;
    Bounds(const btVector3& a,const btVector3& b, float radius=0) : lo(a),hi(a) {
        lo.setMin(b);hi.setMax(b);
        const btVector3 pad(radius,radius,radius);
        lo-=pad;hi+=pad;
    }
    bool overlaps(const Bounds& other) const {
        return TestAabbAgainstAabb2(lo,hi,other.lo,other.hi);
    }
};

struct Collider {
    btRigidBody* body;
    btTransform from,to;
    Bounds bounds;
    Collider(btRigidBody* b, const btTransform& start) :
        body(b),from(start),to(b->getWorldTransform()),bounds(from.getOrigin(),to.getOrigin()) {
        auto* shape=b->getCollisionShape();
        btVector3 low,high;
        shape->getAabb(from,low,high);
        bounds.lo.setMin(low);bounds.hi.setMax(high);
        shape->getAabb(to,low,high);
        bounds.lo.setMin(low);bounds.hi.setMax(high);
    }
    bool accepts(const btCollisionObject& obj) const {
        const auto* a=body->getBroadphaseHandle();
        const auto* b=obj.getBroadphaseHandle();
        return (a->m_collisionFilterMask & b->m_collisionFilterGroup)
            && (b->m_collisionFilterMask & a->m_collisionFilterGroup);
    }
    bool terrain() const { return body->getUserIndex()==-2; }
    btVector3 motion() const { return to.getOrigin()-from.getOrigin(); }

    // A contact plane in the collider frame at first impact. Transport that plane to
    // the final pose, retain the tangential component and only remove inward motion.
    bool project(const btVector3& start, btVector3& end, float radius, btVector3& normal) const {
        const btVector3 a=from.invXform(start), b=to.invXform(end), delta=b-a;
        const auto* shape=body->getCollisionShape();
        btVector3 n;
        float limit, impact=0;
        if(shape->getShapeType()==BOX_SHAPE_PROXYTYPE) {
            const auto* box=static_cast<const btBoxShape*>(shape);
            const btVector3 half=box->getHalfExtentsWithMargin()+btVector3(radius,radius,radius);
            float enter=-SIMD_INFINITY, leave=1;
            int axis=-1;
            for(int i=0;i<3;++i) {
                if(btFabs(delta[i])<1e-8f) {
                    if(btFabs(a[i])>half[i])return false;
                    continue;
                }
                const float t=-a[i]/delta[i], span=half[i]/btFabs(delta[i]);
                if(t-span>enter){axis=i;enter=t-span;}
                leave=btMin(leave,t+span);
            }
            if(leave<0 || enter>leave)return false;
            n.setZero();
            if(enter<0) {
                // Initial overlap, e.g. a block was placed beside the player.
                axis=(a.absolute()-half).maxAxis();
                n[axis]=a[axis]<0?-1.f:1.f;
            } else {
                n[axis]=delta[axis]>0?-1.f:1.f;
            }
            limit=half[axis];
        } else {
            // Sphere and PMX Y capsule: intersect the segment with an infinite
            // cylinder restricted to the shaft plus two spherical caps.
            float half=0;
            if(shape->getShapeType()==CAPSULE_SHAPE_PROXYTYPE) {
                const auto* capsule=static_cast<const btCapsuleShape*>(shape);
                half=capsule->getHalfHeight();radius+=capsule->getRadius();
            } else radius+=static_cast<const btSphereShape*>(shape)->getRadius();
            const float y=std::clamp(a.y(),-half,half);
            btVector3 offset=a-btVector3(0,y,0);
            if(offset.length2()>radius*radius) {
                float first=2;
                auto test=[&](btVector3 d,btVector3 v,bool shaft) {
                    const float vv=v.length2(), dv=d.dot(v);
                    if(vv<1e-16f || dv>=0)return;
                    const float disc=dv*dv-vv*(d.length2()-radius*radius);
                    if(disc<0)return;
                    const float t=(-dv-btSqrt(disc))/vv;
                    if(t<0 || t>1 || t>=first || (shaft && btFabs(a.y()+t*delta.y())>half))return;
                    first=t;offset=d+v*t;
                };
                if(half>0) {
                    test(btVector3(a.x(),0,a.z()),btVector3(delta.x(),0,delta.z()),true);
                    test(a+btVector3(0,half,0),delta,false);
                }
                test(a-btVector3(0,half,0),delta,false);
                if(first>1)return false;
                impact=first;
            }
            n=offset.length2()>1e-14f?offset.normalized():btVector3(1,0,0);
            limit=radius+btFabs(n.y())*half;
        }
        float depth=limit-n.dot(b);
        if(!(depth>1e-6f))return false;
        normal=to.getBasis()*n;
        if(shape->getShapeType()!=BOX_SHAPE_PROXYTYPE && motion().length2()>4*radius*radius) {
            // A fast round driver can carry a contact farther than its diameter
            // before the next solve. Transport the contact point for this pass
            // rather than letting its tangent plane stretch an entire panel.
            auto contact=a+delta*impact;
            end=to*(contact+n*(limit-n.dot(contact)));
        } else end+=normal*depth;
        return true;
    }
};

inline void clip(btVector3& velocity,const btVector3& n) {
    const float speed=velocity.dot(n);
    if(speed<0)velocity-=n*speed;
}

inline bool stop(btRigidBody& body,const btTransform& start,const Collider& target) {
    auto end=body.getWorldTransform();
    auto travel=end.getOrigin()-start.getOrigin()-target.motion();
    if(travel.length2()<1e-6f || !target.accepts(body))return false;
    const auto* geom=body.getCollisionShape();
    if(geom->getShapeType()==SPHERE_SHAPE_PROXYTYPE && target.terrain()) {
        btVector3 n;
        if(!target.project(start.getOrigin(),end.getOrigin(),
                static_cast<const btSphereShape*>(geom)->getRadius(),n))return false;
        auto v=body.getLinearVelocity();
        clip(v,n);
        body.setLinearVelocity(v);
        body.setCenterOfMassTransform(end);
        return true;
    }
    btVoronoiSimplexSolver simplex;
    btGjkEpaPenetrationDepthSolver depth;
    auto* shape=static_cast<const btConvexShape*>(body.getCollisionShape());
    auto* other=static_cast<const btConvexShape*>(target.body->getCollisionShape());
    btContinuousConvexCollision cast(shape,other,&simplex,&depth);
    btConvexCast::CastResult result;
    if(!cast.calcTimeOfImpact(start,end,target.from,target.to,result))return false;
    if(!(result.m_normal.length2()>.5f && result.m_fraction>=0 && result.m_fraction<1))return false;
    const auto n=result.m_normal.normalized();
    const float inward=-n.dot(travel);
    if(inward<=1e-5f)return false;
    end.getOrigin()+=n*(inward*(1-result.m_fraction));
    auto v=body.getLinearVelocity();
    clip(v,n);
    body.setLinearVelocity(v);
    body.setCenterOfMassTransform(end);
    return true;
}
} // namespace sweep
