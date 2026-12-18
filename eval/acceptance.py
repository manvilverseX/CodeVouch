"""Append-only human acceptance CLI & verification tied to run_id and whole-Java SHA-256."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_acceptance_records(ledger_path: Path) -> list[dict[str, Any]]:
    if not ledger_path.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def list_pending_runs(suite_artifacts_dir: Path, ledger_path: Path) -> list[dict[str, Any]]:
    records = {r["run_id"]: r for r in load_acceptance_records(ledger_path)}
    out: list[dict[str, Any]] = []
    if not suite_artifacts_dir.exists():
        return out
    for run_dir in sorted(p for p in suite_artifacts_dir.iterdir() if p.is_dir()):
        java_file = run_dir / "final_translation.java"
        units_file = run_dir / "units.json"
        if not java_file.exists():
            continue
        rec = records.get(run_dir.name)
        unit_count = len(json.loads(units_file.read_text(encoding="utf-8"))) if units_file.exists() else 1
        out.append(
            {
                "run_id": run_dir.name,
                "unit_count": unit_count,
                "reviewed": rec is not None,
                "all_accepted": rec.get("all_accepted", False) if rec else False,
                "reviewer": rec.get("reviewer") if rec else None,
            }
        )
    return out


def _run_has_full_parity(runs_dir: Path | None, run_id: str) -> bool:
    if runs_dir is None:
        return True
    p = runs_dir / f"{run_id}.jsonl"
    if not p.exists():
        return True
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            if rec.get("run_id") == run_id:
                total = rec.get("heldout_total", 0)
                matched = rec.get("heldout_matched", 0)
                return bool(total > 0 and matched == total and rec.get("status") == "passed")
    return True


def record_human_acceptance(
    *,
    ledger_path: Path,
    run_id: str,
    suite_artifacts_dir: Path | None = None,
    runs_dir: Path | None = None,
    java_path: Path | None = None,
    expected_sha256: str | None = None,
    reviewer: str,
    unit_decisions: list[dict[str, Any]],
) -> dict[str, Any]:
    clean_reviewer = reviewer.strip()
    if not clean_reviewer:
        raise ValueError("Reviewer name cannot be empty.")

    run_dir = (suite_artifacts_dir / run_id) if suite_artifacts_dir is not None else None
    resolved_java = java_path or (run_dir / "final_translation.java" if run_dir is not None else None)
    if resolved_java is None or not resolved_java.exists():
        raise FileNotFoundError(f"Unknown run or missing Java artifact for '{run_id}'.")

    actual_sha = sha256_text(resolved_java.read_text(encoding="utf-8"))
    if expected_sha256 is not None and expected_sha256 != actual_sha:
        raise ValueError(f"Java SHA-256 mismatch for '{run_id}': expected {expected_sha256}, got {actual_sha}.")

    full_parity = _run_has_full_parity(runs_dir or ledger_path.parent, run_id)

    seen_ids: set[str] = set()
    for u in unit_decisions:
        uid = str(u.get("change_id", "")).strip()
        if not uid:
            raise ValueError("Every unit decision requires a non-empty change_id.")
        if uid in seen_ids:
            raise ValueError(f"Duplicate unit decision for '{uid}'.")
        decision = u.get("decision")
        if decision not in {"accepted", "rejected"}:
            raise ValueError(f"Invalid decision '{decision}' for '{uid}'.")
        reason = str(u.get("reason") or "").strip()
        if decision == "rejected" and not reason:
            raise ValueError(f"A non-empty reason is required when rejecting unit '{uid}'.")
        if decision == "accepted" and not full_parity and not reason:
            raise ValueError(f"A non-empty reason is required to accept unit '{uid}' without full held-out parity.")
        seen_ids.add(uid)

    if run_dir is not None and (run_dir / "units.json").exists():
        expected_ids = {u["change_id"] for u in json.loads((run_dir / "units.json").read_text(encoding="utf-8"))}
        unknown = seen_ids - expected_ids
        if unknown:
            raise ValueError(f"Unknown unit IDs for '{run_id}': {sorted(unknown)}")
        missing = expected_ids - seen_ids
        if missing:
            raise ValueError(f"Missing decisions for units: {sorted(missing)}")

    record = {
        "run_id": run_id,
        "java_sha256": actual_sha,
        "reviewer": clean_reviewer,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "units": unit_decisions,
        "all_accepted": bool(unit_decisions) and all(u.get("decision") == "accepted" for u in unit_decisions),
    }
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return record


def verify_acceptance_record(record: dict[str, Any], java_path: Path) -> bool:
    if not java_path.exists():
        return False
    return record.get("java_sha256") == sha256_text(java_path.read_text(encoding="utf-8"))


def verify_suite_records(suite_artifacts_dir: Path, ledger_path: Path) -> tuple[int, int]:
    records = load_acceptance_records(ledger_path)
    failures = 0
    for rec in records:
        java_path = suite_artifacts_dir / rec["run_id"] / "final_translation.java"
        if not verify_acceptance_record(rec, java_path):
            failures += 1
    return len(records), failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Human-accepted benchmark ledger CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("list", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--runs-dir", type=Path, required=True, help="Runs directory (stores acceptance.jsonl and artifacts/)")
        p.add_argument("--suite-dir", type=Path, default=None, help="Optional explicit artifacts dir (default <runs-dir>/artifacts)")

    p_rec = sub.add_parser("record")
    p_rec.add_argument("--runs-dir", type=Path, required=True)
    p_rec.add_argument("--suite-dir", type=Path, default=None)
    p_rec.add_argument("--run-id", required=True)
    p_rec.add_argument("--reviewer", required=True)
    p_rec.add_argument("--decisions", required=True, help="JSON string or path to JSON array of unit decisions")
    p_rec.add_argument("--java-sha256", default=None)

    args = parser.parse_args(argv)
    suite_dir = args.suite_dir or (args.runs_dir / "artifacts")
    ledger = args.runs_dir / "acceptance.jsonl"

    if args.cmd == "list":
        print(json.dumps(list_pending_runs(suite_dir, ledger), indent=2))
        return 0
    if args.cmd == "verify":
        total, fails = verify_suite_records(suite_dir, ledger)
        print(f"Verified {total} record(s), failures={fails}")
        return 0 if fails == 0 else 1

    raw = args.decisions
    dec_path = Path(raw)
    unit_decisions = json.loads(dec_path.read_text(encoding="utf-8")) if dec_path.exists() else json.loads(raw)
    rec = record_human_acceptance(
        ledger_path=ledger,
        run_id=args.run_id,
        suite_artifacts_dir=suite_dir,
        runs_dir=args.runs_dir,
        expected_sha256=args.java_sha256,
        reviewer=args.reviewer,
        unit_decisions=unit_decisions,
    )
    print(json.dumps(rec, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
