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

    for jsonl_file in sorted(runs_dir.glob("*.jsonl")):
        if jsonl_file.name == "acceptance.jsonl":
            continue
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
                "rollback_count": [],
                "heldout_matched_counts": [],
                "heldout_total": 0,
            }
        bucket = runs_summary[key]
        bucket["runs"] += 1
        status = rec.get("status")
        if status == "passed":
            bucket["passed"] += 1
        else:
            error = rec.get("error", "")
            first_line = error.split("\n")[0] if error else ""
            detail = first_line.replace("|", "/")[:120]
            failures.append({
                "run_id": rec["run_id"],
                "arm": rec["arm"],
                "module": rec["module"],
                "status": status,
                "detail": detail,
            })

        # Check for repair_escalated on passed runs
        if status == "passed" and rec.get("repair_status") == "escalated":
            error = rec.get("error", "")
            first_line = error.split("\n")[0] if error else ""
            detail = first_line.replace("|", "/")[:120]
            failures.append({
                "run_id": rec["run_id"],
                "arm": rec["arm"],
                "module": rec["module"],
                "status": "repair_escalated",
                "detail": detail,
            })

        # Collect numeric fields as Decimal
        bucket["prompt_tokens"].append(Decimal(str(rec.get("prompt_tokens", 0))))
        bucket["completion_tokens"].append(Decimal(str(rec.get("completion_tokens", 0))))
        bucket["cost_usd"].append(Decimal(str(rec.get("cost_usd", "0"))))
        bucket["wall_time_ms"].append(Decimal(str(rec.get("wall_time_ms", 0))))
        bucket["retry_count"].append(Decimal(str(rec.get("retry_count", 0))))
        bucket["rollback_count"].append(Decimal(str(rec.get("rollback_count", 0))))

        # Held-out tracking
        heldout = rec.get("heldout")
        if heldout:
            total = len(heldout)
            if total > bucket["heldout_total"]:
                bucket["heldout_total"] = total
            matched = sum(1 for h in heldout if h.get("verdict") == "match")
            bucket["heldout_matched_counts"].append(matched)

    # Convert collected lists to median/min/max strings
    runs_output: dict[str, Any] = {}
    for key, bucket in runs_summary.items():
        matched = [Decimal(n) for n in bucket["heldout_matched_counts"]]
        runs_output[key] = {
            "runs": bucket["runs"],
            "passed": bucket["passed"],
            "prompt_tokens": _decimal_stats(bucket["prompt_tokens"]),
            "completion_tokens": _decimal_stats(bucket["completion_tokens"]),
            "cost_usd": _decimal_stats(bucket["cost_usd"], ".6f"),
            "wall_time_ms": _decimal_stats(bucket["wall_time_ms"]),
            "retry_count": _decimal_stats(bucket["retry_count"]),
            "rollback_count": _decimal_stats(bucket["rollback_count"]),
            "heldout_total": bucket["heldout_total"],
            "heldout_matched": _decimal_stats(matched) if matched else None,
        }

    return {
        "mutation": mutation_records,
        "runs": runs_output,
        "failures": failures,
        "scored_runs": sum(1 for rec in baseline_records if rec.get("heldout")),
    }


def render(summary: dict[str, Any]) -> str:
    """Render summary as markdown tables."""
    lines: list[str] = []

    # Runs table
    lines.append("## Baseline Runs\n")
    lines.append("| Arm Module | Runs | Passed | Held-Out Matched (med/min/max of total) | Prompt Tokens (med/min/max) | Completion Tokens (med/min/max) | Cost USD (med/min/max) | Wall Time ms (med/min/max) | Retry Count (med/min/max) | Rollbacks (med/min/max) |")
    lines.append("|---|---:|---:|---|---|---|---|---|---|---|")
    for key in sorted(summary["runs"].keys()):
        row = summary["runs"][key]
        heldout_matched = row["heldout_matched"]
        if heldout_matched is not None:
            heldout_str = f"{heldout_matched['median']}/{heldout_matched['min']}/{heldout_matched['max']} of {row['heldout_total']}"
        else:
            heldout_str = "-"
        lines.append(
            f"| {key} | {row['runs']} | {row['passed']} | {heldout_str} | "
            f"{row['prompt_tokens']['median']}/{row['prompt_tokens']['min']}/{row['prompt_tokens']['max']} | "
            f"{row['completion_tokens']['median']}/{row['completion_tokens']['min']}/{row['completion_tokens']['max']} | "
            f"{row['cost_usd']['median']}/{row['cost_usd']['min']}/{row['cost_usd']['max']} | "
            f"{row['wall_time_ms']['median']}/{row['wall_time_ms']['min']}/{row['wall_time_ms']['max']} | "
            f"{row['retry_count']['median']}/{row['retry_count']['min']}/{row['retry_count']['max']} | "
            f"{row['rollback_count']['median']}/{row['rollback_count']['min']}/{row['rollback_count']['max']} |"
        )

    # Failures table
    lines.append("\n## Failures\n")
    if summary["failures"]:
        lines.append("| Run ID | Arm | Module | Status | Detail |")
        lines.append("|---|---|---|---|---|")
        for f in summary["failures"]:
            detail = f.get("detail", "")
            lines.append(f"| {f['run_id']} | {f['arm']} | {f['module']} | {f['status']} | {detail} |")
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


def render_human_acceptance(runs_dir: Path, ledger_path: Path | None = None, *, artifacts_dir: Path | None = None) -> str:
    """Render automatic parity alongside human-accepted parity (matched/total for accepted runs only)."""
    from eval.acceptance import load_acceptance_records, verify_acceptance_record

    records = {r["run_id"]: r for r in load_acceptance_records(ledger_path or (runs_dir / "acceptance.jsonl"))}
    art_root = artifacts_dir or (runs_dir / "artifacts")

    raw_recs: list[dict[str, Any]] = []
    for p in sorted(runs_dir.glob("*.jsonl")):
        if p.name == "acceptance.jsonl":
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if "arm" in r:
                    raw_recs.append(r)

    lines = ["## Human-Accepted Parity\n"]
    lines.append("| Arm Module | Automatic Parity | Human-Accepted Parity | Accepted | Rejected | Not Reviewed |")
    lines.append("|---|---:|---|---:|---:|---:|")
    by_key: dict[str, list[dict[str, Any]]] = {}
    for r in raw_recs:
        by_key.setdefault(f"{r['arm']} {r['module']}", []).append(r)
    for k in sorted(by_key):
        items = by_key[k]
        auto_matched = sum(int(r.get("heldout_matched", 0)) for r in items)
        auto_total = sum(int(r.get("heldout_total", 0)) for r in items)
        acc = rej = not_rev = 0
        acc_matched = acc_total = 0
        for r in items:
            rec = records.get(r["run_id"])
            java_path = art_root / r["run_id"] / "final_translation.java"
            if rec is None or not verify_acceptance_record(rec, java_path):
                not_rev += 1
            elif rec.get("all_accepted"):
                acc += 1
                acc_matched += int(r.get("heldout_matched", 0))
                acc_total += int(r.get("heldout_total", 0))
            else:
                rej += 1
        reviewed = acc + rej
        if reviewed == 0:
            human_col = f"Not recorded (0 of {len(items)} reviewed)"
        elif acc == 0:
            human_col = "0/0 (all rejected)"
        else:
            human_col = f"{acc_matched}/{acc_total}"
        lines.append(f"| {k} | {auto_matched}/{auto_total} | {human_col} | {acc} | {rej} | {not_rev} |")
    return "\n".join(lines) + "\n"


def _replay_mode(runs_dir: Path, out_path: Path | None = None, *, human_acceptance: bool = False) -> int:
    summary = summarize(runs_dir)
    total_records = len(summary["mutation"]) + sum(r["runs"] for r in summary["runs"].values())
    if total_records == 0:
        print("No records found in runs directory", file=sys.stderr)
        return 1
    output = render(summary)
    if human_acceptance:
        output = output + "\n\n" + render_human_acceptance(runs_dir).rstrip()
    print(output)
    if out_path:
        scored = summary.get("scored_runs", 0)
        header = f"# CodeVouch Benchmark Results\nScored runs recorded: {scored} of 30 (N=5 runs x 3 arms x 2 modules, eval/PROTOCOL.md section 5).\n"
        if not summary["runs"]:
            header += "No arm has been run against a live model yet, so there are no parity, cost or failure numbers below.\n"
        out_path.write_text(header + "\n" + output + "\n", encoding="utf-8", newline="\n")
    return 0


def _live_mode(
    runs_dir: Path,
    module: str,
    runs: int,
    run_id: str,
    arms: list[str],
    cases_path: Path | None,
    fixtures_dir: Path | None = None,
) -> int:
    from eval.baselines import load_canonical_cases, run_baseline

    if cases_path is None:
        # Default: every canonical fixture, split by the frozen fixtures/<MODULE>/split.json, so each
        # run scores all held-out cases (PROTOCOL.md section 5).
        cases, split_sha = load_canonical_cases(module, fixtures_dir)
    else:
        cases, split_sha = json.loads(cases_path.read_text(encoding="utf-8")), None
    heldout = [c for c in cases if c.get("split") == "heldout"]
    if not heldout:
        print(f"Refusing to run: no held-out cases for {module.upper()}, so no run would be scored.", file=sys.stderr)
        return 2
    print(f"{module.upper()}: {len(cases) - len(heldout)} repair cases, {len(heldout)} held-out cases scored per run.")

    for arm in arms:
        for i in range(1, runs + 1):
            rid = f"{run_id}-{arm}-{i}"
            run_baseline(
                arm=arm,
                module=module,
                run_id=rid,
                cases=cases,
                runs_dir=runs_dir,
                split_manifest_sha256=split_sha,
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
    parser.add_argument("--out", type=Path, help="Write markdown results to this path (replay mode)")
    parser.add_argument("--human-acceptance", action="store_true", help="Include human-accepted parity table")

    # Live-only args
    parser.add_argument("--module", default="INTCALC", help="COBOL module name (live mode)")
    parser.add_argument("--runs", type=int, default=5, help="Number of runs per arm (live mode)")
    parser.add_argument("--run-id", help="Base run ID prefix (required for live mode)")
    parser.add_argument("--arms", default="B0,B1,B2", help="Comma-separated arms (live mode)")
    parser.add_argument(
        "--cases", type=Path, default=None,
        help="Cases JSON override (live mode). Default: canonical fixtures/<MODULE> with split.json",
    )
    parser.add_argument("--fixtures-dir", type=Path, default=REPO_ROOT / "fixtures", help="Canonical fixtures root (live mode)")

    args = parser.parse_args(argv)

    if args.replay:
        return _replay_mode(args.runs_dir, args.out, human_acceptance=args.human_acceptance)

    # Live mode validation
    if not args.run_id:
        parser.error("--run-id is required for --live mode")
    arms = [a.strip().upper() for a in args.arms.split(",") if a.strip()]
    return _live_mode(args.runs_dir, args.module, args.runs, args.run_id, arms, args.cases, args.fixtures_dir)


if __name__ == "__main__":
    raise SystemExit(main())
