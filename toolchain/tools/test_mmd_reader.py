"""test_mmd_reader.py — Python 3.11 / unittest / 纯标准库。"""

import struct
import unittest
from collections.abc import Mapping, Sequence

from pmx_reader import parse_pmx
from vmd_reader import parse_vmd


def _pack(fmt: str, *values) -> bytes:
    return struct.pack("<" + fmt, *values)


def _pmx_text(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return _pack("i", len(encoded)) + encoded


def _sjis_field(value: str, width: int) -> bytes:
    encoded = value.encode("cp932")
    if len(encoded) >= width:
        raise ValueError("文本必须留出至少一个 NUL 填充字节")
    return encoded.ljust(width, b"\0")


def sample_pmx() -> bytes:
    """标准 PMX 2.0：3 顶点、1 三角形、1 材质、3 骨骼等。"""
    parts = []

    def put(fmt: str, *values) -> None:
        parts.append(_pack(fmt, *values))

    def text(value: str) -> None:
        parts.append(_pmx_text(value))

    # magic、版本、全局信息长度。
    parts.append(b"PMX ")
    put("fB", 2.0, 8)
    # UTF-8、附加 UV 数量、顶点/贴图/材质/骨骼/变形/刚体索引宽度。
    put("8B", 1, 0, 1, 1, 1, 1, 1, 1)

    for value in ("合成模型", "Synthetic model", "标准测试夹具", ""):
        text(value)

    put("i", 3)

    # 顶点 0：BDEF1。
    put("3f3f2f", 0, 0, 0, 0, 0, 1, 0, 0)
    put("Bb", 0, 0)
    put("f", 1.0)

    # 顶点 1：BDEF2。
    put("3f3f2f", 1, 0, 0, 0, 0, 1, 1, 0)
    put("Bbbf", 1, 0, 1, 0.75)
    put("f", 1.0)

    # 顶点 2：SDEF；权重后依次为 C、R0、R1。
    put("3f3f2f", 0, 1, 0, 0, 0, 1, 0, 1)
    put("Bbbf", 3, 0, 1, 0.5)
    put("3f", 0, 0.5, 0)
    put("3f", 0, 0, 0)
    put("3f", 0, 1, 0)
    put("f", 1.0)

    # 面段的数量是索引数量，不是三角形数量；顶点索引无符号。
    put("i3B", 3, 0, 1, 2)

    put("i", 1)
    text("textures/测试.png")

    put("i", 1)
    text("材质")
    text("Material")
    put("4f", 0.8, 0.7, 0.6, 1.0)       # diffuse
    put("3f", 0.2, 0.2, 0.2)            # specular
    put("f", 8.0)                       # specular strength
    put("3f", 0.1, 0.1, 0.1)            # ambient
    put("B", 0x1F)                      # drawing flags
    put("4f", 0, 0, 0, 1)               # edge color
    put("f", 1.0)                       # edge size
    put("bb", 0, -1)                    # texture / sphere texture
    put("B", 0)                         # sphere mode: disabled
    put("BB", 1, 0)                     # shared toon / toon01
    text("")
    put("i", 3)                         # material surface-index count

    put("i", 3)

    # 骨骼 0：尾端采用偏移；可旋转、移动、显示和操作。
    text("センター")
    text("Center")
    put("3fbiH", 0, 0, 0, -1, 0, 0x001E)
    put("3f", 0, 1, 0)

    # 骨骼 1：父骨骼为 0。
    text("腕")
    text("Arm")
    put("3fbiH", 0, 1, 0, 0, 0, 0x001A)
    put("3f", 0, 1, 0)

    # 骨骼 2：IK 控制骨骼，目标为 1，链中包含骨骼 0。
    text("腕ＩＫ")
    text("Arm IK")
    put("3fbiH", 0, 1, 0, -1, 1, 0x003E)
    put("3f", 0, 0.25, 0)
    put("bifi", 1, 24, 0.5, 1)
    put("bB", 0, 1)                     # link / limits enabled
    put("3f", -0.5, -0.5, -0.5)
    put("3f", 0.5, 0.5, 0.5)

    put("i", 2)

    # 顶点变形。
    text("頂点変形")
    text("Vertex morph")
    put("BBi", 1, 1, 1)                 # panel / type / offsets
    put("B3f", 2, 0, 0, 0.25)

    # 骨骼变形；四元数顺序为 x、y、z、w。
    text("骨変形")
    text("Bone morph")
    put("BBi", 2, 2, 1)
    put("b3f4f", 1, 0.1, 0, 0, 0, 0, 0, 1)

    # 显示框：同时引用骨骼和变形。
    put("i", 1)
    text("表示")
    text("Display")
    put("Bi", 0, 2)                     # ordinary frame / elements
    put("Bb", 0, 0)                     # bone 0
    put("Bb", 1, 0)                     # morph 0

    put("i", 2)
    for index, y in enumerate((0.0, 1.0)):
        text(f"剛体{index}")
        text(f"Rigid body {index}")
        put("bBHB", index, 0, 0xFFFF, 0)  # bone/group/mask/sphere
        put("3f", 0.1, 0.1, 0.1)         # size
        put("3f", 0, y, 0)               # position
        put("3f", 0, 0, 0)               # rotation
        put("5f", 1.0, 0.5, 0.5, 0.0, 0.5)
        put("B", 1)                      # physics mode

    put("i", 1)
    text("接続")
    text("Joint")
    put("Bbb", 0, 0, 1)                 # spring 6DOF / bodies
    put("3f", 0, 0.5, 0)                # position
    put("3f", 0, 0, 0)                  # rotation
    put("3f", -0.1, -0.1, -0.1)         # translation lower
    put("3f", 0.1, 0.1, 0.1)            # translation upper
    put("3f", -0.5, -0.5, -0.5)         # rotation lower
    put("3f", 0.5, 0.5, 0.5)            # rotation upper
    put("3f", 1, 1, 1)                  # translation spring
    put("3f", 1, 1, 1)                  # rotation spring

    # PMX 2.0 在关节段结束，没有 PMX 2.1 的软体段。
    return b"".join(parts)


def sample_vmd() -> bytes:
    """标准 VMD 0002：两个骨骼轨道，三条故意乱序的动作记录。"""
    parts = [
        b"Vocaloid Motion Data 0002".ljust(30, b"\0"),
        _sjis_field("合成モデル", 20),
        _pack("I", 3),
    ]

    # 四个通道的控制点均在标准的 0..127 范围内。
    interpolation = bytes([20] * 8 + [107] * 8) * 4
    records = (
        ("センター", 3, (0.0, 0.0, 0.0)),
        ("センター", 18, (1.0, 2.0, 3.0)),
        ("腕", 9, (0.0, 0.5, 0.0)),
    )

    for name, frame, position in records:
        parts.append(_sjis_field(name, 15))
        parts.append(_pack("I3f4f", frame, *position, 0, 0, 0, 1))
        parts.append(interpolation)

    # morph、camera、light、self-shadow、model-display/IK 段。
    parts.append(_pack("5I", 0, 0, 0, 0, 0))
    return b"".join(parts)


class ReaderAssertions(unittest.TestCase):
    def assert_count(self, result: dict, key: str, expected: int) -> None:
        """计数字段允许直接返回整数，或返回对应的记录集合。"""
        self.assertIn(key, result)
        value = result[key]
        if isinstance(value, int) and not isinstance(value, bool):
            self.assertEqual(value, expected, key)
            return
        self.assertIsInstance(value, (Mapping, Sequence), key)
        self.assertNotIsInstance(value, (str, bytes, bytearray), key)
        self.assertEqual(len(value), expected, key)


class TestPMXReader(ReaderAssertions):
    def test_standard_pmx_20(self) -> None:
        data = sample_pmx()
        self.assertIsInstance(data, bytes)
        self.assertEqual(data[:4], b"PMX ")
        self.assertEqual(struct.unpack_from("<f", data, 4)[0], 2.0)

        result = parse_pmx(data, "memory/合成模型.pmx")

        self.assertIsInstance(result, dict)
        self.assertEqual(result.get("format"), "pmx")
        expected = {
            "vertices": 3,
            "triangles": 1,
            "materials": 1,
            "morphs": 2,
            "bones": 3,
            "ik_constraints": 1,
            "rigid_bodies": 2,
            "joints": 1,
        }
        for key, count in expected.items():
            with self.subTest(field=key):
                self.assert_count(result, key, count)

    def test_every_truncated_prefix_raises_value_error(self) -> None:
        data = sample_pmx()
        for length in range(len(data)):
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    parse_pmx(data[:length], "memory/truncated.pmx")


class TestVMDReader(ReaderAssertions):
    def test_standard_vmd_0002(self) -> None:
        data = sample_vmd()
        self.assertIsInstance(data, bytes)
        self.assertEqual(
            data[:30],
            b"Vocaloid Motion Data 0002".ljust(30, b"\0"),
        )
        self.assertEqual(
            data[30:50].rstrip(b"\0").decode("cp932"),
            "合成モデル",
        )

        result = parse_vmd(data, "memory/合成动作.vmd")

        self.assertIsInstance(result, dict)
        self.assertEqual(result.get("format"), "vmd")
        self.assert_count(result, "motion_records", 3)
        self.assert_count(result, "animation_tracks", 2)

        # 记录故意未按帧排序，不能直接取第一条与最后一条。
        self.assertEqual(result.get("frame_start"), 3)
        self.assertEqual(result.get("frame_end"), 18)

        self.assertIn("tracks", result)
        self.assertIsInstance(result["tracks"], (Mapping, Sequence))
        self.assertNotIsInstance(result["tracks"], (str, bytes, bytearray))
        self.assertEqual(len(result["tracks"]), 2)

    def test_truncated_header_count_and_motion_records(self) -> None:
        data = sample_vmd()
        # 30 字节签名 + 20 字节模型名 + uint32 数量；
        # 每条骨骼记录为 15 + 4 + 12 + 16 + 64 = 111 字节。
        motion_end = 30 + 20 + 4 + 3 * 111
        for length in range(motion_end):
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    parse_vmd(data[:length], "memory/truncated.vmd")

    def test_truncated_trailing_section_counts(self) -> None:
        data = sample_vmd()
        motion_end = 30 + 20 + 4 + 3 * 111
        self.assertEqual(len(data), motion_end + 5 * 4)

        # 不要求拒绝恰好位于可选尾段边界的文件；但已经开始的
        # uint32 计数字段若不足四字节，必须报告截断。
        for section in range(5):
            for available_bytes in (1, 2, 3):
                length = motion_end + section * 4 + available_bytes
                with self.subTest(section=section, length=length):
                    with self.assertRaises(ValueError):
                        parse_vmd(data[:length], "memory/truncated.vmd")


if __name__ == "__main__":
    unittest.main()
