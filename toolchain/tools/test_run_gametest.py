import json
import sys
import tempfile
import unittest
from pathlib import Path

import run_gametest
import gametest_report


class RunGameTestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.input = self.root / "latest.log"
        self.output = self.root / "run" / "GAME_TEST_REPORT.json"

    def tearDown(self):
        self.tmp.cleanup()

    def _command(self, code: str, *args: str) -> list[str]:
        return [sys.executable, "-c", code, *args]

    def _write_log(self, text, rc=0):
        return self._command("from pathlib import Path; import sys; "
                             "Path(sys.argv[1]).write_text(sys.argv[2], encoding='utf-8'); "
                             "sys.exit(int(sys.argv[3]))", str(self.input), text, str(rc))

    def test_runs_without_shell_and_writes_pass_report(self):
        code, report, error = run_gametest.run_gametest(
            [self.input],
            self.output,
            self._write_log("[GameTest] PASS smoke\n"),
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "PASS")
        self.assertIsNone(error)
        self.assertEqual(gametest_report.verify_pass(self.output), report)
        self.assertTrue(report["execution"]["fresh"])
        self.assertEqual(report["execution"]["returncode"], 0)

    def test_command_failure_still_produces_report_and_returns_failure(self):
        self.input.write_text("[GameTest] PASS smoke\n", encoding="utf-8")
        code, report, error = run_gametest.run_gametest(
            [self.input],
            self.output,
            self._command("raise SystemExit(7)"),
        )
        self.assertEqual(code, 7)
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("stale", error)
        self.assertFalse(report["execution"]["fresh"])
        self.assertEqual(report["execution"]["returncode"], 7)
        self.assertTrue(self.output.exists())

    def test_report_failure_returns_one_even_when_command_succeeds(self):
        code, report, error = run_gametest.run_gametest(
            [self.input],
            self.output,
            self._write_log("[GameTest] FAIL smoke: broken\n"),
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "FAIL")
        self.assertIsNone(error)

    def test_missing_input_returns_report_error(self):
        code, report, error = run_gametest.run_gametest(
            [self.input],
            self.output,
            self._command("pass"),
        )
        self.assertEqual(code, 2)
        self.assertIsNone(report)
        self.assertIn("source is missing", error)
        self.assertFalse(self.output.exists())

    def test_fresh_pass_cannot_override_a_nonzero_exit(self):
        code, report, _ = run_gametest.run_gametest(
            [self.input], self.output, self._write_log("[GameTest] PASS smoke\n", 9))
        self.assertEqual(code, 9)
        self.assertTrue(report["execution"]["fresh"])
        self.assertEqual(report["status"], "FAIL")
        with self.assertRaises(gametest_report.GameTestReportError):
            gametest_report.verify_pass(self.output)

    def test_touch_or_append_to_stale_log_is_not_evidence(self):
        old = "[GameTest] PASS obsolete\n"
        for text in (old, old+"BUILD SUCCESSFUL\n"):
            self.input.write_text(old, encoding="utf8")
            code, report, _ = run_gametest.run_gametest(
                [self.input], self.output, self._write_log(text))
            self.assertEqual(code, 1)
            self.assertFalse(report["execution"]["fresh"])
            self.assertEqual(report["status"], "FAIL")

    def test_missing_log_after_success_retires_previous_pass(self):
        run_gametest.run_gametest([self.input], self.output, self._write_log("[GameTest] PASS smoke\n"))
        self.input.unlink()
        code, report, _ = run_gametest.run_gametest([self.input], self.output, self._command("pass"))
        self.assertEqual(code, 2)
        self.assertIsNone(report)
        self.assertEqual(json.loads(self.output.read_text("utf8"))["status"], "FAIL")

    def test_empty_command_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no GameTest command"):
            run_gametest.run_gametest([self.input], self.output, [])


if __name__ == "__main__":
    unittest.main()
