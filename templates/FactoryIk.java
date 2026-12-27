package factory.mod_@ID@;

import java.util.Arrays;
import java.util.Map;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * PMX CCD solver for rigid, finite, distinct per-bone skin matrices.
 * A skin matrix maps a bind-space point into the current model/world space;
 * in particular, skin[i] * bindPivot[i] is bone i's current pivot.
 *
 * Limits describe the COMPLETE parent-relative rotation, not an extra IK
 * rotation. Euler convention is JOML rotationXYZ: Rx(x) * Ry(y) * Rz(z).
 * Input limits must already use that convention and the game's coordinates.
 * No handedness conversion or knee-name/sign heuristic is performed here.
 * Scaled/sheared matrices are not supported. Translate/rotate the whole model
 * consistently, or run IK in model space before applying a scaled model matrix.
 *
 * Instances reuse scratch storage and must not be used concurrently. The
 * skeleton and chain descriptions are copied. solve() creates no pose objects;
 * boxed controller keys for Map lookup are cached at construction.
 */
final class FactoryIk {
    record Chain(int controller, int target, int loops, float angle, float[][] links) {}

    private static final double TAU = 2.0 * Math.PI;
    private static final double ROT_EPS2 = 1.0e-20;
    private static final double LIMIT_EPS2 = 1.0e-10;
    private static final double VECTOR_EPS2 = 1.0e-20;
    private final int count;
    private final int[] parent, order, enter, leave;
    private final Vector3f[] bind;
    private final RuntimeChain[] chains;

    private final Quaternionf local = new Quaternionf();
    private final Quaternionf projected = new Quaternionf();
    private final Quaternionf candidate = new Quaternionf();
    private final Quaternionf step = new Quaternionf();
    private final Quaternionf temporary = new Quaternionf();
    private final Quaternionf projectionTrial = new Quaternionf();
    private final Vector3f currentAngles = new Vector3f();
    private final Vector3f nextAngles = new Vector3f();
    private final Vector3f from = new Vector3f();
    private final Vector3f to = new Vector3f();
    private final Vector3f axis = new Vector3f();
    private final Vector3f translation = new Vector3f();
    private final Matrix4f correction = new Matrix4f();
    private double bestScore, bestReferenceDistance, bestX, bestY, bestZ;

    private static final class Pose {
        final int bone;
        final Vector3f position = new Vector3f();
        final Quaternionf rotation = new Quaternionf();
        final Quaternionf delta = new Quaternionf();
        final Vector3f shift = new Vector3f();
        final Vector3f savedPosition = new Vector3f();
        final Quaternionf savedRotation = new Quaternionf();
        final Quaternionf savedDelta = new Quaternionf();
        final Vector3f savedShift = new Vector3f();
        Pose(int bone) { this.bone = bone; }
        void save() {
            savedPosition.set(position); savedRotation.set(rotation);
            savedDelta.set(delta); savedShift.set(shift);
        }
        void restore() {
            position.set(savedPosition); rotation.set(savedRotation);
            delta.set(savedDelta); shift.set(savedShift);
        }
    }

    private static final class Link {
        int bone, pose, parentPose, hinge = -1;
        int[] affected;
        boolean eligible, limited;
        final float[] min = new float[3], max = new float[3];
        final Quaternionf pre = new Quaternionf(), post = new Quaternionf();
        final Vector3f hingeAxis = new Vector3f();
    }

    private static final class RuntimeChain {
        Integer switchKey;
        int controller, target, loops;
        float angle;
        double tolerance2;
        Pose[] poses;
        Link[] links;
        int[] affectedBones, owners;
    }

    FactoryIk(float[][] bones, int[] order, Chain[] chains) {
        if (bones == null || order == null || chains == null)
            throw new IllegalArgumentException("Null skeleton/chain array");
        count = bones.length;
        if (order.length != count) throw new IllegalArgumentException("Order size");
        this.order = order.clone();
        parent = new int[count]; bind = new Vector3f[count];
        enter = new int[count]; leave = new int[count];
        for (int i = 0; i < count; i++) {
            float[] b = bones[i];
            if (b == null || b.length != 4) throw new IllegalArgumentException("Bone row " + i);
            for (float f : b) if (!Float.isFinite(f)) throw new IllegalArgumentException("Non-finite bone");
            parent[i] = index(b[0], true);
            if (parent[i] == i) throw new IllegalArgumentException("Self-parent bone");
            bind[i] = new Vector3f(b[1], b[2], b[3]);
        }
        boolean[] seen = new boolean[count];
        for (int b : this.order) {
            if (b < 0 || b >= count || seen[b] || (parent[b] >= 0 && !seen[parent[b]]))
                throw new IllegalArgumentException("Order must be a parent-first permutation");
            seen[b] = true;
        }
        buildIntervals();
        this.chains = new RuntimeChain[chains.length];
        for (int i = 0; i < chains.length; i++) this.chains[i] = compile(chains[i]);
    }

    private int index(float value, boolean allowRoot) {
        int i = (int) value;
        if (!Float.isFinite(value) || value != i || i < (allowRoot ? -1 : 0) || i >= count)
            throw new IllegalArgumentException("Invalid bone index: " + value);
        return i;
    }

    private void buildIntervals() {
        int[] head = new int[count], next = new int[count], stack = new int[count], cursor = new int[count];
        Arrays.fill(head, -1);
        for (int b : order) if (parent[b] >= 0) {
            next[b] = head[parent[b]]; head[parent[b]] = b;
        }
        int time = 0;
        for (int root : order) if (parent[root] < 0) {
            int top = 0;
            stack[0] = root; cursor[0] = head[root]; enter[root] = time++;
            while (top >= 0) {
                int child = cursor[top];
                if (child < 0) leave[stack[top--]] = time;
                else {
                    cursor[top] = next[child];
                    stack[++top] = child; cursor[top] = head[child]; enter[child] = time++;
                }
            }
        }
    }

    private boolean descendant(int bone, int ancestor) {
        return enter[ancestor] <= enter[bone] && enter[bone] < leave[ancestor];
    }

    private RuntimeChain compile(Chain source) {
        if (source == null || source.links() == null || source.loops() < 0
                || !Float.isFinite(source.angle()) || source.angle() < 0)
            throw new IllegalArgumentException("Invalid chain/budget");
        if (source.controller() < 0 || source.controller() >= count || source.target() < 0 || source.target() >= count)
            throw new IllegalArgumentException("Invalid controller/target");
        RuntimeChain c = new RuntimeChain();
        c.switchKey = source.controller(); c.loops = source.loops();
        c.angle = Math.min(source.angle(), (float) Math.PI);
        c.links = new Link[source.links().length];
        int[] work = new int[count]; Arrays.fill(work, -1);
        int size = 0;
        work[source.controller()] = size++;
        if (work[source.target()] < 0) work[source.target()] = size++;
        boolean[] used = new boolean[count];
        double length = 0;
        int previous = source.target();
        for (int i = 0; i < c.links.length; i++) {
            float[] row = source.links()[i];
            if (row == null || (row.length != 1 && row.length != 7))
                throw new IllegalArgumentException("Link must have 1 or 7 floats");
            Link l = c.links[i] = new Link();
            l.bone = index(row[0], false);
            if (used[l.bone]) throw new IllegalArgumentException("Duplicate link bone");
            used[l.bone] = true;
            if (work[l.bone] < 0) work[l.bone] = size++;
            if (parent[l.bone] >= 0 && work[parent[l.bone]] < 0) work[parent[l.bone]] = size++;
            l.pose = work[l.bone];
            l.parentPose = parent[l.bone] < 0 ? -1 : work[parent[l.bone]];
            // A common ancestor rotates both endpoints equally and cannot help.
            l.eligible = l.bone != source.target() && descendant(source.target(), l.bone)
                    && !descendant(source.controller(), l.bone);
            l.limited = row.length == 7;
            if (l.limited) {
                int free = 0;
                for (int a = 0; a < 3; a++) {
                    l.min[a] = row[1 + a]; l.max[a] = row[4 + a];
                    if (!Float.isFinite(l.min[a]) || !Float.isFinite(l.max[a]) || l.min[a] > l.max[a])
                        throw new IllegalArgumentException("Invalid Euler interval");
                    if (l.min[a] != l.max[a]) { free++; l.hinge = a; }
                }
                if (free != 1) l.hinge = -1;
                if (l.hinge >= 0) {
                    int a = l.hinge;
                    l.pre.rotationXYZ(a > 0 ? l.min[0] : 0, a > 1 ? l.min[1] : 0, 0);
                    l.post.rotationXYZ(0, a < 1 ? l.min[1] : 0, a < 2 ? l.min[2] : 0);
                    l.hingeAxis.set(a == 0 ? 1 : 0, a == 1 ? 1 : 0, a == 2 ? 1 : 0);
                    l.pre.transform(l.hingeAxis);
                }
            }
            if (l.eligible) { length += bind[previous].distance(bind[l.bone]); previous = l.bone; }
        }
        c.poses = new Pose[size];
        for (int b = 0; b < count; b++) if (work[b] >= 0) c.poses[work[b]] = new Pose(b);
        c.controller = work[source.controller()]; c.target = work[source.target()];
        for (Link l : c.links) {
            int n = 0;
            for (Pose p : c.poses) if (descendant(p.bone, l.bone)) n++;
            l.affected = new int[n]; n = 0;
            for (int i = 0; i < size; i++) if (descendant(c.poses[i].bone, l.bone)) l.affected[n++] = i;
        }
        int[] owner = new int[count]; Arrays.fill(owner, -1);
        for (Link l : c.links) if (l.eligible) owner[l.bone] = l.pose;
        int n = 0;
        for (int b : order) {
            if (owner[b] < 0 && parent[b] >= 0) owner[b] = owner[parent[b]];
            if (owner[b] >= 0) n++;
        }
        c.affectedBones = new int[n]; c.owners = new int[n]; n = 0;
        for (int b : order) if (owner[b] >= 0) {
            c.affectedBones[n] = b; c.owners[n++] = owner[b];
        }
        double tolerance = Math.max(1.0e-6, length * 1.0e-5);
        c.tolerance2 = tolerance * tolerance;
        return c;
    }

    /**
     * Chains execute in supplied order; later chains see earlier results.
     * Links also keep the supplied order (normally target-parent toward root).
     * Supply a fresh animated FK pose each frame: disabling IK does not undo
     * changes already present in the input matrices from a previous call.
     * Switches are step keys, not interpolated: the last key <= seconds wins;
     * before the first key, and for missing/null/empty tracks, IK is enabled.
     * Duplicate key times therefore use the last row. Tracks must be sorted,
     * finite [seconds, 0 or 1] rows and must not change during this call.
     *
     * loops is a hard sweep budget, angle is the maximum actual rotation per
     * link visit (radians). Zero budget/angle and disabled chains do nothing.
     * If animation starts outside the limits, bounded visits first repair it;
     * a small budget may finish before reaching the legal range. A valid
     * initial rotation stays within its Euler box throughout normal solving.
     * Links not strictly above target, or also above controller, are ignored.
     * Each visit touches O(link count) cached poses, never the full skeleton.
     * After a chain, its affected descendants are updated once. A best legal
     * pose is retained, so an unsuccessful knee escape cannot worsen it.
     */
    void solve(Matrix4f[] skin, Map<Integer, float[][]> switches, float seconds) {
        if (skin == null || skin.length != count || !Float.isFinite(seconds))
            throw new IllegalArgumentException("Invalid pose/time");
        for (Matrix4f matrix : skin) if (matrix == null) throw new IllegalArgumentException("Null skin matrix");
        for (RuntimeChain c : chains) {
            if (c.loops == 0 || c.angle == 0 || c.affectedBones.length == 0 || !enabled(c, switches, seconds)) continue;
            for (Pose p : c.poses) {
                skin[p.bone].transformPosition(p.position.set(bind[p.bone]));
                skin[p.bone].getNormalizedRotation(p.rotation).normalize();
                p.delta.identity(); p.shift.zero();
            }
            boolean haveBest = limitsValid(c);
            double bestError = haveBest ? error(c) : Double.POSITIVE_INFINITY;
            if (haveBest) save(c);
            int seed = -1;
            for (int sweep = 0; sweep < c.loops; sweep++) {
                if (haveBest && bestError <= c.tolerance2) break;
                double before = error(c);
                boolean moved = false;
                for (int i = 0; i < c.links.length; i++) {
                    Link l = c.links[i];
                    if (l.eligible) moved |= visit(c, l, i == seed);
                }
                double after = error(c);
                boolean legal = limitsValid(c);
                if (legal && (!haveBest || after < bestError)) {
                    bestError = after; haveBest = true; save(c);
                }
                // Escape the straight-knee stationary point only if another
                // sweep remains. Best-pose rollback rejects harmful attempts.
                seed = -1;
                if (legal && after > c.tolerance2 && before - after <= Math.max(1.0e-16, before * 1.0e-7))
                    seed = bendSeed(c);
                if (!moved && seed < 0) break;
            }
            if (haveBest) for (Pose p : c.poses) p.restore();
            // Each owner includes ALL rotations of its ancestors and itself.
            // Applying it to the original skin also preserves intervening
            // animated translations and every non-IK branch's local pose.
            int lastOwner = -1;
            for (int i = 0; i < c.affectedBones.length; i++) {
                int owner = c.owners[i];
                Pose p = c.poses[owner];
                if (isIdentity(p)) continue;
                if (owner != lastOwner) {
                    correction.rotation(p.delta).setTranslation(p.shift);
                    lastOwner = owner;
                }
                correction.mul(skin[c.affectedBones[i]], skin[c.affectedBones[i]]);
            }
        }
    }

    private static boolean enabled(RuntimeChain c, Map<Integer, float[][]> switches, float seconds) {
        float[][] keys = switches == null ? null : switches.get(c.switchKey);
        if (keys == null || keys.length == 0) return true;
        int low = 0, high = keys.length;
        while (low < high) {
            int mid = (low + high) >>> 1;
            float[] key = keys[mid];
            if (key == null || key.length != 2 || !Float.isFinite(key[0]))
                throw new IllegalArgumentException("Invalid IK switch key");
            if (key[0] <= seconds) low = mid + 1; else high = mid;
        }
        if (low == 0) return true;
        float state = keys[low - 1][1];
        if (state != 0 && state != 1) throw new IllegalArgumentException("IK switch must be 0 or 1");
        return state == 1;
    }

    private Quaternionf localRotation(RuntimeChain c, Link l, Quaternionf out) {
        if (l.parentPose < 0) return out.set(c.poses[l.pose].rotation);
        return out.set(c.poses[l.parentPose].rotation).conjugate().mul(c.poses[l.pose].rotation).normalize();
    }

    private boolean visit(RuntimeChain c, Link l, boolean seed) {
        Pose joint = c.poses[l.pose];
        localRotation(c, l, local);
        if (l.limited) {
            project(local, l, midpoint(l, 0), midpoint(l, 1), midpoint(l, 2), projected, currentAngles);
            if (rotationDistance2(local, projected) > LIMIT_EPS2) {
                // Repair first: hard limits and an arbitrarily small angular
                // budget cannot both be satisfied in one visit from outside.
                candidate.set(projected);
                cap(local, candidate, c.angle);
                return applyLocal(c, l, candidate);
            }
        }
        from.set(c.poses[c.target].position).sub(joint.position);
        to.set(c.poses[c.controller].position).sub(joint.position);
        double f2 = norm2(from), t2 = norm2(to);
        if (f2 <= VECTOR_EPS2 || t2 <= VECTOR_EPS2) return false;

        if (l.hinge >= 0) {
            axis.set(l.hingeAxis);
            if (l.parentPose >= 0) c.poses[l.parentPose].rotation.transform(axis);
            double af = dot(axis, from), at = dot(axis, to);
            double cross = axis.x * ((double) from.y * to.z - (double) from.z * to.y)
                    + axis.y * ((double) from.z * to.x - (double) from.x * to.z)
                    + axis.z * ((double) from.x * to.y - (double) from.y * to.x);
            double cosine = dot(from, to) - af * at;
            double projectedF2 = Math.max(0, f2 - af * af), projectedT2 = Math.max(0, t2 - at * at);
            double a = component(currentAngles, l.hinge), desired = a;
            if (projectedF2 > VECTOR_EPS2 && projectedT2 > VECTOR_EPS2)
                desired = periodicClamp(a + Math.atan2(cross, cosine), l.min[l.hinge], l.max[l.hinge], a);
            if (seed && Math.abs(desired - a) < 1.0e-6) {
                double positive = l.max[l.hinge] - a, negative = a - l.min[l.hinge];
                desired = a + (positive > negative ? 1 : -1) * Math.min(0.05, c.angle);
                desired = clamp(desired, l.min[l.hinge], l.max[l.hinge]);
            }
            desired = a + clamp(desired - a, -c.angle, c.angle);
            nextAngles.set(currentAngles); setComponent(nextAngles, l.hinge, (float) desired);
            candidate.rotationXYZ(nextAngles.x, nextAngles.y, nextAngles.z);
        } else {
            double inverse = 1.0 / Math.sqrt(f2 * t2);
            double cosine = clamp(dot(from, to) * inverse, -1, 1);
            axis.set((float) (((double) from.y * to.z - (double) from.z * to.y) * inverse),
                    (float) (((double) from.z * to.x - (double) from.x * to.z) * inverse),
                    (float) (((double) from.x * to.y - (double) from.y * to.x) * inverse));
            double sine = Math.sqrt(norm2(axis));
            if (sine <= 1.0e-10) {
                if (cosine >= 0) return false;
                if (l.limited) return antiparallelLimited(c, l);
                // Deterministic perpendicular in the link's local frame.
                // Unlike an arbitrary world axis this follows a rotated model.
                temporary.set(joint.rotation).conjugate().transform(from);
                perpendicular(from, axis);
                joint.rotation.transform(axis);
            } else axis.mul((float) (1.0 / sine));
            double angle = Math.min(c.angle, Math.atan2(sine, cosine));
            axisAngle(axis, angle, step);
            candidate.set(step).mul(joint.rotation);
            if (l.parentPose >= 0) {
                temporary.set(c.poses[l.parentPose].rotation).conjugate().mul(candidate);
                candidate.set(temporary);
            }
            candidate.normalize();
            if (l.limited) {
                project(candidate, l, currentAngles.x, currentAngles.y, currentAngles.z, projected, nextAngles);
                candidate.set(projected);
                if (rotationAngle(local, candidate) > c.angle) {
                    // Euler interpolation stays in the box. The sum of the
                    // component increments bounds the actual rotation angle.
                    double dx = (double) nextAngles.x - currentAngles.x;
                    double dy = (double) nextAngles.y - currentAngles.y;
                    double dz = (double) nextAngles.z - currentAngles.z;
                    double sum = Math.abs(dx) + Math.abs(dy) + Math.abs(dz);
                    double fraction = sum == 0 ? 0 : Math.min(1, c.angle / sum);
                    candidate.rotationXYZ((float) (currentAngles.x + dx * fraction),
                            (float) (currentAngles.y + dy * fraction), (float) (currentAngles.z + dz * fraction));
                }
            }
        }
        return applyLocal(c, l, candidate);
    }

    private boolean antiparallelLimited(RuntimeChain c, Link l) {
        // A generic perpendicular can point along a locked Euler axis. At
        // 180 degrees choose a permitted coordinate motion by its actual
        // ability to move the endpoint, including the rotated parent frame.
        double best = 0, increment = 0;
        int selected = -1;
        double sx = Math.sin(currentAngles.x), cx = Math.cos(currentAngles.x);
        double sy = Math.sin(currentAngles.y), cy = Math.cos(currentAngles.y);
        for (int a = 0; a < 3; a++) {
            double value = component(currentAngles, a);
            double positive = l.max[a] - value, negative = value - l.min[a];
            double change = positive >= negative ? Math.min(c.angle, positive) : -Math.min(c.angle, negative);
            if (a == 0) axis.set(1, 0, 0);
            else if (a == 1) axis.set(0, (float) cx, (float) sx);
            else axis.set((float) sy, (float) (-sx * cy), (float) (cx * cy));
            if (l.parentPose >= 0) c.poses[l.parentPose].rotation.transform(axis);
            axis.normalize();
            double axial = dot(axis, from);
            double sineHalf = Math.sin(change * 0.5);
            double score = Math.max(0, norm2(from) - axial * axial) * sineHalf * sineHalf;
            if (score > best) { best = score; increment = change; selected = a; }
        }
        if (selected < 0) return false;
        nextAngles.set(currentAngles);
        setComponent(nextAngles, selected, (float) (component(currentAngles, selected) + increment));
        candidate.rotationXYZ(nextAngles.x, nextAngles.y, nextAngles.z);
        return applyLocal(c, l, candidate);
    }

    private boolean applyLocal(RuntimeChain c, Link l, Quaternionf desired) {
        if (rotationDistance2(local, desired) <= ROT_EPS2) return false;
        Pose joint = c.poses[l.pose];
        if (l.parentPose < 0) step.set(desired);
        else step.set(c.poses[l.parentPose].rotation).mul(desired);
        temporary.set(joint.rotation).conjugate();
        step.mul(temporary).normalize();
        // Translation of the world-space rotation about the current pivot.
        translation.set(joint.position); step.transform(translation);
        translation.negate().add(joint.position);
        float px = joint.position.x, py = joint.position.y, pz = joint.position.z;
        for (int index : l.affected) {
            Pose p = c.poses[index];
            p.position.sub(px, py, pz);
            step.transform(p.position); p.position.add(px, py, pz);
            p.rotation.premul(step).normalize();
            step.transform(p.shift); p.shift.add(translation);
            p.delta.premul(step).normalize();
        }
        return true;
    }

    private int bendSeed(RuntimeChain c) {
        for (int i = 0; i < c.links.length; i++) {
            Link knee = c.links[i];
            if (!knee.eligible || knee.hinge < 0) continue;
            for (Link upper : c.links) {
                if (!upper.eligible || upper.bone == knee.bone || !descendant(knee.bone, upper.bone)) continue;
                Vector3f root = c.poses[upper.pose].position;
                // Only folding (not an unreachable outward extension) benefits.
                if (distance2(root, c.poses[c.controller].position) + c.tolerance2
                        < distance2(root, c.poses[c.target].position)) return i;
            }
        }
        return -1;
    }

    private boolean limitsValid(RuntimeChain c) {
        for (Link l : c.links) if (l.eligible && l.limited) {
            localRotation(c, l, local);
            project(local, l, midpoint(l, 0), midpoint(l, 1), midpoint(l, 2), projected, currentAngles);
            if (rotationDistance2(local, projected) > LIMIT_EPS2) return false;
        }
        return true;
    }

    private void project(Quaternionf q, Link l, double rx, double ry, double rz, Quaternionf out, Vector3f angles) {
        if (l.hinge >= 0) {
            temporary.set(l.pre).conjugate().mul(q);
            projectionTrial.set(l.post).conjugate(); temporary.mul(projectionTrial);
            double v = l.hinge == 0 ? temporary.x : l.hinge == 1 ? temporary.y : temporary.z;
            double reference = l.hinge == 0 ? rx : l.hinge == 1 ? ry : rz;
            double a = periodicClamp(2 * Math.atan2(v, temporary.w), l.min[l.hinge], l.max[l.hinge], reference);
            angles.set(l.min[0], l.min[1], l.min[2]); setComponent(angles, l.hinge, (float) a);
            out.rotationXYZ(angles.x, angles.y, angles.z).normalize();
            return;
        }
        double scale = 2 / quaternionDot(q, q);
        double sy = clamp(scale * ((double) q.x * q.z + (double) q.y * q.w), -1, 1);
        double r00 = 1 - scale * ((double) q.y * q.y + (double) q.z * q.z);
        double r01 = scale * ((double) q.x * q.y - (double) q.z * q.w);
        // atan2 avoids asin's loss of precision near +/- pi/2.
        double y = Math.atan2(sy, Math.hypot(r00, r01));
        double x = Math.atan2(scale * ((double) q.x * q.w - (double) q.y * q.z),
                1 - scale * ((double) q.x * q.x + (double) q.y * q.y));
        double z = Math.atan2(-r01, r00);
        bestScore = Double.NEGATIVE_INFINITY; bestReferenceDistance = Double.POSITIVE_INFINITY;
        projectionCandidate(q, l, x, y, z, rx, ry, rz);
        projectionCandidate(q, l, x + Math.PI, Math.PI - y, z + Math.PI, rx, ry, rz);
        if (1 - Math.abs(sy) < 1.0e-6) {
            // At gimbal lock x + sign(y)*z is determined, not x and z
            // separately. Try the reference and each boundary of that line.
            double sign = sy >= 0 ? 1 : -1;
            double coupled = Math.atan2(sign * scale * ((double) q.x * q.y + (double) q.z * q.w),
                    1 - scale * ((double) q.x * q.x + (double) q.z * q.z));
            projectionCandidate(q, l, rx, y, sign * (coupled - rx), rx, ry, rz);
            projectionCandidate(q, l, coupled - sign * rz, y, rz, rx, ry, rz);
            projectionCandidate(q, l, l.min[0], y, sign * (coupled - l.min[0]), rx, ry, rz);
            projectionCandidate(q, l, l.max[0], y, sign * (coupled - l.max[0]), rx, ry, rz);
            projectionCandidate(q, l, coupled - sign * l.min[2], y, l.min[2], rx, ry, rz);
            projectionCandidate(q, l, coupled - sign * l.max[2], y, l.max[2], rx, ry, rz);
        }
        angles.set((float) bestX, (float) bestY, (float) bestZ);
        out.rotationXYZ(angles.x, angles.y, angles.z).normalize();
    }

    private void projectionCandidate(Quaternionf q, Link l, double x, double y, double z, double rx, double ry, double rz) {
        x = periodicClamp(x, l.min[0], l.max[0], rx);
        y = periodicClamp(y, l.min[1], l.max[1], ry);
        z = periodicClamp(z, l.min[2], l.max[2], rz);
        projectionTrial.rotationXYZ((float) x, (float) y, (float) z).normalize();
        double score = -rotationDistance2(q, projectionTrial);
        double referenceDistance = square(x - rx) + square(y - ry) + square(z - rz);
        if (score > bestScore + 1.0e-14 || (Math.abs(score - bestScore) <= 1.0e-14 && referenceDistance < bestReferenceDistance)) {
            bestScore = score; bestReferenceDistance = referenceDistance;
            bestX = x; bestY = y; bestZ = z;
        }
    }

    private static double periodicClamp(double value, double min, double max, double reference) {
        double first = Math.ceil((min - value) / TAU), last = Math.floor((max - value) / TAU);
        if (first <= last) return clamp(value + TAU * clamp(Math.rint((reference - value) / TAU), first, last), min, max);
        double lowDistance = Math.abs(Math.IEEEremainder(min - value, TAU));
        double highDistance = Math.abs(Math.IEEEremainder(max - value, TAU));
        if (Math.abs(lowDistance - highDistance) < 1.0e-12)
            return Math.abs(min - reference) <= Math.abs(max - reference) ? min : max;
        return lowDistance < highDistance ? min : max;
    }

    private static void cap(Quaternionf start, Quaternionf end, double maxAngle) {
        double angle = rotationAngle(start, end);
        if (angle > maxAngle) {
            // Slerp explicitly: some library slerp implementations switch to
            // nlerp early, which need not respect a very small angular cap.
            double sign = quaternionDot(start, end) < 0 ? -1 : 1;
            double half = angle * 0.5, fraction = maxAngle / angle;
            double denominator = Math.sin(half);
            double a = Math.sin((1 - fraction) * half) / denominator;
            double b = sign * Math.sin(fraction * half) / denominator;
            end.set((float) (a * start.x + b * end.x), (float) (a * start.y + b * end.y),
                    (float) (a * start.z + b * end.z), (float) (a * start.w + b * end.w)).normalize();
        }
    }

    private static void axisAngle(Vector3f axis, double angle, Quaternionf out) {
        double sine = Math.sin(angle * 0.5);
        out.set((float) (axis.x * sine), (float) (axis.y * sine), (float) (axis.z * sine), (float) Math.cos(angle * 0.5)).normalize();
    }

    private static void perpendicular(Vector3f v, Vector3f out) {
        float x = Math.abs(v.x), y = Math.abs(v.y), z = Math.abs(v.z);
        if (x <= y && x <= z) out.set(0, v.z, -v.y);
        else if (y <= z) out.set(-v.z, 0, v.x);
        else out.set(v.y, -v.x, 0);
        out.normalize();
    }

    private static boolean isIdentity(Pose p) {
        return p.delta.x == 0 && p.delta.y == 0 && p.delta.z == 0
                && p.shift.x == 0 && p.shift.y == 0 && p.shift.z == 0;
    }
    private static void save(RuntimeChain c) { for (Pose p : c.poses) p.save(); }
    private static double error(RuntimeChain c) { return distance2(c.poses[c.target].position, c.poses[c.controller].position); }
    private static double midpoint(Link l, int a) { return ((double) l.min[a] + l.max[a]) * 0.5; }
    private static double square(double x) { return x * x; }
    private static double clamp(double x, double min, double max) { return Math.max(min, Math.min(max, x)); }
    private static double dot(Vector3f a, Vector3f b) { return (double) a.x * b.x + (double) a.y * b.y + (double) a.z * b.z; }
    private static double norm2(Vector3f v) { return dot(v, v); }
    private static double distance2(Vector3f a, Vector3f b) { return square((double) a.x - b.x) + square((double) a.y - b.y) + square((double) a.z - b.z); }
    private static double quaternionDot(Quaternionf a, Quaternionf b) { return (double) a.x * b.x + (double) a.y * b.y + (double) a.z * b.z + (double) a.w * b.w; }
    private static double rotationDistance2(Quaternionf a, Quaternionf b) {
        double sign = quaternionDot(a, b) >= 0 ? 1 : -1;
        return square(a.x - sign * b.x) + square(a.y - sign * b.y) + square(a.z - sign * b.z) + square(a.w - sign * b.w);
    }
    private static double rotationAngle(Quaternionf a, Quaternionf b) {
        return 4 * Math.asin(Math.min(1, 0.5 * Math.sqrt(rotationDistance2(a, b))));
    }
    private static float component(Vector3f v, int a) { return a == 0 ? v.x : a == 1 ? v.y : v.z; }
    private static void setComponent(Vector3f v, int a, float value) {
        if (a == 0) v.x = value; else if (a == 1) v.y = value; else v.z = value;
    }
}
