"""Run one explicit collection/report cycle. No background scheduling or network."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import sys
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from echo_token.adapters import read_events
from echo_token.models import timezone_for
from echo_token.privacy import redact
from echo_token.report import build_report, write_report
from echo_token.store import Store


def resolve_path(value, base):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("configuration paths must be nonempty strings")
    path = Path(value).expanduser()
    return path if path.is_absolute() else base / path


def run(config_path, day=None):
    config_path = Path(config_path).resolve()
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("configuration must be a JSON object")
    sources = config.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("configuration needs at least one explicitly selected source")
    zone_name = config.get("timezone", "Asia/Shanghai")
    if not isinstance(zone_name, str) or not zone_name.strip():
        raise ValueError("timezone must be a nonempty string")
    report_project = config.get("report_project")
    if report_project is not None and (not isinstance(report_project, str) or not report_project.strip()):
        raise ValueError("report_project must be a nonempty string or null")
    date_text = day or datetime.now(timezone_for(zone_name)).date().isoformat()
    datetime.strptime(date_text, "%Y-%m-%d")
    budget = config.get("max_chars", 12000)
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1024:
        raise ValueError("max_chars must be an integer of at least 1024")
    base = config_path.parent
    database = resolve_path(config.get("database", "~/.echo-token/echo.db"), base)
    output = resolve_path(config.get("reports", "~/.echo-token/reports"), base) / date_text
    selected = []
    for source in sources:
        if (not isinstance(source, dict) or not isinstance(source.get("format"), str)
                or source["format"] not in {"generic", "codex"}):
            raise ValueError("each source needs path and format (generic or codex)")
        if source.get("project") is not None and (not isinstance(source["project"], str) or not source["project"].strip()):
            raise ValueError("source project must be a nonempty string or null")
        path = resolve_path(source.get("path"), base)
        if not path.is_file():
            raise ValueError("a selected source file is unavailable; no report was generated")
        selected.append((source, path))
    collection = []
    with Store(database) as store:
        # Each file is atomic. Successful earlier files stay imported if a later
        # file fails; retrying the same cycle is safe because imports are idempotent.
        for source, path in selected:
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                result = store.ingest(read_events(path, source["format"], source.get("project")))
            collection.append({"source": path.name, "format": source["format"], **result,
                               "warnings": sorted(set(str(item.message) for item in captured))})
        report = build_report(store, date_text, zone_name, report_project)
        files = write_report(report, output, budget)
    manifest = output / "collection.json"
    manifest.write_text(json.dumps(redact({"date": date_text, "sources": collection}),
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        manifest.chmod(0o600)
    except OSError:
        pass
    return {"date": date_text, "output": str(output), "files": files,
            "collection_manifest": str(manifest), "sources": collection}


def main():
    parser = argparse.ArgumentParser(description="Run one Echo Token collection/report cycle")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--date", help="YYYY-MM-DD; defaults to today in the configured timezone")
    args = parser.parse_args()
    try:
        print(json.dumps(redact(run(args.config, args.date)), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error) as exc:
        print("daily: " + redact(str(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
