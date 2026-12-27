'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const context = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../ui/preview_ik.js'),'utf8'),context,{filename:'preview_ik.js'});
const solveMeshIk = context.solveMeshIk;
const identity = () => ({r:[0,0,0,1],s:[0,0,0]});
const clone = value => JSON.parse(JSON.stringify(value));
const norm = v => Math.hypot(...v);
const sub = (a,b) => a.map((v,i) => v-b[i]);
const near = (a,b,eps = 1e-7) => assert.ok(norm(sub(a,b)) <= eps, `${a} != ${b}`);
function multiply([x,y,z,w],[X,Y,Z,W]) {
  return [w*X+x*W+y*Z-z*Y,w*Y+y*W+z*X-x*Z,w*Z+z*W+x*Y-y*X,w*W-x*X-y*Y-z*Z];
}
const inv = ([x,y,z,w]) => [-x,-y,-z,w];
function rotate(q,v) {
  return multiply(multiply(q,[...v,0]),inv(q)).slice(0,3);
}
const xyz = (x,y,z) => multiply(multiply([Math.sin(x/2),0,0,Math.cos(x/2)],
  [0,Math.sin(y/2),0,Math.cos(y/2)]),[0,0,Math.sin(z/2),Math.cos(z/2)]);
const point = (bones,tr,i) => rotate(tr[i].r,bones[i].slice(1)).map((v,a) => v+tr[i].s[a]);
const qangle = (a,b) => 2*Math.acos(Math.min(1,Math.abs(a.reduce((s,v,i) => s+v*b[i],0))));
function fk(bones,order,rotations = {},offsets = {}) {
  const tr = [];
  for (const i of order) {
    const b = bones[i], parent = tr[b[0]] || identity(), q = rotations[i] || identity().r;
    const r = multiply(parent.r,q), pivot = b.slice(1);
    const origin = rotate(parent.r,pivot.map((v,a) => v+(offsets[i]?.[a] || 0)));
    tr[i] = {r,s:origin.map((v,a) => v+parent.s[a]-rotate(r,pivot)[a])};
  }
  return tr;
}
function rig() {
  // Child indices precede parents; order interleaves a separate root/branch.
  const bones = [[3,3,1,0],[5,1,1,0],[-1,2,2.3,.4],[1,2,1,0],[1,1,1,1],[-1,0,0,0],[3,2,1,1]];
  const order = [5,2,1,4,3,6,0];
  const chains = [{controller:2,target:0,loops:120,angle:.25,links:[[3],[1]]}];
  const tr = fk(bones,order,{5:xyz(.25,-.3,.4),1:xyz(.2,.1,-.2),3:xyz(-.1,.15,.3),4:xyz(.3,.2,.1),6:xyz(.1,-.3,.2)},
    {5:[3,-2,4],3:[.08,.05,-.02],4:[.1,-.1,.2],6:[.02,.03,.07]});
  const goal = rotate(tr[5].r,[2,2.3,.4]).map((v,a) => v+tr[5].s[a]);
  tr[2].s = sub(goal,bones[2].slice(1));
  return {bones,order,chains,tr};
}
function relative(parent,child) {
  return {r:multiply(inv(parent.r),child.r),s:rotate(inv(parent.r),sub(child.s,parent.s))};
}
test('nontrivial CCD preserves pivots, descendant local poses and transform identities', () => {
  const {bones,order,chains,tr} = rig(), before = clone(tr);
  const refs = tr.map(t => [t,t.r,t.s]);
  assert.equal(solveMeshIk(bones,order,tr,chains,undefined,0),1);
  near(point(bones,tr,0),point(bones,tr,2),3e-5);
  for (const i of [2,5]) assert.deepEqual(tr[i],before[i]);
  near(point(bones,tr,1),point(bones,before,1));
  for (const [p,c] of [[1,4],[3,6],[3,0]]) {
    const a = relative(tr[p],tr[c]), b = relative(before[p],before[c]);
    near(a.r,b.r); near(a.s,b.s);
  }
  for (let i = 0; i < tr.length; i++) {
    assert.equal(tr[i],refs[i][0]); assert.equal(tr[i].r,refs[i][1]); assert.equal(tr[i].s,refs[i][2]);
    assert.ok(Math.abs(norm(tr[i].r)-1) < 1e-12);
  }
});
test('step switches: missing, null, empty, before-first, exact, duplicates and backward seek', () => {
  const {bones,order,chains,tr} = rig();
  const switches = {'2':[[1,0],[2,0],[2,1],[3,0]]};
  for (const [time,count] of [[0,1],[1,0],[1.5,0],[2,1],[3,0],[10,0],[.5,1]]) {
    const pose = clone(tr);
    assert.equal(solveMeshIk(bones,order,pose,chains,switches,time),count);
    if (!count) assert.deepEqual(pose,tr);
    else near(point(bones,pose,0),point(bones,pose,2),3e-5);
  }
  for (const switches of [undefined,{}, {'2':null},{'2':[]}])
    assert.equal(solveMeshIk(bones,order,clone(tr),chains,switches,9),1);
});
test('no chains, zero budgets and ineligible links are unchanged; count means switch-enabled', () => {
  const {bones,order,tr} = rig();
  for (const chains of [undefined,[],[{controller:2,target:0,loops:0,angle:1,links:[[1]]}],
    [{controller:2,target:0,loops:20,angle:0,links:[[1]]}],
    [{controller:0,target:6,loops:20,angle:1,links:[[3],[4],[6]]}]]) {
    const pose = clone(tr);
    assert.equal(solveMeshIk(bones,order,pose,chains,undefined,0),chains?.length || 0);
    assert.deepEqual(pose,tr);
  }
});
test('physical pose changes and separate chain arrays are reread on every call', () => {
  const {bones,order,chains,tr} = rig();
  solveMeshIk(bones,order,tr,chains,undefined,0);
  const afterChains = clone(chains);
  tr[2].s[1] -= .3; tr[2].s[2] += .2;
  solveMeshIk(bones,order,tr,afterChains,undefined,0);
  near(point(bones,tr,0),point(bones,tr,2),3e-5);
  const replacement = rig().tr;
  solveMeshIk(bones,order,replacement,chains,undefined,0);
  near(point(bones,replacement,0),point(bones,replacement,2),3e-5);
  const saved = clone(tr);
  assert.equal(solveMeshIk(bones,order,tr,chains,{'2':[[0,0]]},0),0);
  assert.deepEqual(tr,saved);
});
test('hinge bends a straight knee inward and keeps its complete local rotation legal', () => {
  const bones = [[-1,0,0,0],[0,1,0,0],[1,2,0,0],[-1,1.2,0,0]], order = [0,1,2,3];
  const chains = [{controller:3,target:2,loops:200,angle:.2,links:[[1,0,0,-2.8,0,0,0],[0]]}];
  const tr = bones.map(identity);
  solveMeshIk(bones,order,tr,chains,undefined,0);
  near(point(bones,tr,2),point(bones,tr,3),2e-5);
  const local = multiply(inv(tr[0].r),tr[1].r), angle = 2*Math.atan2(local[2],local[3]);
  assert.ok(angle >= -2.8 && angle <= 0); near(local.slice(0,2),[0,0]);
});
test('one visit respects angular cap and repairs an invalid animated rotation gradually', () => {
  const bones = [[-1,1,2,3],[0,2,2,3],[-1,1,3,3]], order = [0,1,2];
  for (const angle of [.1,1e-5]) {
    const tr = fk(bones,order,{0:xyz(0,0,-1)}), start = tr[0].r.slice();
    const chains = [{controller:2,target:1,loops:1,angle,links:[[0,0,0,.2,0,0,1]]}];
    solveMeshIk(bones,order,tr,chains,undefined,0);
    assert.ok(Math.abs(qangle(start,tr[0].r)-angle) < 1e-9);
    near(point(bones,tr,0),bones[0].slice(1));
  }
});

function singleJoint(initial, desired, parentRotation = xyz(.3,-.4,.5)) {
  const bones = [[-1,2,3,-1],[0,3,3,-1],[1,4,3.2,-.7],[-1,0,0,0]], order = [0,1,2,3];
  const tr = fk(bones,order,{0:parentRotation,1:initial},{0:[1,2,-3]});
  const goalPose = fk(bones,order,{0:parentRotation,1:desired},{0:[1,2,-3]});
  tr[3].s = point(bones,goalPose,2);
  return {bones,order,tr};
}
function euler(q) {
  // Extract XYZ from independently rotated basis vectors.
  const x = rotate(q,[1,0,0]), y = rotate(q,[0,1,0]), z = rotate(q,[0,0,1]);
  return [Math.atan2(-z[1],z[2]),Math.atan2(z[0],Math.hypot(x[0],y[0])),Math.atan2(-y[0],x[0])];
}
test('multi-axis limits constrain complete parent-relative rotation and every bounded visit', () => {
  const {bones,order,tr} = singleJoint(xyz(.1,-.15,.2),xyz(.35,.28,-.4));
  const row = [1,-.4,-.45,-.6,.5,.45,.6];
  const chains = [{controller:3,target:2,loops:1,angle:.05,links:[row]}];
  for (let i = 0; i < 40; i++) {
    const before = tr[1].r.slice();
    solveMeshIk(bones,order,tr,chains,undefined,0);
    assert.ok(qangle(before,tr[1].r) <= .05+1e-10);
    const local = euler(multiply(inv(tr[0].r),tr[1].r));
    for (let a = 0; a < 3; a++) assert.ok(local[a] >= row[1+a]-1e-8 && local[a] <= row[4+a]+1e-8);
  }
  near(point(bones,tr,2),point(bones,tr,3),2e-5);
});
test('hinge with fixed nonzero XYZ components follows a rotated parent', () => {
  const {bones,order,tr} = singleJoint(xyz(.35,-.2,.4),xyz(.35,.6,.4));
  const chains = [{controller:3,target:2,loops:30,angle:.1,links:[[1,.35,-.8,.4,.35,.8,.4]]}];
  solveMeshIk(bones,order,tr,chains,undefined,0);
  near(point(bones,tr,2),point(bones,tr,3),2e-5);
  near(euler(multiply(inv(tr[0].r),tr[1].r)),[.35,.6,.4],2e-5);
});
test('legal alternate Euler branches, periodic intervals, quaternion signs and gimbal locks remain unchanged', () => {
  const cases = [
    [[.6,Math.PI/2,.3],[.5,Math.PI/2,.2,.7,Math.PI/2,.4]],
    [[.6,-Math.PI/2,.3],[.5,-Math.PI/2,.2,.7,-Math.PI/2,.4]],
    [[.4,2.1,-.2],[.3,2,-.3,.5,2.2,-.1]],
    [[.4,.2,-.2],[2*Math.PI+.3,.1,-.3,2*Math.PI+.5,.3,-.1]]
  ];
  for (const [angles,limits] of cases) {
    const rotation = xyz(...angles), {bones,order,tr} = singleJoint(rotation,rotation);
    tr[1].r = tr[1].r.map(v => -v);
    const before = clone(tr);
    solveMeshIk(bones,order,tr,[{controller:3,target:2,loops:10,angle:.2,links:[[1,...limits]]}],undefined,0);
    assert.deepEqual(tr,before);
  }
});
test('antiparallel targets choose a movable axis, including constrained and globally rotated rigs', () => {
  const order = [0,1,2,3];
  const global = {r:xyz(.4,-.7,.6),s:[4,-3,2]};
  for (const row of [[1],[1,0,0,-Math.PI,0,.1,Math.PI]]) {
    const endpoint = row.length === 1 ? [1,.2,.4] : [1,0,0];
    // A real parent carries the model rotation; root limits are world-relative.
    const bones = [[-1,0,0,0],[0,0,0,0],[1,...endpoint],[0,...endpoint.map(v => -v)]];
    const chains = [{controller:3,target:2,loops:50,angle:.2,links:[row]}];
    const base = bones.map(identity), turned = bones.map(() => clone(global));
    solveMeshIk(bones,order,base,chains,undefined,0);
    solveMeshIk(bones,order,turned,chains,undefined,0);
    near(point(bones,base,2),point(bones,base,3),2e-5);
    near(point(bones,turned,2),point(bones,turned,3),2e-5);
    for (let i = 0; i < bones.length; i++) {
      assert.ok(qangle(multiply(global.r,base[i].r),turned[i].r) < 1e-7);
      near(turned[i].s,rotate(global.r,base[i].s).map((v,a) => v+global.s[a]));
    }
  }
});
test('best legal pose rejects a harmful final knee escape and unreachable outward motion', () => {
  for (const goal of [1.5,3]) {
    const bones = [[-1,0,0,0],[0,1,0,0],[1,2,0,0],[-1,goal,0,0]], order = [0,1,2,3];
    const tr = bones.map(identity), before = clone(tr);
    const links = [[1,0,0,-2,0,0,0],[0,0,0,0,0,0,0]];
    solveMeshIk(bones,order,tr,[{controller:3,target:2,loops:2,angle:.2,links}],undefined,0);
    assert.deepEqual(tr,before);
  }
});
test('chain order matches sequential calls, including shared bones; descriptions are read-only', () => {
  const {bones,order,chains,tr} = rig(), sequential = clone(tr);
  const second = {controller:4,target:0,loops:20,angle:.1,links:[[3]]};
  const combined = [chains[0],second];
  function freeze(value) {
    if (value && typeof value === 'object') { Object.values(value).forEach(freeze); Object.freeze(value); }
  }
  freeze(bones); freeze(order); freeze(combined);
  assert.equal(solveMeshIk(bones,order,tr,combined,undefined,0),2);
  solveMeshIk(bones,order,sequential,chains,undefined,0);
  solveMeshIk(bones,order,sequential,[second],undefined,0);
  assert.deepEqual(tr,sequential);
});
test('degenerate endpoint and invalid descriptions do not corrupt the input pose', () => {
  const bones = [[-1,0,0,0],[0,0,0,0],[-1,1,0,0]], order = [0,1,2];
  const tr = bones.map(identity), before = clone(tr);
  const chain = {controller:2,target:1,loops:10,angle:.3,links:[[0]]};
  solveMeshIk(bones,order,tr,[chain],undefined,0);
  assert.deepEqual(tr,before);
  for (const [b,o,c] of [[bones,[1,0,2],[chain]],[bones,order,[{...chain,links:[[0],[0]]}]],
    [bones,order,[{...chain,links:[[0,1,0,0,0,0,0]]}]],[bones,order,[{...chain,angle:NaN}]]]) {
    assert.throws(() => solveMeshIk(b,o,tr,c,undefined,0),/IK:/);
    assert.deepEqual(tr,before);
  }
  assert.throws(() => solveMeshIk(bones,order,tr,[chain],{'2':[[0,2]]},0),/switch state/);
  assert.throws(() => solveMeshIk(bones,order,tr,[chain],undefined,NaN),/pose\/time/);
});

test('root limits apply in world axes when a rotated pose starts outside the range', () => {
  const bones=[[-1,0,0,0],[0,1,0,0],[-1,-1,0,0]];
  const start={r:xyz(.4,-.7,.6),s:[4,-3,2]};
  const tr=bones.map(()=>clone(start));
  const target=point(bones,tr,2);
  const error=()=>norm(sub(point(bones,tr,1),target));
  const before=error();
  const chain={controller:2,target:1,loops:50,angle:.2,links:[[0,0,0,-Math.PI,0,Math.PI,Math.PI]]};
  solveMeshIk(bones,[0,1,2],tr,[chain],undefined,0);
  near(point(bones,tr,2),target);
  near(point(bones,tr,0),start.s);
  assert.ok(error()<before);
  // Rx is locked to zero and Ry is in [0, pi], so local Z must stay in the XZ half-plane.
  const z=rotate(tr[0].r,[0,0,1]);
  assert.ok(Math.abs(z[1])<1e-5&&z[0]>=-1e-5);
});
