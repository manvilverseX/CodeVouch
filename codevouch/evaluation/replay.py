"""Offline benchmark replay reusing repo `eval.run_benchmark` when present."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from codevouch.exceptions import ConfigurationError


def replay_benchmark(runs_dir: str | Path) -> dict[str, Any]:
    """Recompute benchmark summary tables strictly from recorded JSONL files (offline)."""
    target = Path(runs_dir)
    if not target.is_dir():
        raise ConfigurationError(f"Benchmark runs directory not found: {target}", code="RUNS_DIR_NOT_FOUND")

    try:
        from eval.run_benchmark import render, summarize

        summary = summarize(target)
        total = len(summary["mutation"]) + sum(r["runs"] for r in summary["runs"].values())
        if total == 0:
            raise ConfigurationError(f"No benchmark JSONL records found in {target}.", code="EMPTY_RUNS_DIR")
        return {
            "source": "eval.run_benchmark",
            "mode": "replay_only",
            "runs_dir": str(target),
            "summary": summary,
            "markdown": render(summary),
        }
    except ImportError:
        pass

    # Standalone fallback when installed as a wheel outside the repository.
    records: list[dict[str, Any]] = []
    mutation: list[dict[str, Any]] = []
    for path in sorted(target.glob("*.jsonl")):
        if path.name == "acceptance.jsonl":
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if item.get("kind") == "mutation":
                mutation.append(item)
            elif "arm" in item:
                records.append(item)
    if not records and not mutation:
        raise ConfigurationError(f"No benchmark JSONL records found in {target}.", code="EMPTY_RUNS_DIR")

    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        grouped.setdefault(f"{rec['arm']} {rec['module']}", []).append(rec)
    rows: dict[str, Any] = {}
    md_lines = [
        "| Arm Module | Runs | Passed |",
        "|---|---:|---:|",
    ]
    for key in sorted(grouped):
        items = grouped[key]
        passed = sum(1 for r in items if r.get("status") == "passed")
        rows[key] = {"runs": len(items), "passed": passed}
        md_lines.append(f"| {key} | {len(items)} | {passed} |")
    return {
        "source": "codevouch.evaluation.replay",
        "mode": "replay_only",
        "runs_dir": str(target),
        "summary": {"scored_runs": len(records), "runs": rows, "mutation": mutation},
        "markdown": "\n".join(md_lines) + "\n",
    }
