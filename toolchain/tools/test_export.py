"""Scale tag, exporter and the game's own loader. Uses the fake Foreman; no model is called."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import batch_templates as bt
import checks
import export_pack as ex
import scale as sc
import toolchain_plan as tp
from test_checks import ANIMATION, BOSS, CHARACTER, SKILL, VFX, WEAPON, enemy, fence
from test_wave_runner import Base

GAME = sc.derive()


def game_enemy(i, **kw):
    return enemy(i, hp=400, atk=80, **{"def": 30}, **kw)


class Scale(unittest.TestCase):
    def test_tag_round_trip_and_template(self):
        t = sc.tag(GAME, ["normal", "elite"])
        self.assertEqual(sc.parse("[check:enemy]" + t + " 文字")["normal"]["hp"], GAME["normal"]["hp"])
        plan = bt.content_pack("frost", "冰原", scale=GAME)
        self.assertTrue(all(len(p["summary"]) <= tp.MAX_SUMMARY for p in plan))
        self.assertEqual(checks.tag_of(plan[0]["summary"]), "enemy")
        self.assertIn("320-480", plan[0]["summary"])

    def test_tiny_numbers_fail(self):
        r = checks.run_check("enemy", fence([enemy()]), {}, GAME)  # hp 40: the old factory scale
        self.assertFalse(r["ok"])
        self.assertIn("hp=40", " ".join(r["errors"]))
        self.assertTrue(checks.run_check("enemy", fence([game_enemy("ice_ok")]), {}, GAME)["ok"])


PLAN = [{"id": "E", "deps": [], "route": "kiro", "summary": "[check:enemy] 敌人"},
        {"id": "V", "deps": [], "route": "kiro", "summary": "[check:vfx] 特效"},
        {"id": "B", "deps": ["E"], "route": "kiro", "summary": "[check:boss] 首领"}]


class Export(Base):
    def setUp(self):
        super().setUp()
        self.w.close()
        (self.batch / "plan.json").write_text(json.dumps(PLAN, ensure_ascii=False), encoding="utf-8")
        self.w = self.make()
        self.approve()
        self.w.send()
        self.fake.finish(self.job("E"), out=fence([game_enemy("ice_a"), game_enemy("frost_grunt")]))
        self.fake.finish(self.job("V"), out=fence([VFX]))
        self.w.collect()
        self.out = Path(self.tmp.name) / "export"

    def test_needs_acceptance_unless_preview(self):
        with self.assertRaises(tp.StateError):
            ex.export(self.batch, self.out)
        with self.assertRaises(ValueError):
            ex.export(self.batch, self.out, preview=True)  # preview folder must say so
        rep = ex.export(self.batch, Path(self.tmp.name) / "x-preview", preview=True)
        self.assertEqual(sorted(rep["added_enemies"]), ["frost_grunt", "ice_a"])

    def test_accepted_export_and_game_loader(self):
        self.w.review("E", "owner", True); self.w.review("V", "owner", True)
        self.w.send(); self.fake.finish(self.job("B"), out=fence(BOSS)); self.w.collect()
        self.w.review("B", "owner", True)
        rep = ex.export(self.batch, self.out, element="frost")
        self.assertEqual(sorted(rep["added_enemies"]), ["frost_grunt", "frost_king", "ice_a"])
        self.assertEqual(rep["vfx"], ["frost_slash"])
        self.assertTrue(any("frost_king" in v for v in rep["out_of_range"]))  # hp 800 vs game bosses 30700+
        bal = json.loads((self.out / "assets" / "mc_cast" / "balance.json").read_text(encoding="utf-8"))
        self.assertEqual(bal["enemies"]["frost_king"]["type"], "boss")
        self.assertEqual(len(bal["enemies"]["frost_king"]["pattern"]), 2)
        self.assertIn("chaser", bal["enemies"])  # original roster kept
        with self.assertRaises(FileExistsError):
            ex.export(self.batch, self.out)
        if not (ex.WORKSHOP / "jdk21" / "bin" / "javac.exe").is_file():
            self.skipTest("no JDK 21 at MC-Workshop/jdk21; game-loader probe skipped")
        out = ex.java_probe(self.out, Path(self.tmp.name) / "java")
        self.assertIn("OK frost_king tier=BOSS", out)
        self.assertIn("TOTAL 15", out)

    def test_changed_answer_blocks_export(self):
        self.w.review("E", "owner", True)
        (self.batch / "outputs" / "E-a1.txt").write_text(fence([game_enemy("evil")]), encoding="utf-8")
        rep_err = None
        try:
            ex.export(self.batch, self.out)
        except tp.StateError as e:
            rep_err = e
        # E is skipped as tampered; V not accepted; so nothing to export
        self.assertIsNotNone(rep_err)
        self.assertFalse(self.out.exists())

    def test_id_clash_with_game(self):
        bad = Path(self.tmp.name) / "clash"
        (self.batch / "outputs" / "E-a1.txt").write_text(fence([game_enemy("chaser")]), encoding="utf-8")
        with self.assertRaises(tp.StateError):
            ex.export(self.batch, Path(str(bad) + "-preview"), preview=True)


class ContentExport(Base):
    def setUp(self):
        super().setUp()
        self.out = Path(self.tmp.name) / "pack"

    def produce(self, folder, *answers, accept=True):
        self.w.close()
        self.batch = Path(self.tmp.name) / folder
        self.batch.mkdir()
        tasks = [{"id": f"T{i}", "deps": [], "route": "kiro", "summary": f"[check:{kind}] fixture"}
                 for i, (kind, _) in enumerate(answers)]
        (self.batch / "plan.json").write_text(json.dumps(tasks), encoding="utf8")
        self.w = self.make()
        self.approve()
        for task, (_, item) in zip(tasks, answers):
            self.w.send()
            tid = task["id"]
            self.fake.finish(self.job(tid), out=fence(item))
            self.w.collect()
            if accept:
                self.w.review(tid, "owner", True)
        return self.batch

    def test_content_only_across_batches_with_same_ticket_ids(self):
        first = self.produce("first", ("character", CHARACTER), ("animation", ANIMATION))
        last = self.produce("last", ("weapon", [WEAPON]), ("skill", SKILL))
        report = ex.export([first, last], self.out)
        self.assertEqual(report, json.loads((self.out / "EXPORT_REPORT.json").read_bytes()))
        self.assertEqual(report["external_references"], [])
        self.assertEqual(len(report["sources"]), 4)
        for kind, fname, original, batch, n in [
            ("character", "characters", CHARACTER, first, 0),
            ("animation", "animation_reports", ANIMATION, first, 1),
            ("weapon", "weapons", WEAPON, last, 0),
            ("skill", "skills", SKILL, last, 1),
        ]:
            payload = report["content"][kind]
            self.assertEqual(payload["path"], f"assets/mc_cast/{fname}.json")
            raw = (self.out / payload["path"]).read_bytes()
            self.assertEqual(json.loads(raw), [original])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), payload["sha256"])
            entry, = payload["entries"]
            self.assertEqual(report["batches"][entry["batch_index"]], str(batch))
            self.assertEqual(entry["ticket"], f"T{n}")
            answer = (batch / "outputs" / f"T{n}-a1.txt").read_bytes()
            self.assertEqual(entry["answer_sha256"], hashlib.sha256(answer).hexdigest())

    def test_standalone_character_names_missing_catalogs(self):
        batch = self.produce("single", ("character", CHARACTER))
        report = ex.export(batch, self.out)
        self.assertEqual({r["field"] for r in report["external_references"]}, {"skill", "weaponType"})
        self.assertFalse((self.out / "assets/mc_cast/skills.json").exists())

    def test_duplicate_ids_in_separate_batches(self):
        a = self.produce("a", ("skill", SKILL))
        b = self.produce("b", ("skill", SKILL))
        with self.assertRaisesRegex(tp.StateError, "duplicate skill"):
            ex.export([a, b], self.out)
        self.assertFalse(self.out.exists())

    def test_duplicate_animation_report(self):
        batch = self.produce("duplicate", ("animation", [ANIMATION, ANIMATION]))
        with self.assertRaisesRegex(tp.StateError, "duplicate animation"):
            ex.export(batch, self.out)
        self.assertFalse(self.out.exists())

    def test_conflicting_references_abort_before_output(self):
        for kind, bad, reason in [
            ("weapon", dict(WEAPON, template="bow"), "weaponType"),
            ("skill", dict(SKILL, id="other"), "unknown skill"),
            ("skill", dict(SKILL, events={"animation": ["missing"]}), "unknown animation"),
            ("animation", dict(ANIMATION, targetCharacter="unknown"), "targetCharacter"),
            ("animation", dict(ANIMATION, weaponTemplate="bow"), "incompatible weaponTemplate"),
        ]:
            with self.subTest(reason=reason):
                batch = self.produce(reason, ("character", CHARACTER), (kind, bad))
                with self.assertRaisesRegex(tp.StateError, reason):
                    ex.export(batch, self.out)
                self.assertFalse(self.out.exists())

    def test_new_types_still_require_approval_and_schema_in_preview(self):
        batch = self.produce("review", ("weapon", WEAPON), accept=False)
        with self.assertRaisesRegex(tp.StateError, "nothing to export"):
            ex.export(batch, self.out)
        (batch / "outputs" / "T0-a1.txt").write_text(fence(dict(WEAPON, length=99)), encoding="utf8")
        preview = self.out.with_name("pack-preview")
        with self.assertRaisesRegex(tp.StateError, "no longer passes"):
            ex.export(batch, preview, preview=True)
        self.assertFalse(preview.exists())


if __name__ == "__main__":
    unittest.main()
