'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../ui/preview_skin.js'), 'utf8');
const sandbox = {};
vm.createContext(sandbox);
new vm.Script(source, { filename: 'preview_skin.js' }).runInContext(sandbox);
const skinMeshPoint = sandbox.skinMeshPoint || vm.runInContext('skinMeshPoint', sandbox);

const S2 = Math.SQRT1_2;
const I = [0, 0, 0, 1];
const Q90X = [S2, 0, 0, S2];
const Q90Y = [0, S2, 0, S2];
const Q90Z = [0, 0, S2, S2];
const Q120 = [0.5, 0.5, 0.5, 0.5];

const bone = (r, s = [0, 0, 0]) => ({ r, s });
const vertex = (x, y, z, ...inf) => {
 const p = [x, y, z, 0, 0, 0, 0, 0, 0, 0, 0];
 for (let i = 0; i < inf.length; i += 2) { p[3 + i] = inf[i]; p[4 + i] = inf[i + 1]; }
 return p;
};
const linear = (p, tr, offset) => skinMeshPoint(p, undefined, tr, offset);

function rotate(q, v) {
 const x = q[0], y = q[1], z = q[2], w = q[3];
 const len = Math.hypot(x, y, z, w) || 1;
 const a = x / len, b = y / len, c = z / len, d = w / len;
 const cx = b * v[2] - c * v[1], cy = c * v[0] - a * v[2], cz = a * v[1] - b * v[0];
 const rx = b * cz - c * cy, ry = c * cx - a * cz, rz = a * cy - b * cx;
 return [v[0] + 2 * (rx + d * cx), v[1] + 2 * (ry + d * cy), v[2] + 2 * (rz + d * cz)];
}

function assertPoint(actual, expected, eps = 1e-9, label = '') {
 assert.equal(actual.length, 3, `${label} length`);
 for (let i = 0; i < 3; i++) {
  const tol = eps * Math.max(1, Math.abs(expected[i]));
  assert.ok(Math.abs(actual[i] - expected[i]) <= tol,
   `${label} component ${i}: got ${actual[i]}, expected ${expected[i]}`);
 }
}

function qnorm(q) {
 const len = Math.hypot(q[0], q[1], q[2], q[3]);
 return [q[0] / len, q[1] / len, q[2] / len, q[3] / len];
}
function qmul(a, b) {
 return [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]
 ];
}
function dlb(v, influences) {
 let sum = null, dual = [0, 0, 0, 0], ref = null;
 for (const { q, t, w } of influences) {
  let qn = qnorm(q);
  if (!ref) ref = qn;
  if (qn[0] * ref[0] + qn[1] * ref[1] + qn[2] * ref[2] + qn[3] * ref[3] < 0) qn = qn.map(x => -x);
  const h = qmul([t[0], t[1], t[2], 0], qn).map(x => 0.5 * x);
  sum = sum ? sum.map((x, i) => x + w * qn[i]) : qn.map(x => w * x);
  dual = dual.map((x, i) => x + w * h[i]);
 }
 const len = Math.hypot(...sum);
 const q = sum.map(x => x / len), d = dual.map(x => x / len);
 const prod = qmul(d, [-q[0], -q[1], -q[2], q[3]]);
 const r = rotate(q, v);
 return [r[0] + 2 * prod[0], r[1] + 2 * prod[1], r[2] + 2 * prod[2]];
}

function deepFreeze(o) {
 if (o && typeof o === 'object' && !Object.isFrozen(o)) {
  Object.freeze(o);
  for (const k of Object.keys(o)) deepFreeze(o[k]);
 }
 return o;
}

test('loads as a classic script and exposes skinMeshPoint', () => {
 assert.equal(typeof skinMeshPoint, 'function');
 assert.equal(skinMeshPoint.name, 'skinMeshPoint');
});

test('identity paths still apply the vertex morph offset', () => {
 const p = vertex(1, 2, 3, 0, 1);
 assertPoint(skinMeshPoint(p), [1, 2, 3]);
 assertPoint(skinMeshPoint(p, undefined, undefined), [1, 2, 3]);
 assertPoint(skinMeshPoint(p, undefined, null), [1, 2, 3]);
 assertPoint(skinMeshPoint(p, [4], undefined, [0.5, -1, 2]), [1.5, 1, 5]);
 assertPoint(skinMeshPoint(p, [3, 0, 0, 0, 0, 0, 0, 0, 0, 0], [], [1, 1, 1]), [2, 3, 4]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0), undefined, [bone(I)]), [1, 2, 3]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1e-8), undefined, [bone(I, [5, 0, 0])]), [1, 2, 3]);
 assertPoint(skinMeshPoint(p, [4], [], [1, 2, 3]), [2, 4, 6]);
 assertPoint(skinMeshPoint(p, [4], [bone(I)], [1, 2, 3]), [2, 4, 6]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0, 1, 0, 2, 0, 3, 0), [4], [bone(I)]), [1, 2, 3]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0, 1, 0, 0, 0.5, 3, 0),
  [3, 0, 0, 0, 1, 0, 0, 0, 1, 0], [bone(I), bone(I)]), [1, 2, 3]);
});

test('linear skinning blends weighted rotations and translations', () => {
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.25, 1, 0.75), undefined,
  [bone(I, [4, 0, 0]), bone(I, [0, 8, -4])]), [2, 8, 0]);

 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.8, 1, 0.4), undefined,
  [bone(Q90Z, [1, 0, -1]), bone(I, [0, 1, 1])]), [-0.4, 2, 3.2]);

 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 1), undefined, [bone(Q120)]), [0, 1, 0]);
 assertPoint(skinMeshPoint(vertex(0, 1, 0, 0, 1), undefined, [bone(Q120)]), [0, 0, 1]);
 assertPoint(skinMeshPoint(vertex(0, 0, 1, 0, 1), undefined, [bone(Q120)]), [1, 0, 0]);
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 1), undefined, [bone([1, 1, 1, 1])]), [0, 1, 0]);

 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1), undefined, [bone(Q90X, [10, 20, 30])]), [11, 17, 32]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1), undefined, [bone(Q90Y, [10, 20, 30])]), [13, 22, 29]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1), undefined, [bone([1, 0, 0, 0], [0, 0, 1])]), [1, -2, -2]);

 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, 0.5), undefined,
  [bone(Q90X, [1, 2, 3]), bone([0, 0, -S2, S2], [0, 0, 1])]), [2, -1, 4.5]);
});

test('linear skinning skips invalid influences exactly like the Java loop', () => {
 const tr2 = [bone(I, [4, 0, 0]), bone(I, [0, 0, 8])];
 const half = [0.5, 1, 5.5];

 assertPoint(skinMeshPoint([1, 2, 3, 0, 0, 1, 0.5, 7, 0.5, 99, 0.5], undefined, tr2), half);
 assertPoint(skinMeshPoint([1, 2, 3, 0, NaN, 1, 0.5, 1, Infinity, 0, -1], undefined, tr2), half);
 assertPoint(skinMeshPoint([1, 2, 3, NaN, 0.5, Infinity, 0.5, -Infinity, 0.5, 1, 0.5], undefined, tr2), half);
 assertPoint(skinMeshPoint([1, 2, 3, 1.9, 1], undefined, tr2), [1, 2, 11]);
 assertPoint(skinMeshPoint([1, 2, 3, 0, 0.5, 1, 0.5], undefined, [null, bone(I, [0, 3, 0])]), [0.5, 2.5, 1.5]);
 assertPoint(skinMeshPoint([1, 2, 3, 0, -0.5, 1, 0.5], undefined, tr2), half);

 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 2e-8), undefined, [bone(I, [5, 0, 0])]),
  [6 * 2e-8, 2 * 2e-8, 3 * 2e-8]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1e-8, 0, 1e-8), undefined, [bone(I, [5, 0, 0])]),
  [12 * 1e-8, 4 * 1e-8, 6 * 1e-8]);
});

test('QDEF single influence reproduces rigid rotation plus translation', () => {
 const v = [1.25, -2.5, 0.75], t = [3, -1.5, 4];
 const quats = [I, Q90X, Q90Y, Q90Z, Q120, [0.3, -0.5, 0.7, 0.6], [1, 2, 3, 4]];
 for (const q of quats) {
  const tr = [bone(q, t)];
  const expected = rotate(q, v).map((c, i) => c + t[i]);
  assertPoint(skinMeshPoint(vertex(...v, 0, 1), [4], tr), expected, 1e-9, 'unit weight');
  assertPoint(skinMeshPoint(vertex(...v, 0, 0.5), [4, 'ignored'], tr), expected, 1e-9, 'half weight');
  assertPoint(skinMeshPoint([...v, 0, 0, 0, 1], [4], tr), expected, 1e-9, 'zero then one');
 }
 const q = [0.3, -0.5, 0.7, 0.6];
 const expected = rotate(q, v).map((c, i) => c + t[i]);
 assertPoint(skinMeshPoint(vertex(...v, 0, 0.3, 1, 0.7), [4], [bone(q, t), bone(q, t)]), expected);
 assertPoint(skinMeshPoint(vertex(...v, 0, 0.6, 1, 1.4), [4], [bone(q, t), bone(q, t)]), expected);
});

test('QDEF blends quaternions and dual parts like the Java solver', () => {
 const tr = [bone([0, 0, 1, 0], [2, 0, 0]), bone(I)];
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, 0.5), [4], tr), [-1, 0, 3]);
 assertPoint(skinMeshPoint(vertex(0, 0, 0, 0, 0.5, 1, 0.5), [4], tr), [1, -1, 0]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.25, 1, 0.25), [4], tr), [-1, 0, 3]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.3, 1, 0.3), [4], tr), [-1, 0, 3]);

 const tr2 = [bone(Q90Z, [1, 0, 0]), bone(Q90X, [0, 2, 0])];
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, 0.5), [4], tr2), [0.5, 1 / 6, 19 / 6]);
 const expected = dlb([1, 2, 3], [
  { q: Q90Z, t: [1, 0, 0], w: 0.5 }, { q: Q90X, t: [0, 2, 0], w: 0.5 }
 ]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, 0.5), [4], tr2), expected);
});

test('QDEF aligns antipodal quaternions and handles invalid or tiny weights', () => {
 const zero = [3, 0, 0, 0, 0, 0, 0, 0, 0, 0];
 const tr = [bone(I), bone([0, 0, -S2, -S2])];
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.5, 1, 0.5), [4], tr), [S2, S2, 0]);
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.5, 1, 0.5), [4], [bone(I), bone(Q90Z)]), [S2, S2, 0]);

 const tr2 = [bone(I), bone(I, [2, 0, 0])];
 assertPoint(skinMeshPoint([1, 2, 3, 0, 0, 1, NaN, 5, 0.5, 0, -1], [4], tr2, [1, 1, 1]), [2, 3, 4]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, Infinity, 1, -0.5), [4], tr2), [1, 2, 3]);
 assertPoint(skinMeshPoint([1, 2, 3, 0, 0.5, 1, Infinity], [4], tr2), [1, 2, 3]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1e-11, 1, 1e-11), [4], [bone(I), bone(Q90X)]), [1, 2, 3]);

 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 1), [4], [bone(Q90Z, [10, 0, 0])], [1, 0, 0]), [10, 2, 0]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1), [4], [bone(Q90Z)], [0.5, -0.5, 1]), [-1.5, 1.5, 4]);
});

test('SDEF reduces to the rigid transform when both bones share it', () => {
 const q = [0.3, -0.5, 0.7, 0.6], t = [3, -1, 2], c = [0.5, -1, 2], r0 = [2, 0, 1], r1 = [-1, 3, 0];
 const extra = [3, ...c, ...r0, ...r1];
 const v = [1, 2, 3];
 const expected = rotate(q, v).map((x, i) => x + t[i]);
 assertPoint(skinMeshPoint(vertex(...v, 0, 0.3, 0, 0.7), extra, [bone(q, t)]), expected);
 assertPoint(skinMeshPoint(vertex(...v, 0, 0.3, 1, 0.7), extra, [bone(q, t), bone(q, t)]), expected);
 assertPoint(skinMeshPoint(vertex(...v, 0, 0.25, 0, 0.75), extra, [bone(q, t)], [-0.5, 1, 2]),
  rotate(q, [0.5, 3, 5]).map((x, i) => x + t[i]));

 const q120 = Q120;
 assertPoint(rotate(q120, [1, 2, 3]).map((x, i) => x + [3, -1, 2][i]), [6, 0, 4]);
 const extra120 = [3, 0.5, -1, 2, 2, 0, 1, -1, 3, 0];
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.3, 0, 0.7), extra120, [bone(q120, [3, -1, 2])]), [6, 0, 4]);
});

test('SDEF NLERP, SLERP and unnormalised weights match the Java formulas', () => {
 const zero = [3, 0, 0, 0, 0, 0, 0, 0, 0, 0];
 const nlerp = [3, 0.5, -0.25, 1, 2, 0, 0, 0, 2, 0];
 const tr = [bone(Q90Z, [10, 0, 0]), bone(Q90Z, [0, 20, 0])];
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.3, 1, 0.7), nlerp, tr), [1, 15, 3]);

 const tr2 = [bone(I), bone(Q90Z)];
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.5, 1, 0.5), zero, tr2), [S2, S2, 0]);
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.8, 1, 0.2), zero, tr2),
  [Math.cos(Math.PI / 10), Math.sin(Math.PI / 10), 0]);
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.5, 1, 0.5), zero,
  [bone(I), bone([0, 0, -S2, -S2])]), [S2, S2, 0]);

 const a = Math.PI / 180;
 const q1 = [0, 0, Math.sin(a), Math.cos(a)];
 const s = [0, 0, 0.4 * Math.sin(a), 0.6 + 0.4 * Math.cos(a)];
 const theta = 2 * Math.atan2(s[2], s[3]);
 const nlerpExpected = [Math.cos(theta), Math.sin(theta), 0];
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.6, 1, 0.4), zero, [bone(I), bone(q1)]), nlerpExpected);
 assert.ok(Math.abs(theta - (0.8 * Math.PI / 180)) > 1e-8, 'NLERP branch must differ from SLERP');

 const tr4 = [bone(Q90Z, [2, 4, 6]), bone(Q90Z, [10, 20, 30])];
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.2, 1, 0.6), zero, tr4), [6.4, 13.8, 19.2]);

 const q = [0.3, -0.5, 0.7, 0.6], t = [4, -2, 1], v = [1.5, -2, 3];
 const extra = [3, 1, 2, 3, 0.5, -1, 2, 2, 0, -3];
 const rigid = rotate(q, v).map((x, i) => x + t[i]);
 const tr5 = [bone(q, t), bone(Q120, [100, 100, 100])];
 assertPoint(skinMeshPoint(vertex(...v, 0, 1, 1, 0), extra, tr5), rigid);
 const c0 = [1, 2, 3], r0 = [0.5, -1, 2], w0 = 0.4;
 const p0 = c0.map((x, i) => x + 0.5 * (r0[i] - w0 * r0[i]));
 const a0 = rotate(q, p0).map((x, i) => x + t[i]);
 const rel = rotate(q, v.map((x, i) => x - c0[i]));
 assertPoint(skinMeshPoint(vertex(...v, 0, w0, 1, 0), extra, tr5),
  rel.map((x, i) => x + w0 * a0[i]));
});

test('SDEF falls back to linear skinning on invalid input', () => {
 const tr = [bone(Q90Z, [2, 0, 0]), bone(I, [0, 4, 0])];
 const sdef = [3, 0.5, -0.25, 1, 2, 0, 0, 0, 2, 0];
 const cases = [
  [vertex(1, 2, 3, 0, 0.5, 1, -0.2), [0, 0.5, 1.5]],
  [vertex(1, 2, 3, 0, Infinity, 1, 0.7), [0.7, 4.2, 2.1]],
  [vertex(1, 2, 3, 0, 0.5, 1, NaN), [0, 0.5, 1.5]],
  [vertex(1, 2, 3, 0, 0.5, 1, Infinity), [0, 0.5, 1.5]],
  [vertex(1, 2, 3, 5, 0.5, 1, 0.7), [0.7, 4.2, 2.1]],
  [vertex(1, 2, 3, 0, 0.5, 5, 0.7), [0, 0.5, 1.5]],
  [vertex(1, 2, 3, -1, 0.5, 1, 0.7), [0.7, 4.2, 2.1]],
  [vertex(1, 2, 3, 0, 0.5, 2.5, 0.7), [0, 0.5, 1.5]],
  [vertex(1, 2, 3, Infinity, 0.5, 1, 0.7), [0.7, 4.2, 2.1]],
  [vertex(1, 2, 3, 0, 0.5, NaN, 0.7), [0, 0.5, 1.5]]
 ];
 for (const [p, expected] of cases) {
  assertPoint(linear(p, tr), expected);
  assertPoint(skinMeshPoint(p, sdef, tr), expected);
 }
 const extra = [3, 0.5, -0.25, 1, 2, 0, 0, 0, 2, 0];
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, -0.2), [3, 0, 0, 0, 0, 0, 0, 0, 0, 0], tr, [0, 1, 0]),
  [-0.5, 0.5, 1.5]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, 0.7), extra, [null, bone(I, [0, 4, 0])]),
  linear(vertex(1, 2, 3, 0, 0.5, 1, 0.7), [null, bone(I, [0, 4, 0])]));

 const pFrac = vertex(1, 2, 3, 0.9, 0.5, 1.9, 0.5);
 assert.deepEqual(skinMeshPoint(pFrac, extra, tr), skinMeshPoint(vertex(1, 2, 3, 0, 0.5, 1, 0.5), extra, tr));

 const pBase = vertex(1, 2, 3, 0, 0.3, 1, 0.7);
 const expectedLinear = linear(pBase, tr);
 for (const malformed of [[], [2], [3], [3, 0, 0, 0, 0, 0, 0, 0, 0], [3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [5]]) {
  assertPoint(skinMeshPoint(pBase, malformed, tr), expectedLinear);
 }
 assert.deepEqual(skinMeshPoint(pBase, [4, 'x'], tr), skinMeshPoint(pBase, [4], tr));

 const pZero = vertex(1, 2, 3, 0, 0, 1, 0, 0, 0.5, 0, 0);
 assertPoint(skinMeshPoint(pZero, extra, tr, [0, 0.5, 0]), [1, 2.5, 3]);
 assertPoint(skinMeshPoint(vertex(1, 2, 3, 0, 1e-8, 1, 0), extra, tr), [1, 2, 3]);
});

test('SDEF handles zero weight, rotation centres and offsets', () => {
 const extra = [3, 1, 0, 0, 0, 0, 0, 0, 0, 0];
 assertPoint(skinMeshPoint(vertex(0, 0, 0, 0, 1, 0, 0), extra, [bone(Q90Z)]), [0, 0, 0]);
 assertPoint(skinMeshPoint(vertex(0, 0, 0, 0, 1, 0, 0), extra, [bone(Q90Z)], [1, 0, 0]), [0, 1, 0]);

 const extra2 = [3, -2, 1, 0.5, 3, -1, 2, -0.5, 2, 1];
 const q = [0.3, -0.5, 0.7, 0.6], t = [1, -2, 3], v = [2.5, -1, 0.75], off = [0.5, 0.25, -1.5];
 const expected = rotate(q, v.map((x, i) => x + off[i])).map((x, i) => x + t[i]);
 assertPoint(skinMeshPoint(vertex(...v, 0, 1, 1, 0), extra2, [bone(q, t), bone(Q90X, [9, 9, 9])], off),
  expected);
});

test('reuses cached rotations without going stale on mutation', () => {
 const tr = [bone([0, 0, 0, 1])];
 const p = vertex(1, 2, 3, 0, 1);
 assertPoint(skinMeshPoint(p, undefined, tr), [1, 2, 3]);
 tr[0].s[0] = 5;
 assertPoint(skinMeshPoint(p, undefined, tr), [6, 2, 3]);
 tr[0].r[2] = S2;
 tr[0].r[3] = S2;
 assertPoint(skinMeshPoint(p, undefined, tr), [3, 1, 3]);
 tr[0].r = [0, 0, 0, 1];
 tr[0].s = [0, 0, 0];
 assertPoint(skinMeshPoint(p, undefined, tr), [1, 2, 3]);
 tr.push(bone(Q90Z, [0, 10, 0]));
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 1, 1), undefined, tr), [0, 11, 0]);

 const shared = [bone(Q90Z, [0, 0, 0]), bone(Q90Z, [1, 0, 0])];
 assertPoint(skinMeshPoint(vertex(1, 0, 0, 0, 0.5, 1, 0.5), undefined, shared), [0.5, 1, 0]);

 const a = [bone(I, [1, 0, 0])], b = [bone(I, [0, 2, 0])];
 assertPoint(skinMeshPoint(p, undefined, a), [2, 2, 3]);
 assertPoint(skinMeshPoint(p, undefined, b), [1, 4, 3]);
 assertPoint(skinMeshPoint(p, undefined, a), [2, 2, 3]);
});

test('does not mutate frozen inputs in any mode', () => {
 const makeTr = () => [bone(Q90Z, [1, 2, 3]), bone(Q120, [4, 5, 6])];
 const p = [1, 2, 3, 0, 0.3, 1, 0.7, 0, 0, 0, 0];
 const offset = [0.1, -0.2, 0.3];
 const extraS = [3, 0.5, 0.25, -1, 1, 0, 0, 0, 1, 0];
 const expected = [
  linear(p, makeTr(), offset),
  skinMeshPoint(p, [4], makeTr(), offset),
  skinMeshPoint(p, extraS, makeTr(), offset)
 ];
 const frozen = deepFreeze({ tr: makeTr(), p: [...p], offset: [...offset], extraS: [...extraS], extra: [4] });
 assertPoint(expected[0], linear(p, [bone(Q90Z, [1, 2, 3]), bone(Q120, [4, 5, 6])], offset));
 assert.deepEqual(skinMeshPoint(frozen.p, undefined, frozen.tr, frozen.offset), expected[0]);
 assert.deepEqual(skinMeshPoint(frozen.p, frozen.extra, frozen.tr, frozen.offset), expected[1]);
 assert.deepEqual(skinMeshPoint(frozen.p, frozen.extraS, frozen.tr, frozen.offset), expected[2]);
 assert.deepEqual(frozen.p, p);
 assert.deepEqual(frozen.extraS, extraS);
});

test('randomised cases agree with independent rigid and dual-quaternion references', () => {
 let seed = 0x9e3779b9;
 const rnd = () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
 };
 const vec = () => [rnd() * 6 - 3, rnd() * 6 - 3, rnd() * 6 - 3];
 const quat = () => {
  const u = rnd(), a = rnd() * Math.PI * 2, b = rnd() * Math.PI * 2;
  const s = Math.sqrt(1 - u), c = Math.sqrt(u);
  return [s * Math.sin(a), s * Math.cos(a), c * Math.sin(b), c * Math.cos(b)];
 };
 for (let iter = 0; iter < 60; iter++) {
  const v = vec(), off = vec(), c = vec(), r0 = vec(), r1 = vec();
  const qs = [quat(), quat(), quat(), quat()], ts = [vec(), vec(), vec(), vec()];
  let ws = [rnd() + 0.05, rnd() + 0.05, rnd() + 0.05, rnd() + 0.05];
  const total = ws.reduce((x, y) => x + y, 0);
  ws = ws.map(w => w / total);
  const tr = qs.map((q, i) => bone(q, ts[i]));
  const morphed = v.map((x, i) => x + off[i]);

  const linExpected = [0, 0, 0];
  for (let i = 0; i < 4; i++) {
   const r = rotate(qs[i], morphed);
   for (let j = 0; j < 3; j++) linExpected[j] += ws[i] * (r[j] + ts[i][j]);
  }
  assertPoint(skinMeshPoint([v[0], v[1], v[2], 0, ws[0], 1, ws[1], 2, ws[2], 3, ws[3]],
   undefined, tr, off), linExpected, 1e-9, `linear ${iter}`);

  const q0 = qs[0], t0 = ts[0];
  const rigid = rotate(q0, morphed).map((x, i) => x + t0[i]);
  assertPoint(skinMeshPoint([v[0], v[1], v[2], 0, 1], [4], tr, off), rigid, 1e-9, `qdef rigid ${iter}`);

  const w0 = rnd() + 0.05, w1 = rnd() + 0.05;
  const blend = dlb(morphed, [{ q: q0, t: t0, w: w0 }, { q: qs[1], t: ts[1], w: w1 }]);
  assertPoint(skinMeshPoint([v[0], v[1], v[2], 0, w0, 1, w1], [4], tr, off), blend, 1e-9, `qdef blend ${iter}`);

  const extra = [3, ...c, ...r0, ...r1];
  assertPoint(skinMeshPoint([v[0], v[1], v[2], 0, 0.3, 0, 0.7], extra, [bone(q0, t0)], off),
   rigid, 1e-9, `sdef rigid ${iter}`);
  assertPoint(skinMeshPoint([v[0], v[1], v[2], 0, 1, 1, 0], extra, tr, off),
   rigid, 1e-9, `sdef single ${iter}`);
 }
});
