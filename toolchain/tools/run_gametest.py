"""Run an external GameTest command and normalize its evidence."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

if __package__:
    from . import gametest_report
else:
    import gametest_report


def _command_arguments(command: list[str]) -> list[str]:
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        raise ValueError("no GameTest command was provided after --")
    return command


def run_gametest(
    inputs: list[str | Path],
    output: str | Path,
    command: list[str],
    *,
    cwd: str | Path | None = None,
) -> tuple[int, dict[str, object] | None, str | None]:
    """Run a command, then build a report even when the command fails.

    The returned exit code is non-zero when the command failed, report creation
    failed, or the evidence is stale, failed or skipped.
    """
    command = _command_arguments(command)
    destination = Path(output).expanduser().resolve()
    paths = [Path(p).expanduser().resolve() for p in inputs]
    if not paths or destination in paths:
        raise ValueError("provide input evidence separate from the output report")
    if destination.exists():
        # Retire the previous report before launch. A failed or interrupted run
        # must not accidentally leave a usable PASS at the chosen output path.
        previous = json.loads(destination.read_text(encoding="utf-8-sig"))
        if not isinstance(previous, dict) or previous.get("schema") != gametest_report.SCHEMA:
            raise ValueError("output already exists and is not a GameTest report")
        previous["status"] = "FAIL"
        previous.pop("execution", None)
        previous["content_sha256"] = gametest_report.content_hash(previous)
        gametest_report._save(previous, destination)
    before = gametest_report.snapshot_inputs(paths)
    try:
        completed = subprocess.run(command, cwd=cwd, check=False)
        command_code = completed.returncode
    except OSError as ex:
        command_code = 127
        command_error = f"cannot execute GameTest command: {ex}"
    else:
        command_error = None

    report = None
    report_error = command_error
    try:
        report = gametest_report.write_run_report(
            paths, destination, command=command, returncode=command_code, before=before
        )
        if not report["execution"]["fresh"] and not report_error:
            report_error = "stale GameTest evidence: use new output files for every run"
    except (gametest_report.GameTestReportError, OSError) as ex:
        report_error = str(ex)

    result = {
        "command_sha256": report["execution"]["command_sha256"] if report else None,
        "command_returncode": command_code,
        "report": str(Path(output).expanduser().resolve()),
        "report_status": report["status"] if report else None,
    }
    if report_error:
        result["report_error"] = report_error
    print(json.dumps(result, ensure_ascii=False))

    if command_code != 0:
        return command_code, report, report_error
    if report is None:
        return 2, report, report_error
    if report["status"] != "PASS" or report["summary"]["skipped"]:
        return 1, report, report_error
    return 0, report, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a GameTest command and write GAME_TEST_REPORT.json"
    )
    parser.add_argument(
        "--input",
        dest="inputs",
        action="append",
        required=True,
        help="GameTest/JUnit/JSON/log source to parse after the command finishes",
    )
    parser.add_argument("--output", required=True, help="normalized report JSON path")
    parser.add_argument("--cwd", help="working directory for the external command")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="command after --")
    args = parser.parse_args(argv)
    try:
        return run_gametest(args.inputs, args.output, args.command, cwd=args.cwd)[0]
    except (ValueError, OSError) as ex:
        parser.error(str(ex))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
