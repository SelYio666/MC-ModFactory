import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

import gametest_report


class GameTestReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_junit_xml_normalizes_pass_fail_skip_and_duration(self):
        source = self.root / "TEST-gametest.xml"
        source.write_text(
            """<testsuite name=\"NeoForge GameTest\" tests=\"3\" failures=\"1\" skipped=\"1\">
              <testcase classname=\"mod.CombatTests\" name=\"skill_hits_target\" time=\"0.125\" />
              <testcase classname=\"mod.CombatTests\" name=\"ride_sync\" time=\"0.250\"><failure message=\"desync\">expected 1 got 0</failure></testcase>
              <testcase classname=\"mod.CombatTests\" name=\"optional_boss\"><skipped reason=\"fixture missing\" /></testcase>
            </testsuite>""",
            encoding="utf-8",
        )

        report = gametest_report.build_report([source])

        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["summary"], {"total": 3, "passed": 1, "failed": 1, "skipped": 1})
        self.assertEqual(report["tests"][0]["name"], "mod.CombatTests.skill_hits_target")
        self.assertEqual(report["tests"][0]["status"], "PASS")
        self.assertEqual(report["tests"][0]["duration_ms"], 125)
        self.assertEqual(report["tests"][1]["message"], "expected 1 got 0")
        self.assertEqual(report["tests"][2]["status"], "SKIP")

    def test_parse_json_report_accepts_common_result_shapes(self):
        source = self.root / "gametest.json"
        source.write_text(
            json.dumps(
                {
                    "results": [
                        {"name": "spawn_enemy", "passed": True, "duration_ms": 9},
                        {"name": "damage_rule", "status": "failed", "message": "wrong hp"},
                    ]
                }
            ),
            encoding="utf-8",
        )

        report = gametest_report.build_report([source])

        self.assertEqual(report["status"], "FAIL")
        self.assertEqual([item["status"] for item in report["tests"]], ["PASS", "FAIL"])
        self.assertEqual(report["tests"][1]["message"], "wrong hp")

    def test_reject_incomplete_or_contradictory_passing_results(self):
        for name, raw in [
            ("x.json", '{"status":"FAIL","tests":[{"name":"a","status":"PASS"}]}'),
            ("x.json", '{"summary":{"total":2},"tests":[{"name":"a","status":"PASS"}]}'),
            ("x.json", '{"tests":[{"name":"a","status":"PASS"},null]}'),
            ("x.xml", '<testsuite tests="2" failures="1"><testcase name="a"/></testsuite>'),
        ]:
            with self.subTest(raw=raw):
                path = self.root / name
                path.write_text(raw, encoding="utf8")
                with self.assertRaises(gametest_report.GameTestReportError):
                    gametest_report.build_report([path])

    def test_parse_log_report_uses_explicit_game_test_markers(self):
        source = self.root / "latest.log"
        source.write_text(
            """[Server thread/INFO] [GameTest] PASS combat.combo duration=18ms
[Server thread/ERROR] [GameTest] FAIL combat.mount: rider desynced
[Server thread/INFO] [GameTest] SKIP combat.camera reason=optional
""",
            encoding="utf-8",
        )

        report = gametest_report.build_report([source])

        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["summary"], {"total": 3, "passed": 1, "failed": 1, "skipped": 1})
        self.assertEqual(report["tests"][0]["duration_ms"], 18)
        self.assertEqual(report["tests"][1]["message"], "rider desynced")
        self.assertEqual(report["tests"][2]["message"], "optional")

    def test_real_neoforge_server_summary_and_failure_precedence(self):
        log = self.root / "gradle.log"
        prefix = "[20:31:30] [Server thread/INFO] [minecraft/GameTestServer]: "
        summary = prefix + "All 1 required tests passed :)\n"
        for text, status in [
            ("FACTORY_GAME_PASS sunmint\n"+summary, "PASS"),
            ("[Server thread/INFO] [net.minecraft.gametest.framework.GameTestServer/]: "
             "All 1 required tests passed :)\n", "PASS"),
            (prefix+"1 required tests failed :(\nBUILD FAILED in 24s\n", "FAIL"),
            (summary+prefix+"1 optional tests failed\n", "FAIL"),
            (summary+"BUILD FAILED in 1s\n", "FAIL"),
        ]:
            with self.subTest(text=text):
                log.write_text(text, encoding="utf8")
                report = gametest_report.build_report([log])
                self.assertEqual(report["status"], status)
                self.assertEqual(report["summary"]["total"], 1)
        for text in ("FACTORY_GAME_PASS sunmint\n", "All 0 required tests passed :)", summary*2):
            log.write_text(text, encoding="utf8")
            with self.assertRaises(gametest_report.GameTestReportError):
                gametest_report.build_report([log])

    def test_execution_proof_is_schema_valid_and_recomputed(self):
        source = self.root / "run.log"
        output = self.root / "GAME_TEST_REPORT.json"
        before = gametest_report.snapshot_inputs([source])
        source.write_text("All 1 required tests passed :)\n", encoding="utf8")
        report = gametest_report.write_run_report([source], output, command=["example", "--private"],
                                                   returncode=0, before=before)
        self.assertNotIn("--private", output.read_text(encoding="utf-8"))
        schema = Path(__file__).parents[1] / "docs" / "gametest_report.schema.json"
        Draft202012Validator(json.loads(schema.read_text("utf8")), format_checker=FormatChecker()).validate(report)
        self.assertEqual(gametest_report.verify_pass(output), report)
        report["summary"]["total"] += 1
        report["content_sha256"] = gametest_report.content_hash(report)
        output.write_text(json.dumps(report), encoding="utf8")
        with self.assertRaisesRegex(gametest_report.GameTestReportError, "summary"):
            gametest_report.verify_pass(output)

    def test_empty_input_is_rejected(self):
        source = self.root / "notes.txt"
        source.write_text("no game test markers", encoding="utf-8")

        with self.assertRaisesRegex(gametest_report.GameTestReportError, "no test results"):
            gametest_report.build_report([source])

    def test_write_report_adds_content_hash_and_matches_schema(self):
        source = self.root / "gametest.json"
        source.write_text(json.dumps({"tests": [{"name": "a", "status": "passed"}]}), encoding="utf-8")
        output = self.root / "GAME_TEST_REPORT.json"

        result = gametest_report.write_report([source], output)

        self.assertEqual(result["status"], "PASS")
        self.assertRegex(result["content_sha256"], r"^[0-9a-f]{64}$")
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(saved, result)
        schema = json.loads(Path(__file__).parents[1].joinpath("docs/gametest_report.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(saved)


if __name__ == "__main__":
    unittest.main()
