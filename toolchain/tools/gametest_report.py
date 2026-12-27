"""Normalize GameTest and CI results into a portable release artifact."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "mc-factory.gametest-report.v1"
_STATUS = {"pass": "PASS", "passed": "PASS", "success": "PASS", "successful": "PASS", "ok": "PASS", "true": "PASS", "fail": "FAIL", "failed": "FAIL", "failure": "FAIL", "error": "FAIL", "errored": "FAIL", "false": "FAIL", "skip": "SKIP", "skipped": "SKIP", "ignored": "SKIP", "pending": "SKIP"}
_MARKER_RE = re.compile(r"\[GameTest\]\s+(?P<status>PASS|FAIL|SKIP)\s+(?P<body>.+?)\s*$", re.IGNORECASE)
_SERVER_PREFIX = r"(?:^\s*|\[[a-z0-9._/]*GameTestServer/?\]:\s*)"
_PASSED = re.compile(_SERVER_PREFIX + r"All (\d+) required tests passed(?:\s*:\))?\s*$", re.I)
_FAILED = re.compile(_SERVER_PREFIX + r"(\d+) (required|optional) tests failed(?:\s*:\()?\s*$", re.I)
_DURATION_RE = re.compile(r"(?:^|\s)duration\s*=\s*(?P<value>\d+(?:\.\d+)?)\s*ms\b", re.IGNORECASE)
_REASON_RE = re.compile(r"(?:^|\s)(?:reason|message|error)\s*=\s*(?P<value>.+?)\s*$", re.IGNORECASE)


class GameTestReportError(ValueError):
    """Raised when source evidence cannot be converted into a report."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def content_hash(data: dict[str, Any]) -> str:
    value = dict(data)
    value.pop("content_sha256", None)
    return hashlib.sha256(_canonical(value)).hexdigest()


def _status(value: Any) -> str | None:
    if isinstance(value, bool):
        return "PASS" if value else "FAIL"
    if isinstance(value, str):
        return _STATUS.get(value.strip().lower())
    return None


def _duration_ms(value: Any, *, seconds: bool = False) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    if seconds:
        number *= 1000
    return int(round(number))


def _message(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("message") or value.get("reason") or value.get("detail") or value.get("error")
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _test(name: Any, status: Any, *, source: str, duration_ms: int | None = None, message: Any = None) -> dict[str, Any]:
    normalized_status = _status(status)
    if normalized_status is None:
        raise GameTestReportError(f"unknown test status for {name!r}: {status!r}")
    text = str(name).strip() if name is not None else ""
    if not text:
        raise GameTestReportError("test result has no name")
    result: dict[str, Any] = {"name": text, "status": normalized_status, "source": source}
    if duration_ms is not None:
        result["duration_ms"] = duration_ms
    normalized_message = _message(message)
    if normalized_message:
        result["message"] = normalized_message
    return result


def _json_records(value: Any) -> list[dict[str, Any]]:
    records = value
    if isinstance(value, dict):
        records = next((value[k] for k in ("tests", "results", "testResults", "test_results", "cases")
                        if isinstance(value.get(k), list)), [])
    if not isinstance(records, list) or not all(isinstance(row, dict) for row in records):
        raise GameTestReportError("expected a JSON array of test records")
    return records


def _check_totals(summary, expected: dict[str, int]) -> None:
    for key, number in expected.items():
        if key in summary and str(summary[key]) != str(number):
            raise GameTestReportError(f"inconsistent {key} count in test report")


def _parse_json(path: Path) -> list[dict[str, Any]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as ex:
        raise GameTestReportError(f"cannot read JSON report {path}: {ex}") from ex
    if isinstance(value, dict) and value.get("schema") == SCHEMA:
        raise GameTestReportError("provide original evidence, not a normalized GameTest report")
    records = _json_records(value)
    tests = []
    for record in records:
        name = record.get("name") or record.get("test") or record.get("id") or record.get("displayName")
        raw_status = next((record[k] for k in ("status", "result", "outcome")
                           if record.get(k) is not None), None)
        if raw_status is None:
            for key in ("passed", "success", "ok"):
                if key in record:
                    raw_status = record[key]
                    break
        duration = record.get("duration_ms")
        if duration is None:
            duration = record.get("durationMs")
        if duration is None:
            duration = record.get("duration")
        tests.append(_test(name, raw_status, source=str(path), duration_ms=_duration_ms(duration), message=record.get("message") or record.get("error") or record.get("reason")))
    if isinstance(value, dict):
        if "status" in value and _status(value["status"]) != "PASS" and all(
                item["status"] == "PASS" for item in tests):
            raise GameTestReportError("JSON status contradicts passing tests")
        if isinstance(value.get("summary"), dict):
            _check_totals(value["summary"], {
                "total": len(tests),
                "passed": sum(t["status"] == "PASS" for t in tests),
                "failed": sum(t["status"] == "FAIL" for t in tests),
                "skipped": sum(t["status"] == "SKIP" for t in tests),
            })
    return tests


def _parse_junit(path: Path) -> list[dict[str, Any]]:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as ex:
        raise GameTestReportError(f"cannot read JUnit XML report {path}: {ex}") from ex
    for suite in root.iter():
        if suite.tag.rsplit("}", 1)[-1] in {"testsuite", "testsuites"}:
            tags = [el.tag.rsplit("}", 1)[-1] for el in suite.iter()]
            _check_totals(suite.attrib, {"tests": tags.count("testcase"),
                                       "errors": tags.count("error"),
                                       "failures": tags.count("failure"),
                                       "skipped": tags.count("skipped")})
    cases = [element for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "testcase"]
    tests = []
    for case in cases:
        name = case.attrib.get("name", "")
        classname = case.attrib.get("classname", "").strip()
        full_name = f"{classname}.{name}" if classname and name else name or classname
        children = {element.tag.rsplit("}", 1)[-1]: element for element in case}
        failure = children.get("failure")
        if failure is None:
            failure = children.get("error")
        skipped = children.get("skipped")
        if failure is not None:
            status = "FAIL"
            message = (failure.text or "").strip() or failure.attrib.get("message")
        elif skipped is not None:
            status = "SKIP"
            message = skipped.attrib.get("message") or skipped.attrib.get("reason") or (skipped.text or "").strip()
        else:
            status = "PASS"
            message = None
        tests.append(_test(full_name, status, source=str(path), duration_ms=_duration_ms(case.attrib.get("time"), seconds=True), message=message))
    return tests


def _parse_log(path: Path) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError as ex:
        raise GameTestReportError(f"cannot read log {path}: {ex}") from ex
    tests = []
    totals = []
    failed_build = None
    for line in lines:
        # The vanilla 1.21.1 server only names failures. Keep the summary as
        # one suite record rather than inventing names for individual tests.
        passed = _PASSED.search(line)
        failed = _FAILED.search(line)
        if passed:
            totals.append(int(passed.group(1)))
            continue
        if line.startswith("BUILD FAILED"):
            failed_build = line
            continue
        if failed:
            tests.append(_test("NeoForge GameTest", "FAIL", source=str(path), message=line))
            continue
        marker = _MARKER_RE.search(line)
        if not marker:
            continue
        status = marker.group("status")
        body = marker.group("body").strip()
        duration_match = _DURATION_RE.search(body)
        duration = _duration_ms(duration_match.group("value")) if duration_match else None
        if duration_match:
            body = (body[:duration_match.start()] + body[duration_match.end():]).strip()
        if ":" in body:
            name, message = body.split(":", 1)
            name, message = name.strip(), message.strip()
        else:
            name = body
            reason_match = _REASON_RE.search(body)
            if reason_match:
                message = reason_match.group("value").strip()
                name = body[:reason_match.start()].strip()
            else:
                message = None
        tests.append(_test(name, status, source=str(path), duration_ms=duration, message=message))
    if failed_build and not any(t["status"] == "FAIL" for t in tests):
        tests.append(_test("Gradle", "FAIL", source=str(path), message=failed_build))
    if totals:
        if len(totals) != 1 or not totals[0]:
            raise GameTestReportError("ambiguous or empty GameTest server result")
        if not tests:
            tests.append(_test("NeoForge GameTest", "PASS", source=str(path),
                               message=f"All {totals[0]} required tests passed"))
    return tests


def _format_for(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".xml", ".junit"}:
        return "junit"
    if suffix == ".json":
        return "json"
    return "log"


def _parse_source(path: Path) -> tuple[str, list[dict[str, Any]]]:
    if not path.is_file():
        raise GameTestReportError(f"source is missing: {path}")
    format_name = _format_for(path)
    parser = {"junit": _parse_junit, "json": _parse_json, "log": _parse_log}[format_name]
    return format_name, parser(path)


def _label(path: Path, base: Path | None) -> str:
    return path.relative_to(base).as_posix() if base and path.is_relative_to(base) else str(path)


def build_report(paths: Iterable[str | Path], *, base: Path | None = None) -> dict[str, Any]:
    source_paths = [Path(path).expanduser().resolve() for path in paths]
    if not source_paths:
        raise GameTestReportError("no input sources")
    tests: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    for path in source_paths:
        if not path.is_file():
            raise GameTestReportError(f"source is missing: {path}")
        digest = _sha256(path)
        format_name, parsed = _parse_source(path)
        if digest != _sha256(path):
            raise GameTestReportError(f"source changed during read: {path}")
        label = _label(path, base)
        for record in parsed:
            record["source"] = label
        tests.extend(parsed)
        sources.append({"path": label, "format": format_name, "sha256": digest, "tests": len(parsed)})
    if not tests:
        raise GameTestReportError("no test results found in input sources")
    summary = {
        "total": len(tests),
        "passed": sum(item["status"] == "PASS" for item in tests),
        "failed": sum(item["status"] == "FAIL" for item in tests),
        "skipped": sum(item["status"] == "SKIP" for item in tests),
    }
    if summary["failed"]:
        overall = "FAIL"
    elif summary["passed"]:
        overall = "PASS"
    else:
        overall = "SKIP"
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "status": overall,
        "summary": summary,
        "sources": sources,
        "tests": tests,
    }
    report["content_sha256"] = content_hash(report)
    return report


def _save(report: dict[str, Any], destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        except BaseException:
            tmp.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return report


def write_report(paths: Iterable[str | Path], output: str | Path) -> dict[str, Any]:
    """Import existing evidence for inspection. No execution proof is implied."""
    destination = Path(output).expanduser().resolve()
    paths = [Path(p).expanduser().resolve() for p in paths]
    if destination in paths:
        raise GameTestReportError("GameTest report cannot overwrite input evidence")
    return _save(build_report(paths, base=destination.parent), destination)


def snapshot_inputs(paths: Iterable[str | Path]) -> dict[Path, tuple[int, str] | None]:
    """Capture input content before launch. Touching an old log is not a new run."""
    result = {}
    for name in paths:
        path = Path(name).expanduser().resolve()
        result[path] = (path.stat().st_size, _sha256(path)) if path.exists() else None
    return result


def _fresh(path: Path, previous: tuple[int, str] | None) -> bool:
    if not previous or previous[0] == 0:
        return True
    # Reject append-only logs: their old prefix can contain a previous PASS.
    size, old = previous
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while size:
            chunk = f.read(min(size, 1 << 20))
            if not chunk:
                return True
            digest.update(chunk)
            size -= len(chunk)
    return digest.hexdigest() != old


def write_run_report(paths: Iterable[str | Path], output: str | Path, *, command,
                     returncode: int, before: dict[Path, tuple[int, str] | None]) -> dict[str, Any]:
    paths = [Path(p).expanduser().resolve() for p in paths]
    destination = Path(output).expanduser().resolve()
    if not command or type(returncode) is not int or set(paths) != set(before) or destination in paths:
        raise GameTestReportError("invalid GameTest command, source snapshot or output")
    report = build_report(paths, base=destination.parent)
    fresh = all(_fresh(p, before[p]) for p in paths)
    report["execution"] = {
        "command_sha256": hashlib.sha256(_canonical({"argv": list(map(str, command))})).hexdigest(),
        "returncode": returncode,
        "fresh": fresh,
    }
    if (returncode != 0 or not fresh or not all(x["tests"] for x in report["sources"])
            or (report["summary"]["passed"] and report["summary"]["skipped"])):
        report["status"] = "FAIL"
    report["content_sha256"] = content_hash(report)
    return _save(report, destination)


def verify_pass(path: str | Path) -> dict[str, Any]:
    """Replay original evidence. A status field or an imported log is insufficient."""
    path = Path(path).expanduser().resolve()
    try:
        report = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(report, dict) or report.get("status") != "PASS":
            raise GameTestReportError("GameTest report status must be PASS")
        if report.get("content_sha256") != content_hash(report):
            raise GameTestReportError("GameTest report content hash mismatch")
        run = report.get("execution")
        if (not isinstance(run, dict) or set(run) != {"command_sha256", "returncode", "fresh"}
                or run.get("fresh") is not True
                or type(run.get("returncode")) is not int or run["returncode"] != 0
                or not re.fullmatch("[0-9a-f]{64}", run.get("command_sha256", ""))):
            raise GameTestReportError("fresh GameTest evidence and a successful command are required")
        generated = dt.datetime.fromisoformat(report["generated_at"])
        if generated.tzinfo is None:
            raise GameTestReportError("invalid GameTest timestamp")
        files = [path.parent / entry["path"] for entry in report["sources"]]
        replay = build_report(files, base=path.parent)
        if (replay["status"] != "PASS" or replay["summary"]["skipped"]
                or not all(s["tests"] for s in replay["sources"])):
            raise GameTestReportError("all GameTest inputs must pass without skips")
        replay.update(generated_at=report["generated_at"], execution=run)
        if content_hash(replay) != report["content_sha256"]:
            raise GameTestReportError("GameTest evidence changed or summary does not match")
        return report
    except GameTestReportError:
        raise
    except (OSError, TypeError, KeyError, ValueError) as ex:
        raise GameTestReportError(f"invalid GameTest evidence: {ex}") from ex


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize GameTest, JUnit, JSON, or log evidence into GAME_TEST_REPORT.json")
    parser.add_argument("inputs", nargs="+", help="GameTest/JUnit/JSON/log source files")
    parser.add_argument("--output", required=True, help="output JSON report path")
    args = parser.parse_args(argv)
    try:
        report = write_report(args.inputs, args.output)
    except (GameTestReportError, OSError) as ex:
        print(f"gametest_report: {ex}", file=sys.stderr)
        return 2
    print(json.dumps({"report": str(Path(args.output).expanduser().resolve()), "status": report["status"], "tests": report["summary"]["total"]}, ensure_ascii=False))
    return 1 if report["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
