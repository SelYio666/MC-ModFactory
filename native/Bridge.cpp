// MC-ModFactory C ABI. Own one single-threaded, Y-up Bullet world per remote or local player.
#include <btBulletDynamicsCommon.h>
#include <BulletSoftBody/btSoftRigidDynamicsWorld.h>
#include <BulletSoftBody/btSoftBodyRigidBodyCollisionConfiguration.h>
#include <BulletSoftBody/btSoftBody.h>
#include <algorithm>
#include <cmath>
#include <memory>
#include <vector>
#include <stdexcept>
#include "Joints.hpp"
#include "Cloth.hpp"

#define API extern "C" __declspec(dllexport)
namespace {
constexpr int LAND=1<<16;
constexpr int LIMIT=512;
bool valid(const float* a,int n) {
    if (!a && n) return false;
    for(int i=0;i<n;i++) if(!std::isfinite(a[i]) || std::abs(a[i])>1e7f) return false;
    return true;
}
btVector3 vec(const float* a) { return btVector3(a[0],a[1],a[2]); }
btTransform transform(const float* a) {
    btQuaternion q(a[3],a[4],a[5],a[6]);
    if(q.length2()<1e-9f) throw std::invalid_argument("zero quaternion");
    return btTransform(q.normalized(),vec(a));
}
void write(const btTransform& t,float* p) {
    auto q=t.getRotation().normalized();
    for(int i=0;i<3;i++) p[i]=t.getOrigin()[i];
    for(int i=0;i<4;i++) p[i+3]=q[i];
}
struct Scene {
    btSoftBodyRigidBodyCollisionConfiguration config;
    btCollisionDispatcher dispatcher{&config};
    btDbvtBroadphase broadphase;
    btSequentialImpulseConstraintSolver solver;
    btSoftRigidDynamicsWorld world{&dispatcher,&broadphase,&solver,&config};
    std::vector<btRigidBody*> bodies,ground;
    std::vector<int> modes;
    std::vector<btTypedConstraint*> joints;
    std::vector<std::unique_ptr<Fabric>> fabrics;
    btRigidBody fixed{0,nullptr,nullptr};
    std::vector<btTransform> starts,goals,before;
    std::vector<sweep::Collider> objects;
    std::vector<sweep::Bounds> groundBoxes;
    int ticks=0;
    explicit Scene(int iterations) {
        world.setGravity(btVector3(0,-9.80665f,0));
        auto& info=world.getWorldInfo();
        info.m_broadphase=&broadphase;
        info.m_dispatcher=&dispatcher;
        info.m_gravity=world.getGravity();
        info.m_sparsesdf.Initialize(2383,8192);
        info.m_sparsesdf.setDefaultVoxelsz(.04f);
        info.m_sparsesdf.Reset();
        world.getSolverInfo().m_numIterations=std::clamp(iterations,4,48);
        world.getSolverInfo().m_splitImpulse=true;
        world.getSolverInfo().m_solverMode|=SOLVER_USE_2_FRICTION_DIRECTIONS;
        bodies.reserve(LIMIT);modes.reserve(LIMIT);ground.reserve(256);
        joints.reserve(1024);fabrics.reserve(64);
    }
    void remove(std::vector<btRigidBody*>& group) {
        for(auto* b:group) {
            world.removeRigidBody(b);
            auto* shape=b->getCollisionShape();
            delete b;
            delete shape;
        }
        group.clear();
    }
    ~Scene() {
        for(auto& f:fabrics) {
            world.removeSoftBody(f->body);
            delete f->body;
        }
        for(auto* j:joints){world.removeConstraint(j);delete j;}
        world.getWorldInfo().m_sparsesdf.Reset();
        remove(ground);remove(bodies);
    }
};
}
API int mf_version(){return btGetVersion();}
API Scene* mf_create(int iterations) {
    try{return new Scene(iterations);}catch(...){return nullptr;}
}
API void mf_destroy(Scene* s){delete s;}

API int mf_body(Scene* s,const float* d) try {
    if(!s || s->bodies.size()>=LIMIT || !valid(d,19))return -1;
    int shape=int(d[0]),mode=int(d[1]),group=int(d[2]);
    if(shape<0||shape>2||mode<0||mode>2||group<0||group>15)return -1;
    float x=std::max(.0005f,d[4]),y=std::max(.0005f,d[5]),z=std::max(.0005f,d[6]);
    auto t=transform(d+12);
    std::unique_ptr<btCollisionShape> geom;
    if(shape==0)geom.reset(new btSphereShape(x));
    if(shape==1)geom.reset(new btBoxShape(btVector3(x,y,z)));
    if(shape==2)geom.reset(new btCapsuleShape(x,y));
    const float mass=mode==0||d[7]<=0?0.f:std::clamp(d[7],.0001f,1e5f);
    btVector3 inertia(0,0,0);
    if(mass)geom->calculateLocalInertia(mass,inertia);
    else mode=0;
    auto b=std::make_unique<btRigidBody>(mass,nullptr,geom.get(),inertia);
    b->setCenterOfMassTransform(t);b->setInterpolationWorldTransform(t);
    b->setDamping(d[8],d[9]);b->setRestitution(std::clamp(d[10],0.f,1.f));b->setFriction(std::clamp(d[11],0.f,10.f));
    if(mode==0)b->setCollisionFlags((b->getCollisionFlags()&~btCollisionObject::CF_STATIC_OBJECT)|btCollisionObject::CF_KINEMATIC_OBJECT);
    if(mode==2)b->setLinearFactor(btVector3(0,0,0));
    if(mode==1){
        float r=shape==1?std::min({x,y,z}):x;
        b->setCcdMotionThreshold(r*.6f); b->setCcdSweptSphereRadius(r*.8f);
    }
    b->setActivationState(DISABLE_DEACTIVATION);
    int id=int(s->bodies.size());b->setUserIndex(id);
    s->world.addRigidBody(b.get(),1<<group,(~int(d[3])&0xffff)|LAND);
    s->bodies.push_back(b.release());geom.release();s->modes.push_back(mode);
    return id;
}catch(...){return -1;}

API int mf_joint(Scene* s,int a,int b,const float* p) try {
    if(!s||!valid(p,26)||p[7]<0||p[7]>5||std::trunc(p[7])!=p[7]||a==b||a< -1||b< -1||a>=int(s->bodies.size())||b>=int(s->bodies.size())||s->joints.size()>=1024)return 0;
    auto& ra=a<0?s->fixed:*s->bodies[a];
    auto& rb=b<0?s->fixed:*s->bodies[b];
    if(ra.isStaticOrKinematicObject() && rb.isStaticOrKinematicObject())return 1;
    auto bind=transform(p);
    auto fa=ra.getWorldTransform().inverseTimes(bind),fb=rb.getWorldTransform().inverseTimes(bind);
    std::unique_ptr<btTypedConstraint> joint(pmxJoint(ra,rb,fa,fb,p+7));
    if(!joint)return 0;
    s->world.addConstraint(joint.get(),false);
    s->joints.push_back(joint.release());
    return 1;
}catch(...){return 0;}

API int mf_terrain(Scene* s,const float* boxes,int count) try {
    if(!s||count<0||count>256||!valid(boxes,count*6))return 0;
    for(auto& f:s->fabrics)f->body->m_rcontacts.resize(0);
    s->world.getWorldInfo().m_sparsesdf.Reset();
    s->remove(s->ground);
    s->groundBoxes.clear();
    for(int i=0;i<count;i++) {
        auto lo=vec(boxes+6*i),hi=vec(boxes+6*i+3);
        auto half=(hi-lo)*.5f;
        if(half.x()<.00001f||half.y()<.00001f||half.z()<.00001f)continue;
        auto shape=std::make_unique<btBoxShape>(half);
        auto b=std::make_unique<btRigidBody>(0,nullptr,shape.get());
        b->setWorldTransform(btTransform(btQuaternion::getIdentity(),(hi+lo)*.5f));
        b->setFriction(.72f);b->setUserIndex(-2);
        s->world.addRigidBody(b.get(),LAND,0xffff);
        s->ground.push_back(b.release());shape.release();
        s->groundBoxes.emplace_back(lo,hi);
    }
    std::sort(s->groundBoxes.begin(),s->groundBoxes.end(),[](const auto& a,const auto& b){
        return a.lo.y()<b.lo.y();
    });
    for(auto& f:s->fabrics)f->recoverSupport(s->groundBoxes);
    return 1;
}catch(...){return 0;}

API int mf_fabric(Scene* s,const float* d,int length) try {
    if(!s||s->fabrics.size()>=64||length<1||length>300000||!valid(d,length))return -1;
    int i=int(s->fabrics.size());
    s->fabrics.emplace_back(std::make_unique<Fabric>(s->world,s->bodies,d,length));
    s->fabrics.back()->recoverSupport(s->groundBoxes);
    return i;
}catch(...){return -1;}

API int mf_pin(Scene* s,int i,const float* points,int n) try {
    if(!s||i<0||i>=int(s->fabrics.size())||s->fabrics[i]->size()!=n||!valid(points,n*3))return 0;
    auto& fabric=*s->fabrics[i];
    fabric.pin(points);
    // The new skinned pose may arrive a frame later than the terrain. Restore
    // the shape instead of leaving a collapsed row of coincident scarf nodes.
    if(fabric.raised) {
        for(int j=0;j<n;++j)fabric.previous[j]=fabric.body->m_nodes[j].m_x;
        fabric.recoverSupport(s->groundBoxes);
        fabric.raised=false;
    }
    s->objects.clear();
    for(auto* b:s->ground)s->objects.emplace_back(b,b->getWorldTransform());
    for(auto* b:s->bodies)s->objects.emplace_back(b,b->getWorldTransform());
    s->fabrics[i]->protect(s->objects);
    return 1;
}catch(...){return 0;}

API int mf_read(Scene* s,int i,float* points,int n) try {
    if(!s||i<0||i>=int(s->fabrics.size())||s->fabrics[i]->size()!=n||!points)return -1;
    s->fabrics[i]->read(points);
    return valid(points,n*3)?s->fabrics[i]->hits():-1;
}catch(...){return -1;}

API int mf_reset(Scene* s,const float* poses,int count) try {
    if(!s||int(s->bodies.size())!=count||!valid(poses,count*7))return 0;
    for(int i=0;i<count;i++){
        auto* b=s->bodies[i]; auto t=transform(poses+i*7);
        b->setCenterOfMassTransform(t);b->setInterpolationWorldTransform(t);
        b->setLinearVelocity(btVector3(0,0,0));b->setAngularVelocity(btVector3(0,0,0));
        s->world.updateSingleAabb(b);
    }
    return 1;
}catch(...){return 0;}

API int mf_step(Scene* s,float* poses,int count,const float* impulses,int n) try {
    if(!s||int(s->bodies.size())!=count||n<0||n>60000||!valid(poses,count*7)||!valid(impulses,n*8))return -1;
    s->starts.resize(count);s->goals.resize(count);
    int passes=1;
    bool animated=false;
    for(int i=0;i<count;i++) {
        auto* b=s->bodies[i];
        s->starts[i]=b->getWorldTransform();
        s->goals[i]=transform(poses+7*i);
        if(s->modes[i]!=1) {
            const auto delta=s->goals[i].getOrigin()-s->starts[i].getOrigin();
            if(delta.length2()>.0004f)animated=true;
            if(delta.length2()>.12f*.12f)passes=4;
            if(s->modes[i]==0 && btFabs(s->goals[i].getRotation().dot(s->starts[i].getRotation()))<.95f)
                passes=4;
        }
    }
    for(int i=0;i<n;i++) {
        auto* p=impulses+8*i;
        int id=int(p[0]);
        if(id<0||id>=count)return -1;
        if(!s->modes[id])continue;
        auto* b=s->bodies[id];auto v=vec(p+2),w=vec(p+5);
        if(p[1]!=0){v=b->getWorldTransform().getBasis()*v;w=b->getWorldTransform().getBasis()*w;}
        b->applyCentralImpulse(v);b->applyTorqueImpulse(w);
    }
    // Bound the cost of following fast animation. Integrate a single 1/60 s
    // interval and apply PMX impulses once, independently of the number of passes.
    for(auto* b:s->bodies)
        if(!b->isStaticOrKinematicObject() && b->getLinearVelocity().length2()>100)passes=4;
    int swept=0;
    for(auto& f:s->fabrics)f->terrainHits=0;
    for(int sub=1;sub<=passes;sub++) {
        float t=float(sub)/passes;
        s->before.resize(count);
        for(int i=0;i<count;i++) {
            auto* b=s->bodies[i];
            s->before[i]=b->getWorldTransform();
            if(s->modes[i]==1)continue;
            auto target=s->goals[i];
            auto& start=s->starts[i];
            target.setOrigin(start.getOrigin().lerp(target.getOrigin(),t));
            if(s->modes[i]==0) {
                if(sub!=passes)target.setRotation(start.getRotation().slerp(target.getRotation(),t));
                b->setWorldTransform(target);
            } else {
                target.setRotation(b->getOrientation());
                b->setCenterOfMassTransform(target);
                b->setLinearVelocity(btVector3(0,0,0));
            }
        }
        s->world.stepSimulation(1.f/(60*passes),0);
        s->objects.clear();
        for(auto* b:s->ground)s->objects.emplace_back(b,b->getWorldTransform());
        for(int i=0;i<count;i++)if(s->modes[i]!=1)
            s->objects.emplace_back(s->bodies[i],s->before[i]);
        int castBudget=4096;
        for(int i=0;i<count && castBudget>0;i++)if(s->modes[i]==1) {
            auto* b=s->bodies[i];
            sweep::Collider path(b,s->before[i]);
            if(!animated && passes==1 && path.motion().length2()<.0004f)continue;
            for(const auto& obstacle:s->objects) {
                if(!path.bounds.overlaps(obstacle.bounds))continue;
                if(--castBudget<0)break;
                if(sweep::stop(*b,s->before[i],obstacle)) {
                    if(obstacle.terrain())++swept;
                    s->world.updateSingleAabb(b);
                    path=sweep::Collider(b,s->before[i]);
                }
            }
        }
        if(!s->fabrics.empty()) {
            for(int i=0;i<count;i++)if(s->modes[i]==1)
                s->objects.emplace_back(s->bodies[i],s->before[i]);
            for(auto& f:s->fabrics)f->protect(s->objects);
        }
    }
    if(++s->ticks%120==0)s->world.getWorldInfo().m_sparsesdf.GarbageCollect();
    for(int i=0;i<count;i++) {
        write(s->bodies[i]->getWorldTransform(),poses+i*7);
        if(!valid(poses+i*7,7))return -1;
    }
    int hits=swept;
    for(int i=0;i<s->dispatcher.getNumManifolds();i++){
        auto* m=s->dispatcher.getManifoldByIndexInternal(i);
        auto a=m->getBody0()->getUserIndex(),b=m->getBody1()->getUserIndex();
        if(!((a==-2&&b>=0)||(b==-2&&a>=0)))continue;
        for(int j=0;j<m->getNumContacts();j++)if(m->getContactPoint(j).getDistance()<.001f){hits++;break;}
    }
    return hits;
}catch(...){return -1;}
