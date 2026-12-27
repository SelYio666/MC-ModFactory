'use strict';

// Classic browser script. Only solveMeshIk is exported; no DOM or dependencies.
// bones/order/chains are immutable JSON descriptions: replace their arrays when
// editing them. Compiled topology and scratch poses are cached by array identity.
// tr contains distinct rigid transforms (unit XYZW quaternion, world shift).
// Limits are complete parent-relative Rx * Ry * Rz angles, in radians.
// Switch tracks are sorted [seconds, 0|1] rows, keyed by controller bone.
// The return value counts switch-enabled chains, including zero-budget chains.
// Each call reads the supplied pose anew. Disabling IK does not undo prior IK;
// start each animation frame with fresh FK, and pass physics output to after-IK.
globalThis.solveMeshIk = (() => {
  const cache = new WeakMap(), TAU = 2 * Math.PI;
  const ROT_EPS2 = 1e-20, LIMIT_EPS2 = 1e-10, VECTOR_EPS2 = 1e-20;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const vector = () => new Float64Array(3);
  const quaternion = () => new Float64Array([0, 0, 0, 1]);
  const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  const qdot = (a, b) => dot(a, b) + a[3]*b[3];
  const distance2 = (a, b) => (a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2;
  const midpoint = l => l.min.map((v, i) => v/2 + l.max[i]/2);
  function requireValid(ok, message) {
    if (!ok) throw new Error('IK: ' + message);
  }
  function normalize(out, q) {
    const n = Math.hypot(q[0], q[1], q[2], q[3]);
    for (let i = 0; i < 4; i++) out[i] = q[i]/n;
    return out;
  }
  function multiply(out, a, b) {
    const [x,y,z,w] = a, [X,Y,Z,W] = b;
    out[0] = w*X + x*W + y*Z - z*Y;
    out[1] = w*Y + y*W + z*X - x*Z;
    out[2] = w*Z + z*W + x*Y - y*X;
    out[3] = w*W - x*X - y*Y - z*Z;
    return out;
  }
  function conjugate(out, q) {
    out[0] = -q[0]; out[1] = -q[1]; out[2] = -q[2]; out[3] = q[3];
    return out;
  }
  function rotate(out, q, v) {
    const [x,y,z,w] = q, [a,b,c] = v;
    const u = 2*(y*c-z*b), t = 2*(z*a-x*c), s = 2*(x*b-y*a);
    out[0] = a+w*u+y*s-z*t;
    out[1] = b+w*t+z*u-x*s;
    out[2] = c+w*s+x*t-y*u;
    return out;
  }
  function xyz(out, x, y, z) {
    const sx = Math.sin(x/2), cx = Math.cos(x/2);
    const sy = Math.sin(y/2), cy = Math.cos(y/2);
    const sz = Math.sin(z/2), cz = Math.cos(z/2);
    out[0] = sx*cy*cz + cx*sy*sz;
    out[1] = cx*sy*cz - sx*cy*sz;
    out[2] = cx*cy*sz + sx*sy*cz;
    out[3] = cx*cy*cz - sx*sy*sz;
    return normalize(out, out);
  }
  function rotationDistance2(a, b) {
    const sign = qdot(a, b) >= 0 ? 1 : -1;
    let sum = 0;
    for (let i = 0; i < 4; i++) sum += (a[i]-sign*b[i])**2;
    return sum;
  }
  const rotationAngle = (a, b) => 4*Math.asin(Math.min(1, .5*Math.sqrt(rotationDistance2(a,b))));
  function roundEven(x) {
    const floor = Math.floor(x);
    return x-floor === .5 ? floor + Math.abs(floor%2) : Math.round(x);
  }
  function periodicClamp(value, min, max, reference) {
    const first = Math.ceil((min-value)/TAU), last = Math.floor((max-value)/TAU);
    if (first <= last) return clamp(value+TAU*clamp(roundEven((reference-value)/TAU), first, last), min, max);
    const lo = min-value, hi = max-value;
    const dl = Math.abs(lo-TAU*roundEven(lo/TAU)), dh = Math.abs(hi-TAU*roundEven(hi/TAU));
    if (Math.abs(dl-dh) < 1e-12) return Math.abs(min-reference) <= Math.abs(max-reference) ? min : max;
    return dl < dh ? min : max;
  }
  function cap(start, end, maxAngle) {
    const angle = rotationAngle(start, end);
    if (angle <= maxAngle) return;
    const half = angle/2, fraction = maxAngle/angle, denominator = Math.sin(half);
    const a = Math.sin((1-fraction)*half)/denominator;
    const b = (qdot(start,end) < 0 ? -1 : 1)*Math.sin(fraction*half)/denominator;
    for (let i = 0; i < 4; i++) end[i] = a*start[i]+b*end[i];
    normalize(end, end);
  }

  function compile(bones, order, sources) {
    const n = bones.length, parent = new Int32Array(n), bind = new Array(n);
    const seen = new Uint8Array(n), enter = new Int32Array(n), leave = new Int32Array(n);
    const head = new Int32Array(n).fill(-1), next = new Int32Array(n).fill(-1);
    const index = (i, root = false) => Number.isInteger(i) && i >= (root ? -1 : 0) && i < n;
    requireValid(order.length === n, 'order size');
    for (let i = 0; i < n; i++) {
      const b = bones[i];
      requireValid(b?.length === 4 && b.every(Number.isFinite) && index(b[0], true) && b[0] !== i, 'bone row');
      parent[i] = b[0]; bind[i] = b.slice(1);
    }
    for (const b of order) {
      requireValid(index(b) && !seen[b] && (parent[b] < 0 || seen[parent[b]]), 'parent-first order required');
      seen[b] = 1;
      if (parent[b] >= 0) { next[b] = head[parent[b]]; head[parent[b]] = b; }
    }
    // DFS intervals work even if the supplied parent-first order interleaves branches.
    const stack = new Int32Array(n), cursor = new Int32Array(n);
    let time = 0;
    for (const root of order) if (parent[root] < 0) {
      let top = 0;
      stack[0] = root; cursor[0] = head[root]; enter[root] = time++;
      while (top >= 0) {
        const child = cursor[top];
        if (child < 0) leave[stack[top--]] = time;
        else {
          cursor[top] = next[child]; stack[++top] = child;
          cursor[top] = head[child]; enter[child] = time++;
        }
      }
    }
    const descendant = (b, a) => enter[a] <= enter[b] && enter[b] < leave[a];
    const chains = sources.map(source => {
      requireValid(source && Array.isArray(source.links) && index(source.controller) && index(source.target)
        && Number.isSafeInteger(source.loops) && source.loops >= 0
        && Number.isFinite(source.angle) && source.angle >= 0, 'chain/budget');
      const poses = [], lookup = new Int32Array(n).fill(-1), used = new Set();
      function add(b) {
        if (b < 0) return -1;
        if (lookup[b] < 0) {
          lookup[b] = poses.length;
          poses.push({bone:b, position:vector(), rotation:quaternion(), delta:quaternion(), shift:vector(), saved:new Float64Array(14)});
        }
        return lookup[b];
      }
      const controller = add(source.controller), target = add(source.target);
      let length = 0, previous = source.target;
      const links = source.links.map(row => {
        requireValid(row && (row.length === 1 || row.length === 7) && index(row[0]) && !used.has(row[0]), 'link row/duplicate');
        const bone = row[0]; used.add(bone);
        const l = {bone, pose:add(bone), parentPose:add(parent[bone]), hinge:-1, limited:row.length === 7,
          eligible:bone !== source.target && descendant(source.target,bone) && !descendant(source.controller,bone)};
        if (l.limited) {
          l.min = row.slice(1,4); l.max = row.slice(4,7); l.middle = midpoint(l);
          let free = 0;
          for (let a = 0; a < 3; a++) {
            requireValid(Number.isFinite(l.min[a]) && Number.isFinite(l.max[a]) && l.min[a] <= l.max[a], 'Euler interval');
            if (l.min[a] !== l.max[a]) { free++; l.hinge = a; }
          }
          if (free !== 1) l.hinge = -1;
          if (l.hinge >= 0) {
            const a = l.hinge;
            l.pre = xyz(quaternion(), a > 0 ? l.min[0] : 0, a > 1 ? l.min[1] : 0, 0);
            l.post = xyz(quaternion(), 0, a < 1 ? l.min[1] : 0, a < 2 ? l.min[2] : 0);
            l.hingeAxis = vector(); l.hingeAxis[a] = 1; rotate(l.hingeAxis,l.pre,l.hingeAxis);
          }
        }
        if (l.eligible) { length += Math.sqrt(distance2(bind[previous],bind[bone])); previous = bone; }
        return l;
      });
      for (const l of links) l.affected = poses.flatMap((p,i) => descendant(p.bone,l.bone) ? [i] : []);
      const owner = new Int32Array(n).fill(-1), affectedBones = [], owners = [];
      for (const l of links) if (l.eligible) owner[l.bone] = l.pose;
      for (const b of order) {
        if (owner[b] < 0 && parent[b] >= 0) owner[b] = owner[parent[b]];
        if (owner[b] >= 0) { affectedBones.push(b); owners.push(owner[b]); }
      }
      return {switchKey:source.controller, controller, target, poses, links, affectedBones, owners,
        loops:source.loops, angle:Math.min(source.angle,Math.PI), tolerance2:Math.max(1e-6,length*1e-5)**2};
    });
    return {bind, chains, descendant};
  }

  // Synchronous scratch storage, reused across visits/calls. No pose is retained
  // between invocations: before-IK and after-IK may share the same skeleton.
  const local = quaternion(), projected = quaternion(), candidate = quaternion(), step = quaternion();
  const temporary = quaternion(), trial = quaternion(), current = vector(), nextAngles = vector();
  const from = vector(), to = vector(), axis = vector(), translation = vector();
  function project(q, l, reference, out, angles) {
    if (l.hinge >= 0) {
      conjugate(temporary,l.pre); multiply(temporary,temporary,q);
      conjugate(trial,l.post); multiply(temporary,temporary,trial);
      angles.set(l.min);
      const a = l.hinge;
      angles[a] = periodicClamp(2*Math.atan2(temporary[a],temporary[3]),l.min[a],l.max[a],reference[a]);
      xyz(out,angles[0],angles[1],angles[2]);
      return;
    }
    const [qx,qy,qz,qw] = q, scale = 2/qdot(q,q);
    const sy = clamp(scale*(qx*qz+qy*qw),-1,1);
    const r00 = 1-scale*(qy*qy+qz*qz), r01 = scale*(qx*qy-qz*qw);
    const y = Math.atan2(sy,Math.hypot(r00,r01));
    const x = Math.atan2(scale*(qx*qw-qy*qz),1-scale*(qx*qx+qy*qy)), z = Math.atan2(-r01,r00);
    const rx = reference[0], ry = reference[1], rz = reference[2];
    let bestScore = -Infinity, bestDistance = Infinity;
    function consider(x, y, z) {
      x = periodicClamp(x,l.min[0],l.max[0],rx);
      y = periodicClamp(y,l.min[1],l.max[1],ry);
      z = periodicClamp(z,l.min[2],l.max[2],rz);
      xyz(trial,x,y,z);
      const score = -rotationDistance2(q,trial), distance = (x-rx)**2+(y-ry)**2+(z-rz)**2;
      if (score > bestScore+1e-14 || (Math.abs(score-bestScore) <= 1e-14 && distance < bestDistance)) {
        bestScore = score; bestDistance = distance;
        angles[0] = x; angles[1] = y; angles[2] = z;
      }
    }
    consider(x,y,z); consider(x+Math.PI,Math.PI-y,z+Math.PI);
    if (1-Math.abs(sy) < 1e-6) {
      const sign = sy >= 0 ? 1 : -1;
      const coupled = Math.atan2(sign*scale*(qx*qy+qz*qw),1-scale*(qx*qx+qz*qz));
      consider(rx,y,sign*(coupled-rx)); consider(coupled-sign*rz,y,rz);
      consider(l.min[0],y,sign*(coupled-l.min[0])); consider(l.max[0],y,sign*(coupled-l.max[0]));
      consider(coupled-sign*l.min[2],y,l.min[2]); consider(coupled-sign*l.max[2],y,l.max[2]);
    }
    xyz(out,angles[0],angles[1],angles[2]);
  }
  function localRotation(c, l) {
    const r = c.poses[l.pose].rotation;
    if (l.parentPose < 0) local.set(r);
    else { conjugate(local,c.poses[l.parentPose].rotation); multiply(local,local,r); normalize(local,local); }
  }
  function limitsValid(c) {
    for (const l of c.links) if (l.eligible && l.limited) {
      localRotation(c,l); project(local,l,l.middle,projected,current);
      if (rotationDistance2(local,projected) > LIMIT_EPS2) return false;
    }
    return true;
  }
  function applyLocal(c, l, desired) {
    if (rotationDistance2(local,desired) <= ROT_EPS2) return false;
    const joint = c.poses[l.pose], pivot = joint.position;
    if (l.parentPose < 0) step.set(desired);
    else multiply(step,c.poses[l.parentPose].rotation,desired);
    conjugate(temporary,joint.rotation); multiply(step,step,temporary); normalize(step,step);
    rotate(translation,step,pivot);
    const px = pivot[0], py = pivot[1], pz = pivot[2];
    translation[0] = px-translation[0]; translation[1] = py-translation[1]; translation[2] = pz-translation[2];
    for (const i of l.affected) {
      const p = c.poses[i];
      p.position[0] -= px; p.position[1] -= py; p.position[2] -= pz;
      rotate(p.position,step,p.position);
      p.position[0] += px; p.position[1] += py; p.position[2] += pz;
      multiply(p.rotation,step,p.rotation); normalize(p.rotation,p.rotation);
      rotate(p.shift,step,p.shift);
      for (let a = 0; a < 3; a++) p.shift[a] += translation[a];
      multiply(p.delta,step,p.delta); normalize(p.delta,p.delta);
    }
    return true;
  }
  function antiparallelLimited(c, l) {
    let best = 0, increment = 0, selected = -1;
    const sx = Math.sin(current[0]), cx = Math.cos(current[0]);
    const sy = Math.sin(current[1]), cy = Math.cos(current[1]);
    for (let a = 0; a < 3; a++) {
      const positive = l.max[a]-current[a], negative = current[a]-l.min[a];
      const change = positive >= negative ? Math.min(c.angle,positive) : -Math.min(c.angle,negative);
      axis[0] = a === 0 ? 1 : a === 1 ? 0 : sy;
      axis[1] = a === 0 ? 0 : a === 1 ? cx : -sx*cy;
      axis[2] = a === 0 ? 0 : a === 1 ? sx : cx*cy;
      if (l.parentPose >= 0) rotate(axis,c.poses[l.parentPose].rotation,axis);
      const axial = dot(axis,from), score = Math.max(0,dot(from,from)-axial*axial)*Math.sin(change/2)**2;
      if (score > best) { best = score; increment = change; selected = a; }
    }
    if (selected < 0) return false;
    nextAngles.set(current); nextAngles[selected] += increment;
    xyz(candidate,nextAngles[0],nextAngles[1],nextAngles[2]);
    return applyLocal(c,l,candidate);
  }
  function visit(c, l, seed) {
    const joint = c.poses[l.pose];
    localRotation(c,l);
    if (l.limited) {
      project(local,l,l.middle,projected,current);
      if (rotationDistance2(local,projected) > LIMIT_EPS2) {
        candidate.set(projected); cap(local,candidate,c.angle);
        return applyLocal(c,l,candidate);
      }
    }
    for (let a = 0; a < 3; a++) {
      from[a] = c.poses[c.target].position[a]-joint.position[a];
      to[a] = c.poses[c.controller].position[a]-joint.position[a];
    }
    const f2 = dot(from,from), t2 = dot(to,to);
    if (f2 <= VECTOR_EPS2 || t2 <= VECTOR_EPS2) return false;
    axis[0] = from[1]*to[2]-from[2]*to[1];
    axis[1] = from[2]*to[0]-from[0]*to[2];
    axis[2] = from[0]*to[1]-from[1]*to[0];
    if (l.hinge >= 0) {
      temporary.set(axis); // Save cross product before replacing axis.
      axis.set(l.hingeAxis);
      if (l.parentPose >= 0) rotate(axis,c.poses[l.parentPose].rotation,axis);
      const af = dot(axis,from), at = dot(axis,to), cross = dot(axis,temporary);
      const a = current[l.hinge];
      let desired = a;
      if (Math.max(0,f2-af*af) > VECTOR_EPS2 && Math.max(0,t2-at*at) > VECTOR_EPS2)
        desired = periodicClamp(a+Math.atan2(cross,dot(from,to)-af*at),l.min[l.hinge],l.max[l.hinge],a);
      if (seed && Math.abs(desired-a) < 1e-6) {
        const direction = l.max[l.hinge]-a > a-l.min[l.hinge] ? 1 : -1;
        desired = clamp(a+direction*Math.min(.05,c.angle),l.min[l.hinge],l.max[l.hinge]);
      }
      nextAngles.set(current); nextAngles[l.hinge] = a+clamp(desired-a,-c.angle,c.angle);
      xyz(candidate,nextAngles[0],nextAngles[1],nextAngles[2]);
    } else {
      const inverse = 1/Math.sqrt(f2*t2), cosine = clamp(dot(from,to)*inverse,-1,1);
      for (let a = 0; a < 3; a++) axis[a] *= inverse;
      const sine = Math.sqrt(dot(axis,axis));
      if (sine <= 1e-10) {
        if (cosine >= 0) return false;
        if (l.limited) return antiparallelLimited(c,l);
        conjugate(temporary,joint.rotation); rotate(from,temporary,from);
        const [x,y,z] = from, ax = Math.abs(x), ay = Math.abs(y), az = Math.abs(z);
        if (ax <= ay && ax <= az) { axis[0] = 0; axis[1] = z; axis[2] = -y; }
        else if (ay <= az) { axis[0] = -z; axis[1] = 0; axis[2] = x; }
        else { axis[0] = y; axis[1] = -x; axis[2] = 0; }
        const norm = Math.hypot(...axis);
        for (let a = 0; a < 3; a++) axis[a] /= norm;
        rotate(axis,joint.rotation,axis);
      } else for (let a = 0; a < 3; a++) axis[a] /= sine;
      const angle = Math.min(c.angle,Math.atan2(sine,cosine)), sin = Math.sin(angle/2);
      for (let a = 0; a < 3; a++) step[a] = axis[a]*sin;
      step[3] = Math.cos(angle/2);
      multiply(candidate,step,joint.rotation);
      if (l.parentPose >= 0) {
        conjugate(temporary,c.poses[l.parentPose].rotation); multiply(candidate,temporary,candidate);
      }
      normalize(candidate,candidate);
      if (l.limited) {
        project(candidate,l,current,projected,nextAngles); candidate.set(projected);
        if (rotationAngle(local,candidate) > c.angle) {
          let sum = 0;
          for (let a = 0; a < 3; a++) sum += Math.abs(nextAngles[a]-current[a]);
          const fraction = sum === 0 ? 0 : Math.min(1,c.angle/sum);
          for (let a = 0; a < 3; a++) nextAngles[a] = current[a]+(nextAngles[a]-current[a])*fraction;
          xyz(candidate,nextAngles[0],nextAngles[1],nextAngles[2]);
        }
      }
    }
    return applyLocal(c,l,candidate);
  }
  function bendSeed(c, descendant) {
    for (let i = 0; i < c.links.length; i++) {
      const knee = c.links[i];
      if (!knee.eligible || knee.hinge < 0) continue;
      for (const upper of c.links) {
        if (!upper.eligible || upper.bone === knee.bone || !descendant(knee.bone,upper.bone)) continue;
        const root = c.poses[upper.pose].position;
        if (distance2(root,c.poses[c.controller].position)+c.tolerance2 < distance2(root,c.poses[c.target].position)) return i;
      }
    }
    return -1;
  }
  function save(c) {
    for (const p of c.poses) {
      p.saved.set(p.position,0); p.saved.set(p.rotation,3);
      p.saved.set(p.delta,7); p.saved.set(p.shift,11);
    }
  }
  function restore(c) {
    for (const p of c.poses) {
      for (let a = 0; a < 3; a++) { p.position[a] = p.saved[a]; p.shift[a] = p.saved[a+11]; }
      for (let a = 0; a < 4; a++) { p.rotation[a] = p.saved[a+3]; p.delta[a] = p.saved[a+7]; }
    }
  }
  function enabled(keys, seconds) {
    if (keys == null || keys.length === 0) return true;
    let low = 0, high = keys.length;
    while (low < high) {
      const mid = Math.floor((low+high)/2), key = keys[mid];
      requireValid(key?.length === 2 && Number.isFinite(key[0]), 'switch key');
      if (key[0] <= seconds) low = mid+1; else high = mid;
    }
    if (!low) return true;
    const state = keys[low-1][1];
    requireValid(state === 0 || state === 1, 'switch state');
    return state === 1;
  }
  const error = c => distance2(c.poses[c.target].position,c.poses[c.controller].position);
  return function solveMeshIk(bones, order, tr, chains, switches, clock) {
    requireValid(Number.isFinite(clock) && tr?.length === bones.length, 'pose/time');
    if (chains == null || chains.length === 0) return 0;
    let byOrder = cache.get(bones);
    if (!byOrder) cache.set(bones,byOrder = new WeakMap());
    let byChains = byOrder.get(order);
    if (!byChains) byOrder.set(order,byChains = new WeakMap());
    let runtime = byChains.get(chains);
    if (!runtime) { runtime = compile(bones,order,chains); byChains.set(chains,runtime); }
    for (const t of tr) requireValid(t?.r?.length === 4 && t?.s?.length === 3
      && t.r.every(Number.isFinite) && t.s.every(Number.isFinite) && Math.abs(qdot(t.r,t.r)-1) < 1e-5, 'finite rigid pose required');
    let count = 0;
    for (const c of runtime.chains) {
      if (!enabled(switches?.[c.switchKey],clock)) continue;
      count++;
      if (!c.loops || !c.angle || !c.affectedBones.length) continue;
      for (const p of c.poses) {
        const t = tr[p.bone];
        normalize(p.rotation,t.r); rotate(p.position,p.rotation,runtime.bind[p.bone]);
        for (let a = 0; a < 3; a++) p.position[a] += t.s[a];
        p.delta.fill(0); p.delta[3] = 1; p.shift.fill(0);
      }
      let haveBest = limitsValid(c), bestError = haveBest ? error(c) : Infinity, seed = -1;
      if (haveBest) save(c);
      for (let sweep = 0; sweep < c.loops; sweep++) {
        if (haveBest && bestError <= c.tolerance2) break;
        const before = error(c);
        let moved = false;
        for (let i = 0; i < c.links.length; i++) {
          const l = c.links[i];
          if (l.eligible) moved = visit(c,l,i === seed) || moved;
        }
        const after = error(c), legal = limitsValid(c);
        if (legal && (!haveBest || after < bestError)) { bestError = after; haveBest = true; save(c); }
        seed = -1;
        if (legal && after > c.tolerance2 && before-after <= Math.max(1e-16,before*1e-7)) seed = bendSeed(c,runtime.descendant);
        if (!moved && seed < 0) break;
      }
      if (haveBest) restore(c);
      // Compose each nearest eligible ancestor's accumulated correction once;
      // this preserves animated offsets and all intervening/non-IK branches.
      for (let i = 0; i < c.affectedBones.length; i++) {
        const p = c.poses[c.owners[i]], d = p.delta, s = p.shift;
        if (d[0] === 0 && d[1] === 0 && d[2] === 0 && s[0] === 0 && s[1] === 0 && s[2] === 0) continue;
        const t = tr[c.affectedBones[i]];
        multiply(t.r,d,t.r); normalize(t.r,t.r); rotate(t.s,d,t.s);
        for (let a = 0; a < 3; a++) t.s[a] += s[a];
      }
    }
    return count;
  };
})();
