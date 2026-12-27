package factory.mod_@ID@;

final class FactoryMotion {
    static float angle(float[][] keys, float t, int axis) {
        return (float)Math.toRadians(sample(keys,t,axis));
    }
    static float sample(float[][] keys,float t,int axis) {
        float[] a=keys[0];
        for (float[] b : keys) {
            if (t <= b[0]) {
                float f = a==b ? 0 : (t-a[0])/(b[0]-a[0]);
                return a[axis]+(b[axis]-a[axis])*f;
            }
            a=b;
        }
        return a[axis];
    }
}
