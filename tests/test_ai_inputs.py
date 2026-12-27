import copy
import json
import unittest
from pathlib import Path

from core.ai_inputs import make_draft, parse_object


class ParseObjectTests(unittest.TestCase):
    def test_accepts_object_and_single_json_fence(self):
        for text in ('{"name":"雪刃"}', '```json\n{"name":"雪刃"}\n```'):
            with self.subTest(text=text):
                self.assertEqual(parse_object(text), {"name": "雪刃"})

    def test_rejects_prose_and_invalid_fences(self):
        for text in ('说明 {}', '{} 后记', '```\n{}\n```',
                     '```json\n{}\n```尾文', '```json\n{}\n',
                     '```json\n{}\n```\n```json\n{}\n```', '{} {}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_object(text)

    def test_rejects_duplicate_keys_including_nested(self):
        for text in ('{"x":1,"x":2}', '{"a":{"x":1,"x":2}}',
                     '{"a":[{"x":1,"x":2}]}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_object(text)

    def test_rejects_nonfinite_numbers(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                parse_object('{"x":' + token + '}')

    def test_rejects_nonobjects_and_enforces_character_limit(self):
        for text in ('[]', 'null', 'true', '1', '"text"', '', '{"x":}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_object(text)
        text = '{"x":"' + "雪" * 63992 + '"}'
        self.assertEqual(len(text), 64000)
        self.assertEqual(parse_object(text), {"x": "雪" * 63992})
        with self.assertRaises(ValueError):
            parse_object(text[:-2] + '雪"}')


class MakeDraftTests(unittest.TestCase):
    def setUp(self):
        self.project = json.loads(
            (Path(__file__).resolve().parents[1] / "projects/sunmint/project.json")
            .read_text(encoding="utf8"))
        self.weapon = dict(id="snowblade", name="雪刃", color="#55CCFF",
                           shape="sword", material="iron", damage=8,
                           speed=1.6, reach=3, durability=800)
        self.mob = dict(id="snowox", name="雪牛", color="#AAAAAA",
                        species="cow", health=20, damage=0, speed=0.2, defense=1)

    def draft(self, kind, data):
        before = copy.deepcopy((self.project, data))
        try:
            return make_draft(self.project, kind, "", "", data)
        finally:
            self.assertEqual((self.project, data), before)

    def check_creation(self, kind, data, expected_group):
        group, index, item = self.draft(kind, data)
        self.assertIs(type(group), str)
        self.assertIs(type(index), int)
        self.assertEqual((group, index), (expected_group, -1))
        self.assertIsInstance(item, dict)
        self.assertIsNot(item, data)
        self.assertEqual({key: item[key] for key in data}, data)

    def test_creates_weapon(self):
        self.check_creation("weapon", self.weapon, "weapons")

    def test_creates_mob(self):
        self.check_creation("mob", self.mob, "mobs")

    def test_rejects_invalid_ids_and_extra_fields(self):
        for kind, base in (("weapon", self.weapon), ("mob", self.mob)):
            for patch in ({"id": ""}, {"id": "bad id"}, {"unexpected": {"x": 1}}):
                with self.subTest(kind=kind, patch=patch), self.assertRaises(ValueError):
                    self.draft(kind, base | patch)

    def test_rejects_duplicate_id_in_same_group(self):
        for kind, data in (("weapon", self.weapon), ("mob", self.mob)):
            group, _, item = self.draft(kind, data)
            self.project[group].append(item)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.draft(kind, data)

    def test_rejects_cow_with_positive_damage(self):
        with self.assertRaises(ValueError):
            self.draft("mob", self.mob | {"damage": 1})
