"""Timed manual verification CLI (`n=1`) comparing human hand calculation against live COBOL sandbox."""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.core.contracts import CanonicalFixture
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.sandboxes.gnucobol.intcalc_driver import build_intcalc_run_request
from backend.sandboxes.gnucobol.valengn_driver import build_valengn_run_request

REPO_ROOT = Path(__file__).resolve().parents[1]


def _parse_valengn_stdout(stdout: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            parsed[k.strip().upper()] = v.strip()
    return {
        "result_code": parsed.get("RESULT", ""),
        "error_code": parsed.get("ERROR_CODE", ""),
    }


def _parse_intcalc_report(rpt_text: str, accounts: list[dict[str, Any]]) -> list[dict[str, str]]:
    acct_nums = [str(a.get("ACCT-NUMBER", "")).strip() for a in accounts]
    by_acct: dict[str, dict[str, str]] = {}
    for line in rpt_text.splitlines():
        for num in acct_nums:
            if num and num in line:
                # Extract numeric tokens at end of detail row: days and interest amount
                tokens = line.replace(",", "").split()
                nums = [t for t in tokens if re.match(r"^-?\$?\d+(?:\.\d+)?-?$", t)]
                days_val = nums[-2].lstrip("$") if len(nums) >= 2 else ""
                int_val = nums[-1].lstrip("$").rstrip("-") if len(nums) >= 1 else ""
                by_acct[num] = {"acct_number": num, "days": days_val, "interest": int_val}
    return [by_acct.get(num, {"acct_number": num, "days": "", "interest": ""}) for num in acct_nums]


def run_manual_check(
    module: str,
    case_id: str,
    *,
    fixtures_dir: Path | None = None,
    out_dir: Path | None = None,
    sandbox_client: SandboxClient | None = None,
    input_fn: Any = input,
) -> Path | None:
    module_upper = module.strip().upper()
    froot = fixtures_dir or (REPO_ROOT / "fixtures")
    case_path = froot / module_upper / case_id / "case.json"
    if not case_path.exists():
        raise FileNotFoundError(f"Fixture not found: {case_path}")

    sb = sandbox_client or SandboxClient()
    # Verify COBOL sandbox before starting the timer; never save an abandoned or unverified check.
    try:
        sb.health("cobol")
    except Exception as exc:
        print(f"COBOL sandbox is unavailable ({exc}). Start sandbox-cobol first; no session started.")
        return None

    case_data = json.loads(case_path.read_text(encoding="utf-8"))
    fixture = CanonicalFixture.model_validate(case_data)
    print(f"Module: {module_upper} | Case: {case_id}")
    print(f"Source: samples/cobol-banking-masterclass/{module_upper}.cbl")
    print(f"Input:\n{json.dumps(case_data.get('inputs', {}), indent=2)}")

    try:
        reviewer = input_fn("Your name: ").strip()
    except (KeyboardInterrupt, EOFError):
        print("\nAbandoned: session not saved.")
        return None
    if not reviewer:
        print("Abandoned: no reviewer name entered.")
        return None

    start_iso = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    try:
        if module_upper == "VALENGN":
            res_code = input_fn("Expected RESULT_CODE (e.g. Y or N): ").strip()
            err_code = input_fn("Expected ERROR_CODE (e.g. 0000 or 1005): ").strip()
            if not res_code or not err_code:
                print("Abandoned: incomplete VALENGN answer not saved.")
                return None
            human_answer: Any = {"result_code": res_code, "error_code": err_code}
        else:
            accounts = case_data.get("inputs", {}).get("accounts", [])
            per_acct: list[dict[str, str]] = []
            for acct in accounts:
                anum = str(acct.get("ACCT-NUMBER", ""))
                days = input_fn(f"Account {anum} DAYS: ").strip().replace(",", "")
                interest = input_fn(f"Account {anum} INT-AMT (e.g. 12.34): ").strip().lstrip("$").replace(",", "")
                if not days or not interest:
                    print("Abandoned: incomplete INTCALC answer not saved.")
                    return None
                per_acct.append({"acct_number": anum, "days": days, "interest": interest})
            human_answer = per_acct
    except (KeyboardInterrupt, EOFError):
        print("\nAbandoned: session not saved.")
        return None

    elapsed_s = round(time.monotonic() - t0, 3)
    end_iso = datetime.now(timezone.utc).isoformat()

    try:
        if module_upper == "VALENGN":
            req = build_valengn_run_request(fixture, job_id=f"manual-{case_id}")
            resp = sb.run_cobol(req)
            actual = _parse_valengn_stdout(resp.outputs.get("stdout", ""))
            matched = actual == human_answer
        else:
            req = build_intcalc_run_request(fixture, job_id=f"manual-{case_id}")
            resp = sb.run_cobol(req)
            accounts = case_data.get("inputs", {}).get("accounts", [])
            actual = _parse_intcalc_report(resp.outputs.get("INTEREST.RPT", ""), accounts)
            matched = len(actual) == len(human_answer) and all(
                a.get("days") == h.get("days") and a.get("interest") == h.get("interest")
                for a, h in zip(actual, human_answer)
            )
    except SandboxClientError as exc:
        print(f"COBOL execution failed ({exc}); session not saved.")
        return None

    target_dir = out_dir or (REPO_ROOT / "reports" / "manual_checks")
    target_dir.mkdir(parents=True, exist_ok=True)
    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = target_dir / f"{module_upper}_{case_id}_n1_{ts_slug}.json"
    idx = 1
    while out_path.exists():
        idx += 1
        out_path = target_dir / f"{module_upper}_{case_id}_n1_{ts_slug}_{idx}.json"

    record = {
        "n": 1,
        "module": module_upper,
        "case_id": case_id,
        "reviewer": reviewer,
        "started_at": start_iso,
        "ended_at": end_iso,
        "duration_s": elapsed_s,
        "answer": human_answer,
        "actual_cobol": actual,
        "matched_expected": matched,
    }
    out_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Saved n=1 manual check ({elapsed_s}s, matched={matched}) to {out_path}")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Timed manual verification check (n=1).")
    parser.add_argument("--module", required=True, help="VALENGN or INTCALC")
    parser.add_argument("--case", required=True, help="Fixture case ID (e.g. INTCALC-0001)")
    parser.add_argument("--fixtures-dir", type=Path, default=REPO_ROOT / "fixtures", help="Fixtures root")
    args = parser.parse_args()
    res = run_manual_check(args.module, args.case, fixtures_dir=args.fixtures_dir)
    return 0 if res is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
