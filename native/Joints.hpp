#pragma once

#include <cmath>
#include <memory>
#include <stdexcept>
#include <utility>

#include <BulletDynamics/Dynamics/btRigidBody.h>
#include <BulletDynamics/ConstraintSolver/btTypedConstraint.h>
#include <BulletDynamics/ConstraintSolver/btGeneric6DofSpring2Constraint.h>
#include <BulletDynamics/ConstraintSolver/btGeneric6DofConstraint.h>
#include <BulletDynamics/ConstraintSolver/btPoint2PointConstraint.h>
#include <BulletDynamics/ConstraintSolver/btConeTwistConstraint.h>
#include <BulletDynamics/ConstraintSolver/btSliderConstraint.h>
#include <BulletDynamics/ConstraintSolver/btHingeConstraint.h>
#include <LinearMath/btQuaternion.h>
#include <LinearMath/btTransform.h>

// MC-ModFactory V2.7 / C++17 / Bullet 3.26.
// p[0]: type; [1..3]: min; [4..6]: max; [7..9]: rmin;
// [10..12]: rmax; [13..15]: spring; [16..18]: twist.
// fa/fb must be valid rigid transforms in the respective body's local space.
// Units/handedness are already converted. Reused PMX parameter slots retain
// their own units (flags, coefficients, forces, impulses, velocities, angles).
// Returns an unregistered constraint owned by the caller. Remove it from the
// dynamics world before deleting it; both bodies must outlive the constraint.
// Null p, invalid type and non-finite USED parameters throw invalid_argument.
// Unused parameters are ignored, including every parameter after type for P2P.
// Finite inverted intervals mean FREE, equal endpoints mean LOCKED. They are
// never sorted. Negative stiffness/force/impulse/span values are clamped to zero.
// Angular intervals are saturated to Bullet's Euler domains, not wrapped.
// PMX field mapping: https://gist.github.com/FlandreDaisuki/90ae5abf3138a15994526b6bfec73c2c
inline btTypedConstraint* pmxJoint(btRigidBody& a, btRigidBody& b,
                                  const btTransform& fa, const btTransform& fb,
                                  const float* p)
{
    if (!p || !std::isfinite(p[0]) || p[0] < 0.0f || p[0] > 5.0f ||
        std::trunc(p[0]) != p[0])
        throw std::invalid_argument("pmxJoint: expected type 0..5 and 19 floats");

    const auto value = [p](int i) -> btScalar {
        if (!std::isfinite(p[i]))
            throw std::invalid_argument("pmxJoint: non-finite parameter");
        return static_cast<btScalar>(p[i]);
    };
    const auto clamp = [](btScalar v, btScalar lo, btScalar hi) -> btScalar {
        return v < lo ? lo : (v > hi ? hi : v);
    };
    const auto nonnegative = [&value](int i) -> btScalar {
        const btScalar v = value(i);
        return v > btScalar(0) ? v : btScalar(0);
    };
    const auto unit = [&value, &clamp](int i) -> btScalar {
        return clamp(value(i), btScalar(0), btScalar(1));
    };
    const auto enabled = [&value](int i) { return value(i) > btScalar(0); };

    // Keep the angular endpoints away from branch cuts / Euler singularities.
    const btScalar pi = SIMD_PI;
    const btScalar angularEdge = pi - btScalar(1e-4);
    const btScalar middleEdge = SIMD_HALF_PI - btScalar(1e-4);
    const auto interval = [&value, &clamp](int low, int high, btScalar edge)
        -> std::pair<btScalar, btScalar> {
        btScalar lo = value(low), hi = value(high);
        if (lo > hi)
            return {btScalar(1), btScalar(-1)};
        if (edge > btScalar(0)) {
            lo = clamp(lo, -edge, edge);
            hi = clamp(hi, -edge, edge);
        }
        return {lo, hi};
    };

    switch (static_cast<int>(p[0])) {
    case 0:
    case 1: {
        btVector3 linearLow(0, 0, 0), linearHigh(0, 0, 0);
        btVector3 angularLow(0, 0, 0), angularHigh(0, 0, 0);
        for (int i = 0; i != 3; ++i) {
            const auto linear = interval(1 + i, 4 + i, btScalar(0));
            const auto angular = interval(7 + i, 10 + i,
                                          i == 1 ? middleEdge : angularEdge);
            linearLow[i] = linear.first;
            linearHigh[i] = linear.second;
            angularLow[i] = angular.first;
            angularHigh[i] = angular.second;
        }
        if (p[0] == 0.0f) {
            auto joint = std::make_unique<btGeneric6DofSpring2Constraint>(
                a, b, fa, fb, RO_XYZ);
            joint->setLinearLowerLimit(linearLow);
            joint->setLinearUpperLimit(linearHigh);
            joint->setAngularLowerLimit(angularLow);
            joint->setAngularUpperLimit(angularHigh);
            for (int i = 0; i != 6; ++i) {
                const btScalar stiffness = nonnegative(13 + i);
                joint->enableSpring(i, stiffness > btScalar(0));
                // Spring2's timestep-dependent stability limiting stays enabled.
                joint->setStiffness(i, stiffness, true);
                // PMX stores no spring damping; choose a fixed Spring2 value.
                joint->setDamping(i, btScalar(0.5), true);
                // Rest is the supplied joint frames, not the current body pose.
                joint->setEquilibriumPoint(i, btScalar(0));
            }
            return joint.release();
        }
        auto joint = std::make_unique<btGeneric6DofConstraint>(a, b, fa, fb, true);
        joint->setLinearLowerLimit(linearLow);
        joint->setLinearUpperLimit(linearHigh);
        joint->setAngularLowerLimit(angularLow);
        joint->setAngularUpperLimit(angularHigh);
        return joint.release();
    }
    case 2:
        // PMX P2P only uses the two pivots, not frame orientation or tuning slots.
        return new btPoint2PointConstraint(a, b, fa.getOrigin(), fb.getOrigin());

    case 3: {
        auto joint = std::make_unique<btConeTwistConstraint>(a, b, fa, fb);
        // rmin holds spans, NOT lower endpoints. rmax is unused.
        // Native Bullet axes: swing1=Z, swing2=Y, twist=X.
        joint->setLimit(clamp(value(9), btScalar(0), pi),
                        clamp(value(8), btScalar(0), pi),
                        clamp(value(7), btScalar(0), pi),
                        unit(13), unit(14), unit(15));
        joint->setDamping(unit(1));
        // A strictly positive fix threshold avoids degenerate zero-span cones.
        joint->setFixThresh(clamp(value(4), btScalar(1e-4), pi));
        const bool motor = enabled(3);
        joint->enableMotor(motor);
        if (motor) {
            joint->setMaxMotorImpulse(nonnegative(6));
            // PMX yaw(Y), pitch(X), roll(Z): qY * qX * qZ.
            // Explicit setEuler avoids BT_EULER_DEFAULT_ZYX constructor behavior.
            btQuaternion target;
            target.setEuler(std::remainder(value(17), SIMD_2_PI),
                            std::remainder(value(16), SIMD_2_PI),
                            std::remainder(value(18), SIMD_2_PI));
            target.normalize();
            joint->setMotorTargetInConstraintSpace(target);
        }
        return joint.release();
    }
    case 4: {
        // Slider translates and rotates about the supplied frame's local X.
        const auto linear = interval(1, 4, btScalar(0));
        const auto angular = interval(7, 10, angularEdge);
        auto joint = std::make_unique<btSliderConstraint>(a, b, fa, fb, true);
        joint->setLowerLinLimit(linear.first);
        joint->setUpperLinLimit(linear.second);
        joint->setLowerAngLimit(angular.first);
        joint->setUpperAngLimit(angular.second);
        // Each PMX spring/twist triplet is (enable, signed velocity, max force).
        const bool linearMotor = enabled(13);
        const bool angularMotor = enabled(16);
        joint->setPoweredLinMotor(linearMotor);
        joint->setPoweredAngMotor(angularMotor);
        if (linearMotor) {
            joint->setTargetLinMotorVelocity(value(14));
            joint->setMaxLinMotorForce(nonnegative(15));
        }
        if (angularMotor) {
            joint->setTargetAngMotorVelocity(value(17));
            joint->setMaxAngMotorForce(nonnegative(18));
        }
        return joint.release();
    }
    case 5: {
        // PMX stores hinge limits in rmin.X/rmax.X, but the Bullet hinge axis
        // is frame Z. The storage slot is NOT an instruction to rotate fa/fb.
        const auto angular = interval(7, 10, angularEdge);
        auto joint = std::make_unique<btHingeConstraint>(a, b, fa, fb, false);
        joint->setLimit(angular.first, angular.second, unit(13), unit(14), unit(15));
        const bool motor = enabled(16);
        joint->enableAngularMotor(motor, motor ? value(17) : btScalar(0),
                                  motor ? nonnegative(18) : btScalar(0));
        return joint.release();
    }
    }
    throw std::invalid_argument("pmxJoint: invalid type");
}
