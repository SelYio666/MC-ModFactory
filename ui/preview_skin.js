'use strict';

const skinMeshEPS = 1e-8;
const skinMeshLEN2 = 1e-20;
const skinMeshCache = new WeakMap();

function skinMeshBone(tr, bone) {
 const t = tr[bone];
 if (!t || !t.r || !t.s) return null;
 let cache = skinMeshCache.get(tr);
 if (!cache || cache.length !== tr.length) skinMeshCache.set(tr, cache = new Array(tr.length));
 const r = t.r, x = r[0], y = r[1], z = r[2], w = r[3];
 const hit = cache[bone];
 if (hit && hit.r === r && hit.x === x && hit.y === y && hit.z === z && hit.w === w) return hit;
 let qx = x, qy = y, qz = z, qw = w;
 const len2 = qx * qx + qy * qy + qz * qz + qw * qw;
 if (len2 > 0 && Number.isFinite(len2)) {
  const inv = 1 / Math.sqrt(len2);
  qx *= inv; qy *= inv; qz *= inv; qw *= inv;
 } else {
  qx = qy = qz = 0; qw = 1;
 }
 const xx = 2 * qx * qx, yy = 2 * qy * qy, zz = 2 * qz * qz;
 const xy = 2 * qx * qy, xz = 2 * qx * qz, yz = 2 * qy * qz;
 const wx = 2 * qw * qx, wy = 2 * qw * qy, wz = 2 * qw * qz;
 const e = {
  r, x, y, z, w, qx, qy, qz, qw,
  m00: 1 - yy - zz, m01: xy + wz, m02: xz - wy,
  m10: xy - wz, m11: 1 - xx - zz, m12: yz + wx,
  m20: xz + wy, m21: yz - wx, m22: 1 - xx - yy
 };
 cache[bone] = e;
 return e;
}

function skinMeshLinear(vx, vy, vz, p, tr, n) {
 let px = 0, py = 0, pz = 0, total = 0;
 for (let s = 3; s < 11; s += 2) {
  const weight = p[s + 1], boneValue = p[s];
  if (!(weight > 0) || !Number.isFinite(weight) || !Number.isFinite(boneValue)) continue;
  const bone = Math.trunc(boneValue);
  if (bone < 0 || bone >= n) continue;
  const e = skinMeshBone(tr, bone);
  if (!e) continue;
  const t = tr[bone].s;
  px += weight * (e.m00 * vx + e.m10 * vy + e.m20 * vz + t[0]);
  py += weight * (e.m01 * vx + e.m11 * vy + e.m21 * vz + t[1]);
  pz += weight * (e.m02 * vx + e.m12 * vy + e.m22 * vz + t[2]);
  total += weight;
 }
 return total > skinMeshEPS ? [px, py, pz] : [vx, vy, vz];
}

function skinMeshQdef(vx, vy, vz, p, tr, n) {
 let ax = 0, ay = 0, az = 0, aw = 0, bx = 0, by = 0, bz = 0, bw = 0;
 let rx = 0, ry = 0, rz = 0, rw = 0, any = false;
 for (let s = 3; s < 11; s += 2) {
  const weight = p[s + 1], boneValue = p[s];
  if (!(weight > 0) || !Number.isFinite(weight) || !Number.isFinite(boneValue)) continue;
  const bone = Math.trunc(boneValue);
  if (bone < 0 || bone >= n) continue;
  const e = skinMeshBone(tr, bone);
  if (!e) continue;
  let qx = e.qx, qy = e.qy, qz = e.qz, qw = e.qw;
  if (!any) { rx = qx; ry = qy; rz = qz; rw = qw; any = true; }
  if (qx * rx + qy * ry + qz * rz + qw * rw < 0) { qx = -qx; qy = -qy; qz = -qz; qw = -qw; }
  const t = tr[bone].s, tx = t[0], ty = t[1], tz = t[2];
  const hx = 0.5 * (tx * qw + ty * qz - tz * qy);
  const hy = 0.5 * (-tx * qz + ty * qw + tz * qx);
  const hz = 0.5 * (tx * qy - ty * qx + tz * qw);
  const hw = 0.5 * (-tx * qx - ty * qy - tz * qz);
  ax += weight * qx; ay += weight * qy; az += weight * qz; aw += weight * qw;
  bx += weight * hx; by += weight * hy; bz += weight * hz; bw += weight * hw;
 }
 if (!any) return [vx, vy, vz];
 const len2 = ax * ax + ay * ay + az * az + aw * aw;
 if (!(len2 > skinMeshLEN2) || !Number.isFinite(len2)) return [vx, vy, vz];
 const inv = 1 / Math.sqrt(len2);
 const qx = ax * inv, qy = ay * inv, qz = az * inv, qw = aw * inv;
 const dx = bx * inv, dy = by * inv, dz = bz * inv, dw = bw * inv;
 const tx = 2 * (-dw * qx + dx * qw - dy * qz + dz * qy);
 const ty = 2 * (-dw * qy + dx * qz + dy * qw - dz * qx);
 const tz = 2 * (-dw * qz - dx * qy + dy * qx + dz * qw);
 const cx = qy * vz - qz * vy, cy = qz * vx - qx * vz, cz = qx * vy - qy * vx;
 return [
  vx + 2 * ((qy * cz - qz * cy) + qw * cx) + tx,
  vy + 2 * ((qz * cx - qx * cz) + qw * cy) + ty,
  vz + 2 * ((qx * cy - qy * cx) + qw * cz) + tz
 ];
}

function skinMeshSdef(vx, vy, vz, p, extra, tr, n) {
 const w0 = p[4], w1 = p[6];
 if (!Number.isFinite(w0) || !Number.isFinite(w1) || w0 < 0 || w1 < 0) return skinMeshLinear(vx, vy, vz, p, tr, n);
 if (!(w0 + w1 > skinMeshEPS)) return [vx, vy, vz];
 const b0f = p[3], b1f = p[5];
 if (!Number.isFinite(b0f) || !Number.isFinite(b1f)) return skinMeshLinear(vx, vy, vz, p, tr, n);
 const b0 = Math.trunc(b0f), b1 = Math.trunc(b1f);
 if (b0 < 0 || b0 >= n || b1 < 0 || b1 >= n) return skinMeshLinear(vx, vy, vz, p, tr, n);
 const e0 = skinMeshBone(tr, b0), e1 = skinMeshBone(tr, b1);
 if (!e0 || !e1) return skinMeshLinear(vx, vy, vz, p, tr, n);
 let q0x = e0.qx, q0y = e0.qy, q0z = e0.qz, q0w = e0.qw;
 let q1x = e1.qx, q1y = e1.qy, q1z = e1.qz, q1w = e1.qw;
 let dot = q0x * q1x + q0y * q1y + q0z * q1z + q0w * q1w;
 if (dot < 0) { q1x = -q1x; q1y = -q1y; q1z = -q1z; q1w = -q1w; dot = -dot; }
 let sx, sy, sz, sw;
 if (dot > 0.9995) {
  sx = q0x + w1 * (q1x - q0x); sy = q0y + w1 * (q1y - q0y);
  sz = q0z + w1 * (q1z - q0z); sw = q0w + w1 * (q1w - q0w);
 } else {
  const d = dot > 1 ? 1 : dot < -1 ? -1 : dot;
  const theta = Math.acos(d), sinTheta = Math.sin(theta);
  if (Math.abs(sinTheta) < 1e-6) {
   sx = q0x + w1 * (q1x - q0x); sy = q0y + w1 * (q1y - q0y);
   sz = q0z + w1 * (q1z - q0z); sw = q0w + w1 * (q1w - q0w);
  } else {
   const k0 = Math.sin((1 - w1) * theta) / sinTheta, k1 = Math.sin(w1 * theta) / sinTheta;
   sx = k0 * q0x + k1 * q1x; sy = k0 * q0y + k1 * q1y;
   sz = k0 * q0z + k1 * q1z; sw = k0 * q0w + k1 * q1w;
  }
 }
 const slen2 = sx * sx + sy * sy + sz * sz + sw * sw;
 if (!(slen2 > skinMeshLEN2) || !Number.isFinite(slen2)) {
  sx = sy = sz = 0; sw = 1;
 } else {
  const inv = 1 / Math.sqrt(slen2);
  sx *= inv; sy *= inv; sz *= inv; sw *= inv;
 }
 const cx = extra[1], cy = extra[2], cz = extra[3];
 const r0x = extra[4], r0y = extra[5], r0z = extra[6];
 const r1x = extra[7], r1y = extra[8], r1z = extra[9];
 const wx = w0 * r0x + w1 * r1x, wy = w0 * r0y + w1 * r1y, wz = w0 * r0z + w1 * r1z;
 const p0x = cx + 0.5 * (r0x - wx), p0y = cy + 0.5 * (r0y - wy), p0z = cz + 0.5 * (r0z - wz);
 const p1x = cx + 0.5 * (r1x - wx), p1y = cy + 0.5 * (r1y - wy), p1z = cz + 0.5 * (r1z - wz);
 const t0 = tr[b0].s, t1 = tr[b1].s;
 const a0x = e0.m00 * p0x + e0.m10 * p0y + e0.m20 * p0z + t0[0];
 const a0y = e0.m01 * p0x + e0.m11 * p0y + e0.m21 * p0z + t0[1];
 const a0z = e0.m02 * p0x + e0.m12 * p0y + e0.m22 * p0z + t0[2];
 const a1x = e1.m00 * p1x + e1.m10 * p1y + e1.m20 * p1z + t1[0];
 const a1y = e1.m01 * p1x + e1.m11 * p1y + e1.m21 * p1z + t1[1];
 const a1z = e1.m02 * p1x + e1.m12 * p1y + e1.m22 * p1z + t1[2];
 const ox = vx - cx, oy = vy - cy, oz = vz - cz;
 const crx = sy * oz - sz * oy, cry = sz * ox - sx * oz, crz = sx * oy - sy * ox;
 return [
  ox + 2 * ((sy * crz - sz * cry) + sw * crx) + w0 * a0x + w1 * a1x,
  oy + 2 * ((sz * crx - sx * crz) + sw * cry) + w0 * a0y + w1 * a1y,
  oz + 2 * ((sx * cry - sy * crx) + sw * crz) + w0 * a0z + w1 * a1z
 ];
}

function skinMeshPoint(p, extra, tr, offset) {
 const dx = offset ? offset[0] : 0, dy = offset ? offset[1] : 0, dz = offset ? offset[2] : 0;
 const vx = p[0] + dx, vy = p[1] + dy, vz = p[2] + dz;
 if (!tr) return [vx, vy, vz];
 const n = tr.length;
 if (extra && extra.length) {
  if (extra[0] === 4) return skinMeshQdef(vx, vy, vz, p, tr, n);
  if (extra[0] === 3 && extra.length === 10) return skinMeshSdef(vx, vy, vz, p, extra, tr, n);
 }
 return skinMeshLinear(vx, vy, vz, p, tr, n);
}
