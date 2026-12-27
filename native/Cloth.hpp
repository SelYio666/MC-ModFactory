#pragma once
#include "Sweep.hpp"
#include "BulletSoftBody/btSoftRigidDynamicsWorld.h"
#include "BulletSoftBody/btSoftBody.h"
#include "BulletDynamics/Dynamics/btRigidBody.h"
#include <algorithm>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <unordered_map>
#include <vector>
#include <utility>

// The owner removes and deletes body before destroying the rigid bodies or their world.
struct Fabric {
    btSoftBody* body = nullptr;
    struct Cell {int x,y,z,next;};
    std::vector<Cell> cells;
    std::vector<int> buckets;
    std::vector<btVector3> reference;
    int velocityPasses=0;
    float pressure=0;
    std::vector<std::pair<int,int>> surfaceEdges;

    std::vector<btVector3> previous;
    std::vector<const sweep::Collider*> candidates;
    int terrainHits=0;

    // Adding a slab can create a new collider around a resting node before the
    // player's new position arrives. The underside of that slab is an internal
    // face of the solid stack, not a free escape route. Find the connected
    // vertical interval at each affected node before accepting a new CCD origin.
    bool raised=false;
    void recoverSupport(const std::vector<sweep::Bounds>& sorted) {
        if(sorted.empty())return;
        const float pad=body->getCollisionShape()->getMargin();
        for(int i=0;i<size();++i) {
            auto& p=body->m_nodes[i];
            if(p.m_im<=0 || p.m_battach)continue;
            const auto& x=p.m_x;
            float bottom=0,top=0;
            bool found=false;
            for(const auto& box:sorted) {
                if(x.x()<box.lo.x()-pad || x.x()>box.hi.x()+pad ||
                   x.z()<box.lo.z()-pad || x.z()>box.hi.z()+pad)continue;
                if(!found || box.lo.y()>top+2*pad) {
                    if(box.lo.y()>x.y()+pad)break;
                    bottom=box.lo.y();top=box.hi.y();found=true;
                } else top=btMax(top,box.hi.y());
            }
            if(!found || x.y()>=top+pad || top-x.y()>x.y()-bottom)continue;
            if(top-x.y()>.05f)raised=true;
            p.m_x.setY(top+pad);
            previous[i]=p.m_q=p.m_x;
            if(p.m_v.y()<0)p.m_v.setY(0);
            if(p.m_vn.y()<0)p.m_vn.setY(0);
            ++terrainHits;
        }
    }

    // PMX pins and pose matching are applied after a game tick and Bullet link
    // projection can itself move a node through a thin obstacle. Keep an independent
    // history of last safe points and sweep both changes, including relative motion.
    void protect(const std::vector<sweep::Collider>& objects) {
        auto& nodes=body->m_nodes;
        float margin=body->getCollisionShape()->getMargin();
        const btVector3 pad(margin,margin,margin);
        sweep::Bounds area(nodes[0].m_x,previous[0]);
        for(int i=1;i<size();++i) {
            area.lo.setMin(previous[i]);area.hi.setMax(previous[i]);
            area.lo.setMin(nodes[i].m_x);area.hi.setMax(nodes[i].m_x);
        }
        area.lo-=pad;area.hi+=pad;
        candidates.clear();
        for(const auto& obj:objects) {
            if(!obj.bounds.overlaps(area)||!obj.accepts(*body))continue;
            const auto& omitted=body->m_collisionDisabledObjects;
            if(omitted.findLinearSearch(obj.body)!=omitted.size())continue;
            candidates.push_back(&obj);
        }

        // Test an interior sample and distribute the normal correction using
        // inverse mass. Pins and rigid anchors are never displaced.
        auto freeNode=[](const btSoftBody::Node& p){return p.m_im>0 && !p.m_battach;};
        int budget=2000000;
        auto sample=[&](btSoftBody::Node* const* points,int count) {
            btVector3 start(0,0,0),end(0,0,0);
            float inv=0;
            for(int k=0;k<count;k++){
                auto* p=points[k];
                start+=previous[p-&nodes[0]];end+=p->m_x;
                if(freeNode(*p))inv+=p->m_im;
            }
            if(inv<=0)return;
            start/=float(count);end/=float(count);
            for(auto* obj:candidates) {
                if(--budget<0)return;
                if(!obj->bounds.overlaps(sweep::Bounds(start,end,margin)))continue;
                btVector3 original=end,normal;
                if(!obj->project(start,end,margin,normal))continue;
                if(obj->terrain())++terrainHits;
                const auto correction=(end-original)*(float(count)/inv);
                for(int k=0;k<count;k++) {
                    auto& p=*points[k];
                    if(!freeNode(p))continue;
                    p.m_x+=correction*p.m_im;
                    sweep::clip(p.m_v,normal);
                }
            }
        };
        auto vertices=[&](){
            for(int j=0;j<size() && budget>0;j++){
                auto* p=&nodes[j];
                if(freeNode(*p))sample(&p,1);
            }
        };
        if(!candidates.empty()) {
            vertices();
            const float minSpan2=9*margin*margin;
            // Real links include rope segments. Ignore auxiliary bending links.
            for(int i=0;i<int(surfaceEdges.size()) && budget>0;i++) {
                auto& edge=surfaceEdges[i];
                btSoftBody::Node* p[]={&nodes[edge.first],&nodes[edge.second]};
                if((p[0]->m_x-p[1]->m_x).length2()>minSpan2)sample(p,2);
            }
            for(int i=0;i<body->m_faces.size() && budget>0;i++) {
                auto** p=body->m_faces[i].m_n;
                if((p[0]->m_x-p[1]->m_x).length2()>minSpan2 ||
                   (p[1]->m_x-p[2]->m_x).length2()>minSpan2)sample(p,3);
            }
            // Interior corrections can move a vertex towards an adjacent collider.
            vertices();
        }
        for(int j=0;j<size();++j)previous[j]=nodes[j].m_x;
    }

    // Bullet's CL_SELF requires generated clusters. PMX also allows self-contact on ropes and
    // cluster-free fabrics. Separate overlapping node pairs before Bullet projects links/contacts.
    void separate() {
        if (cells.empty()) return;
        const float width=body->getCollisionShape()->getMargin()*2, limit=width*width;
        auto hash=[&](int x,int y,int z) {
            return (unsigned(x)*73856093u ^ unsigned(y)*19349663u ^ unsigned(z)*83492791u)%buckets.size();
        };
        std::fill(buckets.begin(),buckets.end(),-1);
        int budget=size()*96;
        for (int i=0;i<size();i++) {
            auto& a=body->m_nodes[i];
            int cx=int(std::floor(a.m_x.x()/width)), cy=int(std::floor(a.m_x.y()/width)), cz=int(std::floor(a.m_x.z()/width));
            for (int x=cx-1;x<=cx+1;x++) for (int y=cy-1;y<=cy+1;y++) for (int z=cz-1;z<=cz+1;z++) {
                for (int j=buckets[hash(x,y,z)];j>=0;j=cells[j].next) {
                    if (--budget<0) return;
                    if (cells[j].x!=x || cells[j].y!=y || cells[j].z!=z) continue;
                    auto& b=body->m_nodes[j];
                    float inv=a.m_im+b.m_im;
                    if (inv<=0) continue;
                    btVector3 d=a.m_x-b.m_x;
                    if (d.length2()>=limit || (reference[i]-reference[j]).length2()<limit) continue;
                    float length=d.length();
                    if (length<1e-7f) d=(reference[i]-reference[j]).normalized();
                    else d/=length;
                    d*=body->m_cfg.kSHR*(width-length)/inv;
                    a.m_x+=d*a.m_im; b.m_x-=d*b.m_im;
                }
            }
            auto bucket=hash(cx,cy,cz);
            cells[i]={cx,cy,cz,buckets[bucket]};
            buckets[bucket]=i;
        }
    }

    static void require(bool ok) {
        if (!ok) throw std::invalid_argument("Invalid PMX soft body");
    }

    Fabric(btSoftRigidDynamicsWorld& world, const std::vector<btRigidBody*>& bodies,
           const float* data,int length) {
        // FactorySoft packet: 4 counts, 9 scalars, 12 config, 6 cluster, 4 iteration,
        // 3 stiffness, followed by xyz, triangle indices, pins and anchor triples.
        require(data && length>=38 && length<=264038);
        for (int j=0;j<length;j++) require(std::isfinite(data[j]) && std::abs(data[j])<=1e7f);
        int pos=0;
        auto integer=[&](int limit) {
            require(pos<length);
            float v=data[pos++];
            require(v>=0 && v<=limit && v==int(v));
            return int(v);
        };
        int n=integer(12000), count=integer(180000), pins=integer(12000), anchors=integer(12000);
        require(n>=2 && count>0 && count%3==0 && length==38+n*3+count+pins+3*anchors);
        int rope=integer(1), group=integer(15), mask=integer(65535), flags=integer(7);
        int distance=integer(32), clusters=integer(256);
        auto scale=[](float x,float lo=0,float hi=1){return x<lo?lo:(x>hi?hi:x);};
        float mass=scale(data[pos++],.001f,10000.f);
        float margin=scale(data[pos++],.001f,.2f);
        int aero=integer(4);
        auto cfg=[&](int i){return scale(data[13+i]);};
        auto cl=[&](int i){return scale(data[25+i]);};
        pos=31;
        int vit=integer(32), pit=integer(32), dit=integer(32), cit=integer(32);
        float stretch=scale(data[pos++],.0001f,1), bend=scale(data[pos++]), volume=scale(data[pos++]);
        std::vector<btVector3> x(n);
        std::vector<btScalar> masses(n,mass/n);
        for (auto& v:x) {
            v.setValue(data[pos],data[pos+1],data[pos+2]);
            require(v.length2()<1e9f);
            pos+=3;
        }
        std::vector<int> faces(count);
        for (int& i:faces) i=integer(n-1);
        std::vector<unsigned char> fixed(n);
        for(int i=0;i<pins;i++) fixed[integer(n-1)]=1;
        std::unique_ptr<btSoftBody> ptr(new btSoftBody(&world.getWorldInfo(),n,x.data(),masses.data()));
        auto& b=*ptr;
        auto& c=b.m_cfg;
        using A=btSoftBody::eAeroModel;
        const A::_ models[]={A::V_Point,A::V_TwoSided,A::V_OneSided,A::F_TwoSided,A::F_OneSided};
        c.aeromodel=models[aero];
        c.kVCF=cfg(0); c.kDP=cfg(1); c.kDG=scale(data[15],0,10); c.kLF=scale(data[16],0,10);
        c.kDF=cfg(6); c.kMT=cfg(7);
        c.kCHR=cfg(8); c.kKHR=cfg(9); c.kSHR=cfg(10); c.kAHR=cfg(11);
        c.kSRHR_CL=cl(0); c.kSKHR_CL=cl(1); c.kSSHR_CL=cl(2);
        c.kSR_SPLT_CL=cl(3); c.kSK_SPLT_CL=cl(4); c.kSS_SPLT_CL=cl(5);
        c.viterations=velocityPasses=btMin(8,vit); c.piterations=btClamped(pit,2,16);
        c.diterations=btMin(8,dit); c.citerations=btMin(8,cit);
        if (c.viterations>0) c.m_vsequence.push_back(btSoftBody::eVSolver::Linear);
        if (c.diterations>0) c.m_dsequence.push_back(btSoftBody::ePSolver::Linear);
        // Finish the positional solve with contacts, reducing penetration after link projection.
        c.m_psequence.push_back(btSoftBody::ePSolver::RContacts);
        b.getCollisionShape()->setMargin(margin);
        b.setActivationState(DISABLE_DEACTIVATION);
        auto* mat=b.m_materials[0];
        mat->m_kLST=stretch;
        mat->m_kAST=bend;
        mat->m_kVST=volume;
        auto* flex=b.appendMaterial();
        flex->m_kLST=btMax(.0001f,bend);
        auto link=[&](int i,int j,bool bending) {
            if ((fixed[i] && fixed[j]) || (x[i]-x[j]).length2()<1e-12f) return;
            if(!bending)surfaceEdges.emplace_back(i,j);
            b.appendLink(i,j,bending?flex:mat,false);
        };
        bool closed=false, complete=false;
        if (rope) {
            for (int i=1;i<n;i++) {
                link(i-1,i,false);
                if ((flags&1) && bend>0 && distance>1 && i>=distance) link(i-distance,i,true);
            }
        } else {
            struct Edge { int count=0, winding=0; };
            std::unordered_map<int,Edge> edges;
            std::vector<std::vector<int>> adj(n);
            for (int i=0;i<count;i+=3) {
                int a=faces[i],d=faces[i+1],e=faces[i+2];
                if ((x[d]-x[a]).cross(x[e]-x[a]).length2()<1e-18f) continue;
                b.appendFace(a,d,e);
                for (int k=0;k<3;k++) {
                    int u=faces[i+k], v=faces[i+(k+1)%3];
                    auto& edge=edges[btMin(u,v)*n+btMax(u,v)];
                    edge.winding+=(u<v?1:-1);
                    if (edge.count++==0) {
                        link(u,v,false);
                        adj[u].push_back(v);
                        adj[v].push_back(u);
                    }
                }
            }
            require(b.m_faces.size()>0);
            complete=std::all_of(adj.begin(),adj.end(),[](const auto& a){return !a.empty();});
            closed=complete && std::all_of(edges.begin(),edges.end(),[](const auto& item){
                return item.second.count==2 && item.second.winding==0;
            });
            // Avoid Bullet's all-pairs graph allocation. BFS visits at most O(n) edges in total.
            if ((flags&1) && bend>0 && distance>1) {
                std::vector<int> mark(n,-1), queue(n), depth(n);
                int budget=n*256, remaining=8*n;
                for (int i=0;i<n && budget>0 && remaining>0;i++) {
                    int head=0,tail=1;
                    mark[i]=i; queue[0]=i; depth[i]=0;
                    while (head<tail && budget>0 && remaining>0) {
                        int j=queue[head++];
                        for (int k:adj[j]) {
                            if (--budget<0 || !remaining) break;
                            if (mark[k]==i) continue;
                            mark[k]=i;
                            depth[k]=depth[j]+1;
                            if (depth[k]<distance) queue[tail++]=k;
                            else if (i<k) {link(i,k,true); --remaining;}
                        }
                    }
                }
            }
        }
        previous=x;
        if (flags&4) {
            // Deterministic local shuffle. Avoid touching a process-wide random generator.
            unsigned state=0x9e3779b9u;
            for(int i=b.m_links.size()-1;i>0;--i) {
                state=state*1664525u+1013904223u;
                b.m_links.swap(i,int(state%unsigned(i+1)));
            }
        }
        c.collisions=btSoftBody::fCollision::SDF_RS;
        if (closed && btFabs(b.getVolume())>1e-8f) {
            c.kPR=pressure=scale(data[17],-20,20);
            c.kVC=scale(data[18],0,100)*volume;
            b.setPose(true,c.kMT>0);
        }
        // Only use clusters for meshes with at least one non-degenerate incident face per node.
        // Build inertia while particles have finite mass; pinning first would create huge inertia.
        if (complete && (flags&2)) {
            c.citerations=btMax(c.citerations,1);
            b.generateClusters(btClamped(clusters,1,btMin(128,btMax(1,n/3))),24);
            c.collisions|=btSoftBody::fCollision::CL_SS;
            if (!(mask&(1<<group)) && c.kSHR>0) c.collisions|=btSoftBody::fCollision::CL_SELF;
        } else if (!(mask&(1<<group)) && c.kSHR>0) {
            cells.resize(n);
            buckets.resize(n*4+1);
            reference=std::move(x);
        }
        for(int i=0;i<n;i++) if(fixed[i]) b.setMass(i,0);
        for(int i=0;i<anchors;i++) {
            int id=integer(int(bodies.size())-1), target=integer(n-1);
            bool near=integer(1)!=0;
            require(bodies[id]!=nullptr);
            if (!fixed[target]) b.appendAnchor(target,bodies[id],near);
        }
        b.updateNormals();
        b.updateConstants();
        b.m_bUpdateRtCst=false;
        world.addSoftBody(&b,1<<group,(~mask&65535)|(1<<16));
        body=ptr.release();
    }

    int size() const { return body->m_nodes.size(); }

    void pin(const float* xyz) {
        require(xyz!=nullptr);
        for (int i=0;i<size();++i) {
            auto& n=body->m_nodes[i];
            const float* p=xyz+i*3;
            btVector3 goal(p[0],p[1],p[2]);
            require(goal.length2()<1e9f);
            if (raised || n.m_im==0 || !((n.m_x-goal).length2()<64.f) || !(n.m_v.length2()<10000.f)) {
                n.m_x=n.m_q=goal;
                n.m_v.setZero(); n.m_vn.setZero(); n.m_f.setZero();
            } else if (!body->m_pose.m_bframe && body->m_cfg.kMT>0) {
                // Open or planar fabric has singular volume covariance. Track its skinned pose.
                n.m_x.setInterpolate3(n.m_x,goal,body->m_cfg.kMT);
            }
        }
        separate();
        // Coincident endpoints can occur while animating pins. Bullet's velocity solver
        // divides by squared link length; keep the position pass active on those frames.
        body->m_cfg.viterations=velocityPasses;
        for (int i=0;velocityPasses && i<body->m_links.size();i++) {
            auto& l=body->m_links[i];
            if ((l.m_n[0]->m_x-l.m_n[1]->m_x).length2()<1e-12f) {
                body->m_cfg.viterations=0;
                break;
            }
        }
        if (pressure!=0) body->m_cfg.kPR=btFabs(body->getVolume())>1e-8f?pressure:0;
    }

    void read(float* xyz) {
        require(xyz!=nullptr);
        for (int i=0;i<size();i++) {
            const auto& v=body->m_nodes[i].m_x;
            require(v.length2()<1e9f);
            xyz[3*i]=v.x(); xyz[3*i+1]=v.y(); xyz[3*i+2]=v.z();
        }
    }

    int hits() const {
        int count=terrainHits;
        for(int i=0;i<body->m_rcontacts.size();++i) {
            const auto* obj=body->m_rcontacts[i].m_cti.m_colObj;
            if (obj && obj->getUserIndex()==-2) count++;
        }
        return count;
    }
};
