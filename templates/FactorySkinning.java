package factory.mod_@ID@;

import org.joml.Matrix4f;
import org.joml.Quaternionf;

final class FactorySkinning {
    private static final float EPS = 1.0e-8f;
    private static final float LEN2_EPS = 1.0e-20f;

    private float[] boneQx = new float[0];
    private float[] boneQy = new float[0];
    private float[] boneQz = new float[0];
    private float[] boneQw = new float[0];
    private Matrix4f[] preparedSkin;
    private int preparedLength = -1;

    private final Quaternionf rotation = new Quaternionf();

    void update(Matrix4f[] skin) {
        if (skin == null) {
            preparedSkin = null;
            preparedLength = -1;
            return;
        }
        int n = skin.length;
        if (boneQx.length < n) {
            int cap = Math.max(n, 4);
            boneQx = new float[cap];
            boneQy = new float[cap];
            boneQz = new float[cap];
            boneQw = new float[cap];
        }
        for (int i = 0; i < n; i++) {
            Matrix4f m = skin[i];
            m.getNormalizedRotation(rotation).normalize();
            boneQx[i]=rotation.x;
            boneQy[i]=rotation.y;
            boneQz[i]=rotation.z;
            boneQw[i]=rotation.w;
        }
        preparedSkin = skin;
        preparedLength = n;
    }

    void apply(float[] v, float[] extra, Matrix4f[] skin, float[] out, int off) {
        if (skin == null) {
            writeIdentity(v, out, off);
            return;
        }
        if (skin != preparedSkin || preparedLength != skin.length) {
            update(skin);
        }
        if (extra != null && extra.length > 0) {
            float mode = extra[0];
            if (mode == 4f) {
                applyQdef(v, skin, out, off);
                return;
            }
            if (mode == 3f && extra.length == 10) {
                applySdef(v, extra, skin, out, off);
                return;
            }
        }
        applyLinear(v, skin, out, off);
    }

    private static void applyLinear(float[] v, Matrix4f[] skin, float[] out, int off) {
        float vx = v[0], vy = v[1], vz = v[2];
        float nx = v[3], ny = v[4], nz = v[5];
        float px = 0f, py = 0f, pz = 0f;
        float onx = 0f, ony = 0f, onz = 0f;
        float total = 0f;

        for (int s = 0; s < 4; s++) {
            int base = 8 + (s << 1);
            float weight = v[base + 1];
            if (!(weight > 0f) || !Float.isFinite(weight)) {
                continue;
            }
            float boneValue = v[base];
            if (!Float.isFinite(boneValue)) {
                continue;
            }
            int bone = (int) boneValue;
            if (bone < 0 || bone >= skin.length) {
                continue;
            }
            Matrix4f m = skin[bone];
            if (m == null) {
                continue;
            }
            px += weight * (m.m00() * vx + m.m10() * vy + m.m20() * vz + m.m30());
            py += weight * (m.m01() * vx + m.m11() * vy + m.m21() * vz + m.m31());
            pz += weight * (m.m02() * vx + m.m12() * vy + m.m22() * vz + m.m32());

            onx += weight * (m.m00() * nx + m.m10() * ny + m.m20() * nz);
            ony += weight * (m.m01() * nx + m.m11() * ny + m.m21() * nz);
            onz += weight * (m.m02() * nx + m.m12() * ny + m.m22() * nz);
            total += weight;
        }

        if (!(total > EPS)) {
            writeIdentity(v, out, off);
            return;
        }
        out[off] = px;
        out[off + 1] = py;
        out[off + 2] = pz;
        writeNormalized(onx, ony, onz, out, off);
    }

    private void applyQdef(float[] v, Matrix4f[] skin, float[] out, int off) {
        float vx = v[0], vy = v[1], vz = v[2];
        float nx = v[3], ny = v[4], nz = v[5];

        float arx = 0f, ary = 0f, arz = 0f, arw = 0f;
        float adx = 0f, ady = 0f, adz = 0f, adw = 0f;
        float rfx = 0f, rfy = 0f, rfz = 0f, rfw = 0f;
        boolean haveRef = false;

        for (int s = 0; s < 4; s++) {
            int base = 8 + (s << 1);
            float weight = v[base + 1];
            if (!(weight > 0f) || !Float.isFinite(weight)) {
                continue;
            }
            float boneValue = v[base];
            if (!Float.isFinite(boneValue)) {
                continue;
            }
            int bone = (int) boneValue;
            if (bone < 0 || bone >= skin.length || bone >= boneQx.length) {
                continue;
            }
            Matrix4f m = skin[bone];
            if (m == null) {
                continue;
            }

            float qx = boneQx[bone];
            float qy = boneQy[bone];
            float qz = boneQz[bone];
            float qw = boneQw[bone];
            if (!haveRef) {
                rfx = qx;
                rfy = qy;
                rfz = qz;
                rfw = qw;
                haveRef = true;
            }
            if (qx * rfx + qy * rfy + qz * rfz + qw * rfw < 0f) {
                qx = -qx;
                qy = -qy;
                qz = -qz;
                qw = -qw;
            }

            float tx = m.m30();
            float ty = m.m31();
            float tz = m.m32();
            float hx = 0.5f * (tx * qw + ty * qz - tz * qy);
            float hy = 0.5f * (-tx * qz + ty * qw + tz * qx);
            float hz = 0.5f * (tx * qy - ty * qx + tz * qw);
            float hw = 0.5f * (-tx * qx - ty * qy - tz * qz);

            arx += weight * qx;
            ary += weight * qy;
            arz += weight * qz;
            arw += weight * qw;
            adx += weight * hx;
            ady += weight * hy;
            adz += weight * hz;
            adw += weight * hw;
        }

        if (!haveRef) {
            writeIdentity(v, out, off);
            return;
        }
        float len2 = arx * arx + ary * ary + arz * arz + arw * arw;
        if (!(len2 > LEN2_EPS) || !Float.isFinite(len2)) {
            writeIdentity(v, out, off);
            return;
        }
        float invLen = 1f / (float) Math.sqrt(len2);
        float qx = arx * invLen;
        float qy = ary * invLen;
        float qz = arz * invLen;
        float qw = arw * invLen;
        float dx = adx * invLen;
        float dy = ady * invLen;
        float dz = adz * invLen;
        float dw = adw * invLen;

        // Translation comes from d * conjugate(q).
        float trX = 2f * (-dw * qx + dx * qw - dy * qz + dz * qy);
        float trY = 2f * (-dw * qy + dx * qz + dy * qw - dz * qx);
        float trZ = 2f * (-dw * qz - dx * qy + dy * qx + dz * qw);

        float crX = qy * vz - qz * vy;
        float crY = qz * vx - qx * vz;
        float crZ = qx * vy - qy * vx;
        float crrX = qy * crZ - qz * crY;
        float crrY = qz * crX - qx * crZ;
        float crrZ = qx * crY - qy * crX;
        out[off] = vx + 2f * (crrX + qw * crX) + trX;
        out[off + 1] = vy + 2f * (crrY + qw * crY) + trY;
        out[off + 2] = vz + 2f * (crrZ + qw * crZ) + trZ;

        crX = qy * nz - qz * ny;
        crY = qz * nx - qx * nz;
        crZ = qx * ny - qy * nx;
        crrX = qy * crZ - qz * crY;
        crrY = qz * crX - qx * crZ;
        crrZ = qx * crY - qy * crX;
        writeNormalized(nx + 2f * (crrX + qw * crX),
                ny + 2f * (crrY + qw * crY),
                nz + 2f * (crrZ + qw * crZ), out, off);
    }

    private void applySdef(float[] v, float[] extra, Matrix4f[] skin, float[] out, int off) {
        float w0 = v[9];
        float w1 = v[11];
        if (!Float.isFinite(w0) || !Float.isFinite(w1) || w0 < 0f || w1 < 0f) {
            applyLinear(v, skin, out, off);
            return;
        }
        if (!((w0 + w1) > EPS)) {
            writeIdentity(v, out, off);
            return;
        }
        float b0f = v[8];
        float b1f = v[10];
        if (!Float.isFinite(b0f) || !Float.isFinite(b1f)) {
            applyLinear(v, skin, out, off);
            return;
        }
        int b0 = (int) b0f;
        int b1 = (int) b1f;
        if (b0 < 0 || b0 >= skin.length || b1 < 0 || b1 >= skin.length
                || b0 >= boneQx.length || b1 >= boneQx.length) {
            applyLinear(v, skin, out, off);
            return;
        }
        Matrix4f m0 = skin[b0];
        Matrix4f m1 = skin[b1];
        if (m0 == null || m1 == null) {
            applyLinear(v, skin, out, off);
            return;
        }

        float q0x = boneQx[b0], q0y = boneQy[b0], q0z = boneQz[b0], q0w = boneQw[b0];
        float q1x = boneQx[b1], q1y = boneQy[b1], q1z = boneQz[b1], q1w = boneQw[b1];
        float dot = q0x * q1x + q0y * q1y + q0z * q1z + q0w * q1w;
        if (dot < 0f) {
            q1x = -q1x;
            q1y = -q1y;
            q1z = -q1z;
            q1w = -q1w;
            dot = -dot;
        }

        float sx, sy, sz, sw;
        if (dot > 0.9995f) {
            sx = q0x + w1 * (q1x - q0x);
            sy = q0y + w1 * (q1y - q0y);
            sz = q0z + w1 * (q1z - q0z);
            sw = q0w + w1 * (q1w - q0w);
        } else {
            float d = dot;
            if (d > 1f) {
                d = 1f;
            } else if (d < -1f) {
                d = -1f;
            }
            float theta = (float) Math.acos(d);
            float sinTheta = (float) Math.sin(theta);
            if (Math.abs(sinTheta) < 1.0e-6f) {
                sx = q0x + w1 * (q1x - q0x);
                sy = q0y + w1 * (q1y - q0y);
                sz = q0z + w1 * (q1z - q0z);
                sw = q0w + w1 * (q1w - q0w);
            } else {
                float s0 = (float) Math.sin((1f - w1) * theta) / sinTheta;
                float s1 = (float) Math.sin(w1 * theta) / sinTheta;
                sx = s0 * q0x + s1 * q1x;
                sy = s0 * q0y + s1 * q1y;
                sz = s0 * q0z + s1 * q1z;
                sw = s0 * q0w + s1 * q1w;
            }
        }
        float slen2 = sx * sx + sy * sy + sz * sz + sw * sw;
        if (!(slen2 > LEN2_EPS) || !Float.isFinite(slen2)) {
            sx = 0f;
            sy = 0f;
            sz = 0f;
            sw = 1f;
        } else {
            float invS = 1f / (float) Math.sqrt(slen2);
            sx *= invS;
            sy *= invS;
            sz *= invS;
            sw *= invS;
        }

        float cX = extra[1], cY = extra[2], cZ = extra[3];
        float r0X = extra[4], r0Y = extra[5], r0Z = extra[6];
        float r1X = extra[7], r1Y = extra[8], r1Z = extra[9];
        float rwX = w0 * r0X + w1 * r1X;
        float rwY = w0 * r0Y + w1 * r1Y;
        float rwZ = w0 * r0Z + w1 * r1Z;

        float p0X = cX + 0.5f * (r0X - rwX);
        float p0Y = cY + 0.5f * (r0Y - rwY);
        float p0Z = cZ + 0.5f * (r0Z - rwZ);
        float p1X = cX + 0.5f * (r1X - rwX);
        float p1Y = cY + 0.5f * (r1Y - rwY);
        float p1Z = cZ + 0.5f * (r1Z - rwZ);

        float a0X = m0.m00() * p0X + m0.m10() * p0Y + m0.m20() * p0Z + m0.m30();
        float a0Y = m0.m01() * p0X + m0.m11() * p0Y + m0.m21() * p0Z + m0.m31();
        float a0Z = m0.m02() * p0X + m0.m12() * p0Y + m0.m22() * p0Z + m0.m32();
        float a1X = m1.m00() * p1X + m1.m10() * p1Y + m1.m20() * p1Z + m1.m30();
        float a1Y = m1.m01() * p1X + m1.m11() * p1Y + m1.m21() * p1Z + m1.m31();
        float a1Z = m1.m02() * p1X + m1.m12() * p1Y + m1.m22() * p1Z + m1.m32();

        float ox = v[0] - cX;
        float oy = v[1] - cY;
        float oz = v[2] - cZ;
        float crX = sy * oz - sz * oy;
        float crY = sz * ox - sx * oz;
        float crZ = sx * oy - sy * ox;
        float crrX = sy * crZ - sz * crY;
        float crrY = sz * crX - sx * crZ;
        float crrZ = sx * crY - sy * crX;
        out[off] = ox + 2f * (crrX + sw * crX) + w0 * a0X + w1 * a1X;
        out[off + 1] = oy + 2f * (crrY + sw * crY) + w0 * a0Y + w1 * a1Y;
        out[off + 2] = oz + 2f * (crrZ + sw * crZ) + w0 * a0Z + w1 * a1Z;

        float nx = v[3], ny = v[4], nz = v[5];
        crX = sy * nz - sz * ny;
        crY = sz * nx - sx * nz;
        crZ = sx * ny - sy * nx;
        crrX = sy * crZ - sz * crY;
        crrY = sz * crX - sx * crZ;
        crrZ = sx * crY - sy * crX;
        writeNormalized(nx + 2f * (crrX + sw * crX),
                ny + 2f * (crrY + sw * crY),
                nz + 2f * (crrZ + sw * crZ), out, off);
    }

    private static void writeIdentity(float[] v, float[] out, int off) {
        out[off] = v[0];
        out[off + 1] = v[1];
        out[off + 2] = v[2];
        writeNormalized(v[3], v[4], v[5], out, off);
    }

    private static void writeNormalized(float x, float y, float z, float[] out, int off) {
        float len2 = x * x + y * y + z * z;
        if (len2 > LEN2_EPS && Float.isFinite(len2)) {
            float invLen = 1f / (float) Math.sqrt(len2);
            out[off + 3] = x * invLen;
            out[off + 4] = y * invLen;
            out[off + 5] = z * invLen;
        } else {
            out[off + 3] = 0f;
            out[off + 4] = 0f;
            out[off + 5] = 0f;
        }
    }
}
