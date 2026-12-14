"""Timed manual verification CLI (`n=1`) for CodeVouch."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def run_manual_check(module: str, case_id: str, *, out_dir: Path | None = None) -> Path | None:
    module_upper = module.strip().upper()
    case_dir = REPO_ROOT / "fixtures" / module_upper / case_id
    case_path = case_dir / "case.json"
    if not case_path.exists():
        raise FileNotFoundError(f"Fixture not found: {case_path}")

    case_data = json.loads(case_path.read_text(encoding="utf-8"))
    print(f"Module: {module_upper} | Case: {case_id}")
    print(f"Source: samples/cobol-banking-masterclass/{module_upper}.cbl")
    print(f"Input:\n{json.dumps(case_data.get('inputs', {}), indent=2)}")

    reviewer = input("Your name: ").strip()
    if not reviewer:
        print("Abandoned: no reviewer name entered.")
        return None

    start_iso = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    try:
        answer = input("Enter your hand-worked answer (or Ctrl+C to abandon): ").strip()
    except (KeyboardInterrupt, EOFError):
        print("\nAbandoned: session not saved.")
        return None
    elapsed_s = round(time.monotonic() - t0, 3)
    end_iso = datetime.now(timezone.utc).isoformat()

    if not answer:
        print("Abandoned: empty answer not saved.")
        return None

    expected_dir = case_dir / "expected"
    expected = {}
    if expected_dir.exists():
        for p in sorted(expected_dir.glob("*")):
            if p.is_file():
                expected[p.name] = p.read_text(encoding="utf-8").strip()

    matched = any(answer in v for v in expected.values()) if expected else False
    target_dir = out_dir or (REPO_ROOT / "reports" / "manual_checks")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{module_upper}_{case_id}_n1.json"
    record = {
        "n": 1,
        "module": module_upper,
        "case_id": case_id,
        "reviewer": reviewer,
        "started_at": start_iso,
        "ended_at": end_iso,
        "duration_s": elapsed_s,
        "answer": answer,
        "matched_expected": matched,
    }
    out_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Saved n=1 manual check ({elapsed_s}s, matched={matched}) to {out_path}")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Timed manual verification check (n=1).")
    parser.add_argument("--module", required=True, help="VALENGN or INTCALC")
    parser.add_argument("--case", required=True, help="Fixture case ID (e.g. INTCALC-0001)")
    args = parser.parse_args()
    res = run_manual_check(args.module, args.case)
    return 0 if res is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
