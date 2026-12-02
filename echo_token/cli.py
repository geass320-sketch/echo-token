"""Minimal command-line interface. Selected files only; no network or discovery."""

import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import warnings

from . import __version__
from .adapters import read_events
from .models import EchoError
from .privacy import redact
from .report import build_report, write_report
from .store import Store


def parser():
    root = argparse.ArgumentParser(prog="echo-token", description="词源回声：本地证据日报与经验回流")
    root.add_argument("--version", action="version", version=__version__)
    root.add_argument("--db", default=os.environ.get("ECHO_TOKEN_DB", str(Path.home() / ".echo-token" / "echo.db")),
                      help="private SQLite database (place before the command)")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="initialize a private local database")
    ingest = commands.add_parser("ingest", help="atomically import one selected JSONL file")
    ingest.add_argument("file", type=Path)
    ingest.add_argument("--format", choices=["generic", "codex"], required=True)
    ingest.add_argument("--project", help="fallback/explicit project for the input adapter")
    report = commands.add_parser("report", help="write daily.md, daily.json, podcast.md and bounded context.json")
    report.add_argument("--date", required=True)
    report.add_argument("--tz", default="Asia/Shanghai")
    report.add_argument("--project")
    report.add_argument("--out", required=True, type=Path)
    report.add_argument("--max-chars", type=int, default=12000, help="context.json character ceiling, not token estimate")
    report.add_argument("--since", help="include only events after this timezone-aware timestamp in context.json; full report unchanged")
    lesson = commands.add_parser("lesson", help="explicitly validated and approved reusable experience")
    actions = lesson.add_subparsers(dest="action", required=True)
    propose = actions.add_parser("propose")
    propose.add_argument("--text", required=True)
    propose.add_argument("--project", required=True)
    propose.add_argument("--evidence", action="append", required=True, help="repeat for multiple imported event IDs")
    propose.add_argument("--tag", action="append", default=[])
    propose.add_argument("--scope", choices=["project", "global"], default="project")
    validate = actions.add_parser("validate")
    validate.add_argument("id")
    validate.add_argument("--evidence", action="append", required=True)
    validate.add_argument("--by", required=True)
    approve = actions.add_parser("approve")
    approve.add_argument("id")
    approve.add_argument("--by", required=True)
    retrieve = actions.add_parser("retrieve")
    retrieve.add_argument("--project", required=True)
    retrieve.add_argument("--query", default="")
    retrieve.add_argument("--include-global", action="store_true")
    retrieve.add_argument("--limit", type=int, default=5)
    outcome = actions.add_parser("outcome")
    outcome.add_argument("id")
    outcome.add_argument("--project", required=True)
    outcome.add_argument("--evidence", action="append", required=True)
    outcome.add_argument("--result", choices=["helped", "neutral", "failed"], required=True)
    outcome.add_argument("--by", default="local")
    revoke = actions.add_parser("revoke")
    revoke.add_argument("id")
    revoke.add_argument("--reason", required=True)
    revoke.add_argument("--by", required=True)
    show = actions.add_parser("show")
    show.add_argument("id")
    return root


def run(args):
    with Store(args.db) as store:
        if args.command == "init":
            return {"database": str(store.path), "schema_version": 1, "version": __version__}
        if args.command == "ingest":
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                result = store.ingest(read_events(args.file, args.format, args.project))
            result["warnings"] = list(dict.fromkeys(str(w.message) for w in captured))
            return result
        if args.command == "report":
            report = build_report(store, args.date, args.tz, args.project)
            files = write_report(report, args.out, args.max_chars, args.since)
            return {"files": files, "coverage": report["coverage"]}
        if args.action == "propose":
            return store.propose(args.text, args.project, args.evidence, args.tag, args.scope)
        if args.action == "validate":
            return store.validate_lesson(args.id, args.evidence, args.by)
        if args.action == "approve":
            return store.approve(args.id, args.by)
        if args.action == "retrieve":
            return store.retrieve(args.project, args.query, args.include_global, args.limit)
        if args.action == "outcome":
            return store.outcome(args.id, args.project, args.evidence, args.result, args.by)
        if args.action == "revoke":
            return store.revoke(args.id, args.reason, args.by)
        return store.lesson(args.id)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
        print(json.dumps(redact(result), ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (EchoError, ValueError, OSError, sqlite3.Error) as exc:
        print(f"echo-token: {redact(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
