"""End-to-end demo with synthetic data in a fresh temporary directory."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    work = Path(tempfile.mkdtemp(prefix="echo-token-demo-"))
    database = work / "demo.db"
    output = work / "report"

    def cli(*args):
        result = subprocess.run([sys.executable, "-m", "echo_token", "--db", str(database), *args],
                                cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                env=__import__("os").environ | {"PYTHONIOENCODING": "utf-8"})
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        return json.loads(result.stdout)

    cli("init")
    first = cli("ingest", str(ROOT / "examples" / "day.jsonl"), "--format", "generic")
    repeated = cli("ingest", str(ROOT / "examples" / "day.jsonl"), "--format", "generic")
    cli("report", "--date", "2026-12-02", "--tz", "Asia/Shanghai", "--project", "demo-film",
        "--out", str(output), "--max-chars", "12000")
    report = json.loads((output / "daily.json").read_text(encoding="utf-8"))
    assert report["coverage"]["event_count"] == 15, "duplicate import changed event count"
    assert report["metrics"]["observed_token_increments"]["input_tokens"] == 2400
    assert report["metrics"]["observed_token_increments"]["output_tokens"] == 600
    assert len(report["conflict_candidates"]) == 1
    assert report["conflict_candidates"][0]["key"] == "aspect_ratio"
    assert len((output / "context.json").read_text(encoding="utf-8")) <= 12000
    json.loads((output / "context.json").read_text(encoding="utf-8"))
    print(json.dumps({"synthetic_demo": True, "checks": "passed", "first_import": first,
                      "repeat_import": repeated, "output": str(output),
                      "note": "All records and usage figures are fictional test data."}, indent=2))


if __name__ == "__main__":
    main()
