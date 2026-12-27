"""Build a safe, format-aware manifest for PMX and VMD source packages."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import struct
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

if __package__:
    from . import source_audit
    from .pmx_reader import parse_pmx as _parse_pmx
    from .vmd_reader import parse_vmd as _parse_vmd
else:
    import source_audit
    from pmx_reader import parse_pmx as _parse_pmx
    from vmd_reader import parse_vmd as _parse_vmd

SCHEMA = "mc-factory.model-manifest.v1"


def _canonical(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def content_hash(data: dict[str, Any]) -> str:
    value = dict(data)
    value.pop("content_sha256", None)
    return hashlib.sha256(_canonical(value)).hexdigest()


def _empty_totals() -> dict[str, int]:
    return {
        "model_files": 0,
        "motion_files": 0,
        "vertices": 0,
        "triangles": 0,
        "materials": 0,
        "morphs": 0,
        "bones": 0,
        "ik_constraints": 0,
        "rigid_bodies": 0,
        "joints": 0,
        "motion_records": 0,
        "animation_tracks": 0,
    }


def build_manifest(source: str | Path) -> dict[str, Any]:
    source_path = Path(source).expanduser().resolve()
    data_by_path = {}
    audit = source_audit.audit(source_path, models=data_by_path)
    files = []
    totals = _empty_totals()
    warnings = []
    model_kinds = {"pmx", "pmd", "vmd"}

    for entry in audit["entries"]:
        if entry["kind"] not in model_kinds:
            continue
        record: dict[str, Any] = {
            "path": entry["path"],
            "kind": entry["kind"],
            "size": entry["size"],
            "sha256": entry["sha256"],
        }
        if entry["kind"] == "pmd":
            record["parse_status"] = "unsupported"
            record["message"] = "PMD parsing is not implemented by this bridge"
            warnings.append(f"unsupported PMD file: {entry['path']}")
            files.append(record)
            continue
        try:
            stats = _parse_pmx(data_by_path[entry["path"]], entry["path"]) if entry["kind"] == "pmx" else _parse_vmd(data_by_path[entry["path"]], entry["path"])
        except (KeyError, ValueError, OverflowError, struct.error) as ex:
            record["parse_status"] = "error"
            record["message"] = str(ex)
            warnings.append(str(ex))
        else:
            record["parse_status"] = "ok"
            record["stats"] = stats
            totals["model_files"] += int(entry["kind"] == "pmx")
            totals["motion_files"] += int(entry["kind"] == "vmd")
            for key in totals:
                if key in stats:
                    totals[key] += int(stats[key])
        files.append(record)

    for issue_key in ("invalid_paths", "duplicate_paths", "duplicate_names", "missing_textures"):
        if audit[issue_key]:
            warnings.append(f"source audit issue: {issue_key}")

    manifest: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source": audit["source"],
        "source_kind": audit["source_kind"],
        "source_sha256": audit["source_sha256"],
        "audit": {
            "invalid_paths": audit["invalid_paths"],
            "duplicate_paths": audit["duplicate_paths"],
            "duplicate_names": audit["duplicate_names"],
            "missing_textures": audit["missing_textures"],
        },
        "files": files,
        "totals": totals,
        "warnings": sorted(set(warnings), key=str.casefold),
    }
    manifest["content_sha256"] = content_hash(manifest)
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="model_manifest")
    parser.add_argument("source", help="PMX/VMD source directory or ZIP")
    parser.add_argument("--output", required=True, help="output model_manifest.json path")
    parser.add_argument("--strict", action="store_true", help="return 2 for audit issues or parse failures")
    args = parser.parse_args(argv)
    try:
        manifest = build_manifest(args.source)
        output = Path(args.output).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"manifest": str(output), "files": len(manifest["files"]), "warnings": len(manifest["warnings"])}, ensure_ascii=False))
        parse_errors = any(item.get("parse_status") != "ok" for item in manifest["files"])
        audit_issues = any(manifest["audit"].values())
        return 2 if args.strict and (parse_errors or audit_issues) else 0
    except (OSError, ValueError, zipfile.BadZipFile) as ex:
        print(json.dumps({"error": str(ex)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())