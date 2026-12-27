"""Python 3.11+ ctypes preview for the FactoryBullet 326 C ABI.

Coordinates and rotationXYZ angles (radians) are already in native space.
Use one World from one thread. The caller supplies a trusted absolute DLL path.
No reference module is imported and no native code runs at module import time.
"""

import ctypes as _c
import math as _m

__all__ = ["World"]

_F = _c.c_float
_I = _c.c_int
_P = _c.c_void_p
_FP = _c.POINTER(_F)


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name}: expected integer in [{low}, {high}]")
    return value


def _sequence(value, name, length=None, limit=None):
    if not isinstance(value, (list, tuple)):
        raise TypeError(f"{name}: expected list or tuple")
    if length is not None and len(value) != length:
        raise ValueError(f"{name}: expected {length} values, got {len(value)}")
    if limit is not None and len(value) > limit:
        raise ValueError(f"{name}: exceeds {limit} values")
    return value


def _numbers(value, length, name):
    result = []
    for item in _sequence(value, name, length):
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise TypeError(f"{name}: expected real numbers")
        try:
            number = float(item)
        except (OverflowError, ValueError) as exc:
            raise ValueError(f"{name}: invalid number") from exc
        if not _m.isfinite(number) or abs(number) > 1e7:
            raise ValueError(f"{name}: values must be finite and within +/-1e7")
        result.append(_F(number).value)
    return result


def _array(values):
    # A valid, non-null pointer also serves the zero-rigid-body case.
    return (_F * max(1, len(values)))(*values)


def _quaternion(q, name):
    norm2 = sum(v * v for v in q)
    if norm2 < 1e-9:
        raise ValueError(f"{name}: quaternion length squared must be >= 1e-9")
    inv = 1.0 / _m.sqrt(norm2)
    return [v * inv for v in q]


def _rotation_xyz(rotation):
    x, y, z = _numbers(rotation, 3, "rotationXYZ")
    sx, sy, sz = (_m.sin(v * .5) for v in (x, y, z))
    cx, cy, cz = (_m.cos(v * .5) for v in (x, y, z))
    # JOML rotationXYZ: qx * qy * qz, stored as xyzw.
    return [sx * cy * cz + cx * sy * sz,
            cx * sy * cz - sx * cy * sz,
            cx * cy * sz + sx * sy * cz,
            cx * cy * cz - sx * sy * sz]


def _poses(values, count, name):
    result = _numbers(values, 7 * count, name)
    for at in range(0, len(result), 7):
        result[at + 3:at + 7] = _quaternion(result[at + 3:at + 7], name)
    return result


def _points(values, count, name):
    result = _numbers(values, count * 3, name)
    for at in range(0, len(result), 3):
        x, y, z = result[at:at + 3]
        # Cloth.hpp additionally requires vector length squared < 1e9.
        # Check both double and float32 arithmetic at the native boundary.
        norm2 = _F(_F(_F(x * x).value + _F(y * y).value).value
                   + _F(z * z).value).value
        if x * x + y * y + z * z >= 1e9 or norm2 >= 1e9:
            raise ValueError(f"{name}: point length squared must be < 1e9")
    return result


def _interpolate(previous, target, fraction):
    if fraction == 1.0:
        return target[:]
    result = []
    for at in range(0, len(target), 7):
        result.extend(previous[k] + fraction * (target[k] - previous[k])
                      for k in range(at, at + 3))
        a, b = previous[at + 3:at + 7], target[at + 3:at + 7]
        dot = sum(x * y for x, y in zip(a, b))
        if dot < 0:
            b, dot = [-v for v in b], -dot
        dot = min(1.0, dot)
        if dot > .9995:
            q = [x + fraction * (y - x) for x, y in zip(a, b)]
        else:
            angle = _m.acos(dot)
            scale = _m.sin(angle)
            left = _m.sin((1.0 - fraction) * angle) / scale
            right = _m.sin(fraction * angle) / scale
            q = [left * x + right * y for x, y in zip(a, b)]
        result.extend(_quaternion(q, "interpolated pose"))
    return result


def _expect(value, expected, name):
    if value != expected:
        raise RuntimeError(f"{name} returned {value}, expected {expected}")


def _hits(value, name):
    if type(value) is not int or value < 0:
        raise RuntimeError(f"{name} failed: {value}")
    return value


class World:
    """Own a native world; close() is idempotent, also usable as a context manager.

    frame() validates the complete input before changing native state. Its first
    call resets rigid bodies and creates fabrics, ignoring the requested steps.
    Later calls run 0..6 fixed 1/60-second steps. Zero-step calls hold rigid
    results, update fabric pins, and do not change the last simulated targets.
    Positions interpolate linearly and quaternions use shortest-path slerp.
    Collision totals count native terrain contacts once per simulated substep.
    Native failures close the world; invalid frame input leaves it usable.
    """

    def __init__(self, dll_path, spec):
        self._handle = None
        self._lib = None
        self._closed = False
        self._ready = False
        self._ticks = self._rigid_hits = self._cloth_hits = 0
        if type(dll_path) is not str or not dll_path or "\0" in dll_path:
            raise TypeError("dll_path must be a nonempty, prevalidated absolute str")
        if not isinstance(spec, dict):
            raise TypeError("spec must be a dict")
        iterations = _integer(spec["iterations"], 4, 48, "iterations")
        bodies = _sequence(spec["bodies"], "bodies", limit=512)
        joints = _sequence(spec["joints"], "joints", limit=1024)
        soft = _sequence(spec["soft"], "soft", limit=64)
        boxes = _sequence(spec["boxes"], "boxes", limit=256)
        self._count = len(bodies)
        definitions = []
        for b in bodies:
            definition = [_integer(b[k], 0, hi, k) for k, hi in
                          (("shape", 2), ("mode", 2), ("group", 15), ("mask", 65535))]
            definition += _numbers(b["size"], 3, "body.size")
            definition += _numbers([b[k] for k in
                                    ("mass", "linear", "angular", "bounce", "friction")],
                                   5, "body.properties")
            definition += _numbers(b["pos"], 3, "body.pos") + _rotation_xyz(b["rot"])
            definitions.append(_array(definition))
        links = []
        for j in joints:
            a = _integer(j["a"], -1, self._count - 1, "joint.a")
            b = _integer(j["b"], -1, self._count - 1, "joint.b")
            data = _numbers(j["pos"], 3, "joint.pos") + _rotation_xyz(j["rot"])
            data.append(_integer(j["type"], 0, 5, "joint.type"))
            for key in ("min", "max", "rmin", "rmax", "spring", "twist"):
                data += _numbers(j[key], 3, "joint." + key)
            if a != b:  # Same-body links are skipped by FactoryBullet.java.
                links.append((a, b, _array(data)))
        terrain = []
        for box in boxes:
            terrain += _numbers(box, 6, "box")
        self._fabrics = [self._fabric_spec(s) for s in soft]
        try:
            self._lib = _c.CDLL(dll_path)
            signatures = {
                "version": (_I, []), "create": (_P, [_I]),
                "destroy": (None, [_P]), "body": (_I, [_P, _FP]),
                "joint": (_I, [_P, _I, _I, _FP]),
                "reset": (_I, [_P, _FP, _I]),
                "terrain": (_I, [_P, _FP, _I]),
                "fabric": (_I, [_P, _FP, _I]),
                "pin": (_I, [_P, _I, _FP, _I]),
                "step": (_I, [_P, _FP, _I, _FP, _I]),
                "read": (_I, [_P, _I, _FP, _I]),
            }
            for name, (result, arguments) in signatures.items():
                function = getattr(self._lib, "mf_" + name)
                function.restype, function.argtypes = result, arguments
            _expect(self._lib.mf_version(), 326, "mf_version")
            self._handle = self._lib.mf_create(iterations)
            if not self._handle:
                raise RuntimeError("mf_create returned NULL")
            for index, data in enumerate(definitions):
                _expect(self._lib.mf_body(self._handle, data), index, "mf_body")
            for a, b, data in links:
                _expect(self._lib.mf_joint(self._handle, a, b, data), 1, "mf_joint")
            _expect(self._lib.mf_terrain(self._handle, _array(terrain), len(boxes)),
                    1, "mf_terrain")
        except BaseException:
            self.close()
            raise

    def _fabric_spec(self, soft):
        ids = _sequence(soft["ids"], "soft.ids", limit=12000)
        n = _integer(len(ids), 2, 12000, "soft node count")
        for index in ids:
            _integer(index, 0, 2147483647, "soft.ids")
        faces = _sequence(soft["faces"], "soft.faces", limit=180000)
        if not faces or len(faces) % 3:
            raise ValueError("soft.faces must contain complete triangles")
        faces = [_integer(v, 0, n - 1, "soft.faces") for v in faces]
        pins = [_integer(v, 0, n - 1, "soft.pins") for v in
                _sequence(soft["pins"], "soft.pins", limit=12000)]
        anchors = _sequence(soft["anchors"], "soft.anchors", limit=12000)
        tail = faces + pins
        for anchor in anchors:
            _sequence(anchor, "soft.anchor", 3)
            tail += [_integer(anchor[0], 0, self._count - 1, "anchor.body"),
                     _integer(anchor[1], 0, n - 1, "anchor.node"),
                     _integer(anchor[2], 0, 1, "anchor.near")]
        header = [n, len(faces), len(pins), len(anchors)]
        header += [_integer(soft[k], 0, hi, "soft." + k) for k, hi in
                   (("shape", 1), ("group", 15), ("mask", 65535), ("flags", 7))]
        header += [min(_integer(soft[k], 0, 2147483647, "soft." + k), cap)
                   for k, cap in (("distance", 32), ("clusters", 256))]
        header += _numbers([soft["mass"], soft["margin"]], 2, "soft.mass/margin")
        header.append(_integer(soft["aero"], 0, 4, "soft.aero"))
        header += _numbers(soft["config"], 12, "soft.config")
        header += _numbers(soft["cluster"], 6, "soft.cluster")
        header += [min(_integer(v, 0, 2147483647, "soft.iterations"), 32)
                   for v in _sequence(soft["iterations"], "soft.iterations", 4)]
        header += _numbers(soft["stiffness"], 3, "soft.stiffness")
        if 38 + 3 * n + len(tail) > 264038:
            raise ValueError("fabric packet exceeds native limit")
        return n, tuple(pins), header, tail

    def _pin(self, targets):
        for index, (xyz, fabric) in enumerate(zip(targets, self._fabrics)):
            _expect(self._lib.mf_pin(self._handle, index, _array(xyz), fabric[0]),
                    1, "mf_pin")

    def _read(self, targets, count_hits):
        result = []
        for index, (xyz, fabric) in enumerate(zip(targets, self._fabrics)):
            n, pins, _, _ = fabric
            buffer = (_F * (3 * n))()
            hits = _hits(self._lib.mf_read(self._handle, index, buffer, n), "mf_read")
            try:
                values = _points(list(buffer), n, "mf_read output")
            except (TypeError, ValueError) as exc:
                raise RuntimeError("mf_read returned invalid coordinates") from exc
            if count_hits:
                self._cloth_hits += hits
            for pin in pins:
                at = 3 * pin
                values[at:at + 3] = xyz[at:at + 3]
            result.append(values)
        return result

    def frame(self, poses, nodes, steps):
        """Return fresh poses/nodes lists and cumulative ticks/terrain hit counts."""
        if self._closed:
            raise RuntimeError("World is closed")
        _integer(steps, 0, 6, "steps")
        targets = _poses(poses, self._count, "poses")
        if not isinstance(nodes, list) or any(not isinstance(row, list) for row in nodes):
            raise TypeError("nodes must be list[list[float]]")
        _sequence(nodes, "nodes", len(self._fabrics))
        goals = [_points(row, fabric[0], f"nodes[{index}]")
                 for index, (row, fabric) in enumerate(zip(nodes, self._fabrics))]
        try:
            if not self._ready:
                _expect(self._lib.mf_reset(self._handle, _array(targets), self._count),
                        1, "mf_reset")
                for index, (xyz, fabric) in enumerate(zip(goals, self._fabrics)):
                    packet = fabric[2] + xyz + fabric[3]
                    _expect(self._lib.mf_fabric(self._handle, _array(packet), len(packet)),
                            index, "mf_fabric")
                self._previous = targets[:]
                self._previous_nodes = [row[:] for row in goals]
                self._result = targets[:]
                self._ready = True
            elif steps:
                for step in range(1, steps + 1):
                    fraction = step / steps
                    buffer = _array(_interpolate(self._previous, targets, fraction))
                    subnodes = goals if step == steps else [
                        [a + fraction * (b - a) for a, b in zip(old, new)]
                        for old, new in zip(self._previous_nodes, goals)]
                    self._pin(subnodes)
                    hits = _hits(self._lib.mf_step(self._handle, buffer, self._count,
                                                   None, 0), "mf_step")
                    try:
                        self._result = _poses(list(buffer)[:7 * self._count],
                                              self._count, "mf_step output")
                    except (TypeError, ValueError) as exc:
                        raise RuntimeError("mf_step returned invalid poses") from exc
                    self._ticks += 1
                    self._rigid_hits += hits
                    self._read(subnodes, True)
                self._previous = targets[:]
                self._previous_nodes = [row[:] for row in goals]
            # Also refresh on initialization and frames without a physics step.
            self._pin(goals)
            result_nodes = self._read(goals, False)
            # Keep the caller's exact animation coordinates at pins, including
            # precision beyond float32; native readback must not introduce drift.
            for output, original, fabric in zip(result_nodes, nodes, self._fabrics):
                for pin in fabric[1]:
                    at = 3 * pin
                    output[at:at + 3] = [float(v) for v in original[at:at + 3]]
            return dict(poses=self._result[:], nodes=result_nodes, ticks=self._ticks,
                        rigidHits=self._rigid_hits, clothHits=self._cloth_hits)
        except BaseException:
            self.close()
            raise

    def close(self):
        """Destroy the owned native world at most once; never unload a live world."""
        handle, self._handle = self._handle, None
        self._closed = True
        if handle:
            self._lib.mf_destroy(handle)

    def __enter__(self):
        if self._closed:
            raise RuntimeError("World is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def __del__(self):
        try:
            self.close()
        except BaseException:
            pass
