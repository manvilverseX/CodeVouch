"""Benchmark runner and summarizer for CodeVouch baselines (C13, C16)."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any


def _decimal_stats(values: list[Decimal], fmt: str = "") -> dict[str, str]:
    if not values:
        return {"median": "0", "min": "0", "max": "0"}
    return {
        "median": format(median(values), fmt),
        "min": format(min(values), fmt),
        "max": format(max(values), fmt),
    }


def summarize(runs_dir: Path) -> dict[str, Any]:
    """Read all *.jsonl files in runs_dir and produce a summary dict."""
    runs_dir = Path(runs_dir)
    mutation_records: list[dict[str, Any]] = []
    baseline_records: list[dict[str, Any]] = []

    for jsonl_file in runs_dir.glob("*.jsonl"):
        for line in jsonl_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if record.get("kind") == "mutation":
                mutation_records.append(record)
            elif "arm" in record:
                baseline_records.append(record)

    # Group baseline records by f'{arm} {module}'
    runs_summary: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, Any]] = []

    for rec in baseline_records:
        key = f"{rec['arm']} {rec['module']}"
        if key not in runs_summary:
            runs_summary[key] = {
                "runs": 0,
                "passed": 0,
                "prompt_tokens": [],
                "completion_tokens": [],
                "cost_usd": [],
                "wall_time_ms": [],
                "retry_count": [],
            }
        bucket = runs_summary[key]
        bucket["runs"] += 1
        if rec.get("status") == "passed":
            bucket["passed"] += 1
        else:
            failures.append({
                "run_id": rec["run_id"],
                "arm": rec["arm"],
                "module": rec["module"],
                "status": rec["status"],
            })
        # Collect numeric fields as Decimal
        bucket["prompt_tokens"].append(Decimal(str(rec.get("prompt_tokens", 0))))
        bucket["completion_tokens"].append(Decimal(str(rec.get("completion_tokens", 0))))
        bucket["cost_usd"].append(Decimal(str(rec.get("cost_usd", "0"))))
        bucket["wall_time_ms"].append(Decimal(str(rec.get("wall_time_ms", 0))))
        bucket["retry_count"].append(Decimal(str(rec.get("retry_count", 0))))

    # Convert collected lists to median/min/max strings
    runs_output: dict[str, Any] = {}
    for key, bucket in runs_summary.items():
        runs_output[key] = {
            "runs": bucket["runs"],
            "passed": bucket["passed"],
            "prompt_tokens": _decimal_stats(bucket["prompt_tokens"]),
            "completion_tokens": _decimal_stats(bucket["completion_tokens"]),
            "cost_usd": _decimal_stats(bucket["cost_usd"], ".6f"),
            "wall_time_ms": _decimal_stats(bucket["wall_time_ms"]),
            "retry_count": _decimal_stats(bucket["retry_count"]),
        }

    return {
        "mutation": mutation_records,
        "runs": runs_output,
        "failures": failures,
    }


def render(summary: dict[str, Any]) -> str:
    """Render summary as markdown tables."""
    lines: list[str] = []

    # Runs table
    lines.append("## Baseline Runs\n")
    lines.append("| Arm Module | Runs | Passed | Prompt Tokens (med/min/max) | Completion Tokens (med/min/max) | Cost USD (med/min/max) | Wall Time ms (med/min/max) | Retry Count (med/min/max) |")
    lines.append("|---|---:|---:|---|---|---|---|---|")
    for key in sorted(summary["runs"].keys()):
        row = summary["runs"][key]
        lines.append(
            f"| {key} | {row['runs']} | {row['passed']} | "
            f"{row['prompt_tokens']['median']}/{row['prompt_tokens']['min']}/{row['prompt_tokens']['max']} | "
            f"{row['completion_tokens']['median']}/{row['completion_tokens']['min']}/{row['completion_tokens']['max']} | "
            f"{row['cost_usd']['median']}/{row['cost_usd']['min']}/{row['cost_usd']['max']} | "
            f"{row['wall_time_ms']['median']}/{row['wall_time_ms']['min']}/{row['wall_time_ms']['max']} | "
            f"{row['retry_count']['median']}/{row['retry_count']['min']}/{row['retry_count']['max']} |"
        )

    # Failures table
    lines.append("\n## Failures\n")
    if summary["failures"]:
        lines.append("| Run ID | Arm | Module | Status |")
        lines.append("|---|---|---|---|")
        for f in summary["failures"]:
            lines.append(f"| {f['run_id']} | {f['arm']} | {f['module']} | {f['status']} |")
    else:
        lines.append("*No failures*")

    # Mutation table
    lines.append("\n## Mutation Results\n")
    if summary["mutation"]:
        lines.append("| Run ID | Module | COBOL Killed/Tested/Invalid | COBOL Kill Rate | Java Killed/Tested | Java Kill Rate |")
        lines.append("|---|---|---|---|---|---|")
        for m in summary["mutation"]:
            cobol = m.get("cobol", {})
            java = m.get("java", {})
            cobol_kt = f"{cobol.get('killed', 0)}/{cobol.get('tested', 0)}/{cobol.get('invalid', 0)}"
            java_kt = f"{java['killed']}/{java['tested']}" if java else "-"
            lines.append(
                f"| {m.get('run_id', '')} | {m.get('module', '')} | {cobol_kt} | {cobol.get('kill_rate', '')} | {java_kt} | {java.get('kill_rate', '-')} |"
            )
    else:
        lines.append("*No mutation records*")

    return "\n".join(lines)


def _replay_mode(runs_dir: Path) -> int:
    summary = summarize(runs_dir)
    total_records = len(summary["mutation"]) + sum(r["runs"] for r in summary["runs"].values())
    if total_records == 0:
        print("No records found in runs directory", file=sys.stderr)
        return 1
    print(render(summary))
    return 0


def _live_mode(
    runs_dir: Path,
    module: str,
    runs: int,
    run_id: str,
    arms: list[str],
    cases_path: Path,
) -> int:
    from eval.baselines import run_baseline

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    for arm in arms:
        for i in range(1, runs + 1):
            rid = f"{run_id}-{arm}-{i}"
            run_baseline(
                arm=arm,
                module=module,
                run_id=rid,
                cases=cases,
                runs_dir=runs_dir,
            )

    summary = summarize(runs_dir)
    print(render(summary))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run or replay CodeVouch benchmarks")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--replay", action="store_true", help="Read existing runs and render summary")
    group.add_argument("--live", action="store_true", help="Run live baselines and render summary")

    from eval.baselines import REPO_ROOT, RUNS_DIR as DEFAULT_RUNS_DIR
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR, help="Directory containing *.jsonl run files")

    # Live-only args
    parser.add_argument("--module", default="INTCALC", help="COBOL module name (live mode)")
    parser.add_argument("--runs", type=int, default=3, help="Number of runs per arm (live mode)")
    parser.add_argument("--run-id", help="Base run ID prefix (required for live mode)")
    parser.add_argument("--arms", default="B0,B1", help="Comma-separated arms (live mode)")
    parser.add_argument("--cases", type=Path, default=REPO_ROOT / "eval/mutants/INTCALC/cases.json", help="Path to cases JSON (live mode)")

    args = parser.parse_args(argv)

    if args.replay:
        return _replay_mode(args.runs_dir)

    # Live mode validation
    if not args.run_id:
        parser.error("--run-id is required for --live mode")
    arms = [a.strip().upper() for a in args.arms.split(",") if a.strip()]
    return _live_mode(args.runs_dir, args.module, args.runs, args.run_id, arms, args.cases)


if __name__ == "__main__":
    raise SystemExit(main())
