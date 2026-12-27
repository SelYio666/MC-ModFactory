package factory.mod_sunmint;

import java.util.HashMap;
import java.util.Map;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** Small integration checks; run main after replacing sunmint in both files. */
final class IkCheck {
    private static final float EPS = 4.0e-4f;

    public static void main(String[] args) {
        basicAndDescendants();
        antiparallelAndStepBudget();
        hingeAndStraightKnee();
        hingeWithFixedAngles();
        eulerLimitsAndRepair();
        switchesAndBudgets();
        nonIndexHierarchyAndAnimatedLocals();
        sequentialChains();
        emptyAndInvalidInput();
        System.out.println("IkCheck: all checks passed");
    }

    private static FactoryIk.Chain chain(int controller, int target, int loops, float angle, float[]... links) {
        return new FactoryIk.Chain(controller, target, loops, angle, links);
    }

    private static Matrix4f[] identity(int count) {
        Matrix4f[] skin = new Matrix4f[count];
        for (int i = 0; i < count; i++) skin[i] = new Matrix4f();
        return skin;
    }

    private static Vector3f pivot(Matrix4f[] skin, float[][] bones, int bone) {
        return skin[bone].transformPosition(new Vector3f(bones[bone][1], bones[bone][2], bones[bone][3]));
    }

    private static void aligned(Matrix4f[] skin, float[][] bones, int target, int controller, float epsilon) {
        near(pivot(skin, bones, target), pivot(skin, bones, controller), epsilon, "Target/controller alignment");
    }

    private static void basicAndDescendants() {
        float[][] b = {
                {-1, 0, 0, 0}, {0, 1, 0, 0}, {-1, 0, 1, 0},
                {0, 0, 0, 1}, {1, 2, 0, 0}, {-1, 7, 8, 9}
        };
        Matrix4f[] s = identity(b.length);
        new FactoryIk(b, new int[]{0, 1, 2, 3, 4, 5},
                new FactoryIk.Chain[]{chain(2, 1, 12, 0.3f, new float[]{0})}).solve(s, null, 0);
        aligned(s, b, 1, 2, EPS);
        near(pivot(s, b, 4), new Vector3f(0, 2, 0), EPS, "Target descendant");
        near(pivot(s, b, 3), new Vector3f(0, 0, 1), EPS, "Sibling pivot");
        matrixNear(s[3], s[0], EPS, "Sibling orientation follows parent");
        matrixNear(s[5], new Matrix4f(), 0, "Unrelated bone untouched");
    }

    private static void antiparallelAndStepBudget() {
        float[][] b = {{-1, 0, 0, 0}, {0, 1, 0, 0}, {-1, -1, 0, 0}};
        int[] order = {0, 1, 2};
        Matrix4f[] s = identity(3);
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 1, 0.1f, new float[]{0})}).solve(s, null, 0);
        check(Math.abs(rotationAngle(s[0]) - 0.1) < 2.0e-5, "Actual single-step cap");
        s = identity(3);
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 40, 0.1f, new float[]{0})}).solve(s, null, 0);
        aligned(s, b, 1, 2, EPS);

        // A generic perpendicular would select Z, which is locked here.
        b[2][2] = 0;
        s = identity(3);
        float[] limited = {0, -0.1f, -3.2f, 0, 0.1f, 3.2f, 0};
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 80, 0.1f, limited)}).solve(s, null, 0);
        aligned(s, b, 1, 2, EPS);

        // Near-antiparallel is not allowed to collapse into a zero cross axis.
        b[2][2] = 1.0e-7f;
        s = identity(3);
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 40, 0.1f, new float[]{0})}).solve(s, null, 0);
        aligned(s, b, 1, 2, EPS);
    }

    private static void hingeAndStraightKnee() {
        float[][] b = {{-1, 0, 0, 0}, {0, 0, -1, 0}, {1, 0, -2, 0}, {-1, 0, -1.5f, 0}};
        float[] knee = {1, -2.6f, 0, 0, 0, 0, 0};
        Matrix4f[] s = identity(4);
        new FactoryIk(b, new int[]{0, 1, 2, 3}, new FactoryIk.Chain[]{
                chain(3, 2, 240, 0.2f, knee, new float[]{0})
        }).solve(s, null, 0);
        aligned(s, b, 2, 3, 1.0e-3f);
        Quaternionf q = relativeRotation(s[0], s[1]);
        Vector3f e = q.getEulerAnglesXYZ(new Vector3f());
        check(e.x >= -2.6001f && e.x < -0.1f, "Knee bends toward its allowed sign");
        check(Math.abs(q.y) < EPS && Math.abs(q.z) < EPS, "Knee is a pure local X hinge");
        near(pivot(s, b, 0), new Vector3f(), EPS, "Hip pivot fixed");
        check(Math.abs(pivot(s, b, 0).distance(pivot(s, b, 1)) - 1) < EPS, "Upper leg length");
        check(Math.abs(pivot(s, b, 1).distance(pivot(s, b, 2)) - 1) < EPS, "Lower leg length");

        // A positive-range knee works without hard-coded MMD/game-axis signs.
        knee = new float[]{1, 0, 0, 0, 2.6f, 0, 0};
        s = identity(4);
        new FactoryIk(b, new int[]{0, 1, 2, 3}, new FactoryIk.Chain[]{
                chain(3, 2, 240, 0.2f, knee, new float[]{0})
        }).solve(s, null, 0);
        aligned(s, b, 2, 3, 1.0e-3f);
        check(relativeRotation(s[0], s[1]).getEulerAnglesXYZ(new Vector3f()).x > 0.1f, "Positive hinge sign");
    }

    private static void eulerLimitsAndRepair() {
        float[][] b = {{-1, 0, 0, 0}, {0, 1, 0, 0}, {-1, 0, 1, 0}};
        int[] order = {0, 1, 2};
        // Unreachable goal: converge to the legal Z endpoint.
        Matrix4f[] s = identity(3);
        float[] box = {0, -0.1f, -0.1f, -0.25f, 0.1f, 0.1f, 0.25f};
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 50, 0.1f, box)}).solve(s, null, 0);
        Vector3f e = s[0].getNormalizedRotation(new Quaternionf()).getEulerAnglesXYZ(new Vector3f());
        check(Math.abs(e.x) <= 0.1001f && Math.abs(e.y) <= 0.1001f && Math.abs(e.z) <= 0.2501f, "Three-axis Euler box");
        check(Math.abs(e.z - 0.25f) < EPS, "Unreachable goal stops at bound");

        // Animation outside the limits is repaired within the same step cap.
        s = identity(3); s[0].rotationZ(1); s[1].set(s[0]);
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 1, 0.1f, box)}).solve(s, null, 0);
        e = s[0].getNormalizedRotation(new Quaternionf()).getEulerAnglesXYZ(new Vector3f());
        check(Math.abs(e.z - 0.9f) < EPS, "Bounded out-of-range repair");

        // Equivalent Euler branch with y > pi/2 must not be clamped to the
        // principal decomposition on an already legal, aligned pose.
        float x = 0.2f, y = 2.0f, z = -0.3f;
        s = identity(3); s[0].rotationXYZ(x, y, z); s[1].set(s[0]);
        Vector3f goal = pivot(s, b, 1);
        s[2].translation(goal.x, goal.y - 1, goal.z);
        Matrix4f before = new Matrix4f(s[0]);
        float[] branch = {0, 0.1f, 1.8f, -0.4f, 0.3f, 2.2f, -0.2f};
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 20, 0.2f, branch)}).solve(s, null, 0);
        matrixNear(s[0], before, EPS, "Equivalent Euler branch preserved");

        // Exact XYZ gimbal lock, with x/z constrained to a valid coupled pair.
        s = identity(3); s[0].rotationXYZ(0.4f, (float) (Math.PI / 2), -0.2f); s[1].set(s[0]);
        goal = pivot(s, b, 1); s[2].translation(goal.x, goal.y - 1, goal.z);
        before.set(s[0]);
        float[] gimbal = {0, 0.3f, (float) (Math.PI / 2), -0.3f, 0.5f, (float) (Math.PI / 2), -0.1f};
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 1, 20, 0.2f, gimbal)}).solve(s, null, 0);
        matrixNear(s[0], before, EPS, "Gimbal-lock coupled angles");
    }

    private static void hingeWithFixedAngles() {
        float[][] b = {{-1, 0, 0, 0}, {0, 1, 0, 0}, {-1, 0, 0, 0}};
        Matrix4f[] s = identity(3);
        s[0].rotationXYZ(0.4f, 0, -0.3f); s[1].set(s[0]);
        Vector3f goal = new Quaternionf().rotationXYZ(0.4f, 0.7f, -0.3f).transform(new Vector3f(1, 0, 0));
        s[2].translation(goal);
        float[] hinge = {0, 0.4f, -1, -0.3f, 0.4f, 1, -0.3f};
        new FactoryIk(b, new int[]{0, 1, 2}, new FactoryIk.Chain[]{chain(2, 1, 30, 0.1f, hinge)}).solve(s, null, 0);
        aligned(s, b, 1, 2, EPS);
        Vector3f e = s[0].getNormalizedRotation(new Quaternionf()).getEulerAnglesXYZ(new Vector3f());
        near(e, new Vector3f(0.4f, 0.7f, -0.3f), EPS, "Hinge with nonzero fixed X/Z");
    }

    private static void switchesAndBudgets() {
        float[][] b = {{-1, 0, 0, 0}, {0, 1, 0, 0}, {-1, 0, 1, 0}};
        FactoryIk ik = new FactoryIk(b, new int[]{0, 1, 2},
                new FactoryIk.Chain[]{chain(2, 1, 20, 0.2f, new float[]{0})});
        Map<Integer, float[][]> switches = new HashMap<>();
        switches.put(2, new float[][]{{1, 0}, {2, 0}, {2, 1}, {3, 0}});
        Matrix4f[] s = identity(3); ik.solve(s, switches, 0.5f); aligned(s, b, 1, 2, EPS);
        s = identity(3); ik.solve(s, switches, 1); matrixNear(s[0], new Matrix4f(), 0, "Switch off at key");
        s = identity(3); ik.solve(s, switches, 1.9f); matrixNear(s[0], new Matrix4f(), 0, "Step keys do not interpolate");
        s = identity(3); ik.solve(s, switches, 2); aligned(s, b, 1, 2, EPS);
        s = identity(3); ik.solve(s, switches, 9); matrixNear(s[0], new Matrix4f(), 0, "Last key persists");
        s = identity(3); ik.solve(s, switches, 0); aligned(s, b, 1, 2, EPS); // Rewind.
        switches.clear();
        s = identity(3); ik.solve(s, switches, 9); aligned(s, b, 1, 2, EPS);
        for (FactoryIk.Chain c : new FactoryIk.Chain[]{chain(2, 1, 0, 1, new float[]{0}), chain(2, 1, 10, 0, new float[]{0})}) {
            s = identity(3);
            new FactoryIk(b, new int[]{0, 1, 2}, new FactoryIk.Chain[]{c}).solve(s, null, 0);
            matrixNear(s[0], new Matrix4f(), 0, "Zero budget/angle");
        }
    }

    private static void nonIndexHierarchyAndAnimatedLocals() {
        // Indices are deliberately unrelated to topological order. Bone 1 is
        // between link 3 and target 0, and carries animated translation.
        float[][] b = {{1, 3, 0, 0}, {3, 2, 0, 0}, {-1, 0, 3.25f, 0}, {-1, 0, 0, 0}, {1, 2, 1, 0}};
        int[] order = {3, 1, 0, 4, 2};
        Matrix4f global = new Matrix4f().translation(5, -3, 2).rotateY(0.7f).rotateX(-0.4f);
        Matrix4f[] s = identity(5);
        for (Matrix4f m : s) m.set(global);
        s[1].translate(0.25f, 0, 0); s[0].set(s[1]); s[4].set(s[1]);
        Matrix4f localBefore = new Matrix4f(s[3]).invert().mul(s[1]);
        Matrix4f childBefore = new Matrix4f(s[1]).invert().mul(s[4]);
        Matrix4f controllerBefore = new Matrix4f(s[2]);
        new FactoryIk(b, order, new FactoryIk.Chain[]{chain(2, 0, 50, 0.1f, new float[]{3})}).solve(s, null, 0);
        aligned(s, b, 0, 2, EPS);
        matrixNear(new Matrix4f(s[3]).invert().mul(s[1]), localBefore, EPS, "Intervening animated local transform");
        matrixNear(new Matrix4f(s[1]).invert().mul(s[4]), childBefore, EPS, "Branch local transform");
        matrixNear(s[2], controllerBefore, 0, "Controller stays fixed");
    }

    private static void sequentialChains() {
        float[][] b = {{-1, 0, 0, 0}, {0, 1, 0, 0}, {-1, 0, 1, 0}, {-1, -1, 0, 0}};
        Matrix4f[] s = identity(4);
        new FactoryIk(b, new int[]{0, 1, 2, 3}, new FactoryIk.Chain[]{
                chain(2, 1, 20, 0.2f, new float[]{0}), chain(3, 1, 20, 0.2f, new float[]{0})
        }).solve(s, null, 0);
        aligned(s, b, 1, 3, EPS);
        // A controller in the link's own subtree must not chase itself.
        b[2] = new float[]{0, 0, 1, 0}; s = identity(4);
        new FactoryIk(b, new int[]{0, 1, 2, 3}, new FactoryIk.Chain[]{chain(2, 1, 20, 0.2f, new float[]{0})}).solve(s, null, 0);
        matrixNear(s[0], new Matrix4f(), 0, "Common ancestor ignored");
    }

    private static void emptyAndInvalidInput() {
        new FactoryIk(new float[0][], new int[0], new FactoryIk.Chain[0]).solve(new Matrix4f[0], null, 0);
        boolean rejected = false;
        try {
            new FactoryIk(new float[][]{{-1, 0, 0, 0}, {0, 1, 0, 0}}, new int[]{1, 0}, new FactoryIk.Chain[0]);
        } catch (IllegalArgumentException expected) { rejected = true; }
        check(rejected, "Parent-first order validation");
    }

    private static Quaternionf relativeRotation(Matrix4f parent, Matrix4f child) {
        Quaternionf p = parent.getNormalizedRotation(new Quaternionf()).normalize();
        Quaternionf c = child.getNormalizedRotation(new Quaternionf()).normalize();
        return p.conjugate().mul(c).normalize();
    }

    private static double rotationAngle(Matrix4f matrix) {
        Quaternionf q = matrix.getNormalizedRotation(new Quaternionf()).normalize();
        return 2 * Math.atan2(Math.sqrt((double) q.x * q.x + (double) q.y * q.y + (double) q.z * q.z), Math.abs(q.w));
    }

    private static void near(Vector3f actual, Vector3f expected, float epsilon, String label) {
        check(actual.isFinite() && actual.distance(expected) <= epsilon, label + ": " + actual + " vs " + expected);
    }

    private static void matrixNear(Matrix4f actual, Matrix4f expected, float epsilon, String label) {
        float[] a = actual.get(new float[16]), e = expected.get(new float[16]);
        for (int i = 0; i < 16; i++)
            check(Float.isFinite(a[i]) && Math.abs(a[i] - e[i]) <= epsilon, label + " at matrix element " + i);
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message); // Does not require -ea.
    }
}
