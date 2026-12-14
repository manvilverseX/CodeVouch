"""Tests for human task tools: adjudicate_stage1, manual_check, acceptance parity, and artifact isolation."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.core.contracts import SandboxRunResponse, SandboxStatus
from backend.core.sandbox_client import SandboxClient
from eval.acceptance import list_pending_runs, record_human_acceptance, sha256_text, verify_suite_records
from eval.baselines import REPO_ROOT as BASELINE_REPO_ROOT, run_baseline
from eval.manual_check import run_manual_check
from eval.run_benchmark import render_human_acceptance, summarize


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def test_adjudicate_contradicting_statements_never_auto_agree_and_real_cli_flow(tmp_path: Path) -> None:
    pkt_dir = tmp_path / "packets"
    subprocess.run(
        [sys.executable, "-m", "eval.adjudicate_stage1", "--prepare-packet", "INTCALC", "--packet-dir", str(pkt_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    gt_tpl = json.loads((pkt_dir / "INTCALC_annotator2_blank.json").read_text(encoding="utf-8"))
    gt1 = tmp_path / "gt1.json"
    gt2 = tmp_path / "gt2.json"

    gt1_rules = [
        {**gt_tpl["rules"][0], "rule_id": "R1-A", "statement": "rounded half away from zero", "category": "rounding", "lines": [{"file": "INTCALC.cbl", "start": 400, "end": 410}], "labeled_by": ["Alice"]},
        {**gt_tpl["rules"][0], "rule_id": "R1-SOLO", "statement": "solo rule only Alice saw", "category": "status", "lines": [{"file": "INTCALC.cbl", "start": 450, "end": 460}], "labeled_by": ["Alice"]},
    ]
    gt2_rules = [
        {**gt_tpl["rules"][0], "rule_id": "R2-A", "statement": "bankers rounding, half to even", "category": "rounding", "lines": [{"file": "INTCALC.cbl", "start": 400, "end": 410}], "labeled_by": ["Bob"]},
    ]
    gt1.write_text(json.dumps({**gt_tpl, "annotator": "Alice", "rules": gt1_rules}), encoding="utf-8")
    gt2.write_text(json.dumps({**gt_tpl, "annotator": "Bob", "rules": gt2_rules}), encoding="utf-8")

    # Step 1: Without --pairs, must suggest pairs with agreed=None and list solo rules, never auto-agreeing
    pairs_file = tmp_path / "pairs.json"
    r_suggest = subprocess.run(
        [sys.executable, "-m", "eval.adjudicate_stage1", "--reconcile", "--gt1", str(gt1), "--gt2", str(gt2), "--out", str(pairs_file)],
        capture_output=True,
        text=True,
    )
    assert r_suggest.returncode == 0, r_suggest.stderr
    pairs_payload = json.loads(pairs_file.read_text(encoding="utf-8"))
    assert pairs_payload["suggested_pairs"][0]["agreed"] is None
    assert "R1-SOLO" in [r["rule_id"] for r in pairs_payload["unmatched_gt1"]]

    # Step 2: Must refuse overwriting an existing pairs file
    r_overwrite = subprocess.run(
        [sys.executable, "-m", "eval.adjudicate_stage1", "--reconcile", "--gt1", str(gt1), "--gt2", str(gt2), "--out", str(pairs_file)],
        capture_output=True,
        text=True,
    )
    assert r_overwrite.returncode != 0

    # Step 3: With unfinished pairs (--pairs where agreed is None or solo decision missing), refuse
    r_unfinished = subprocess.run(
        [sys.executable, "-m", "eval.adjudicate_stage1", "--reconcile", "--gt1", str(gt1), "--gt2", str(gt2), "--pairs", str(pairs_file), "--out", str(tmp_path / "bad.json")],
        capture_output=True,
        text=True,
    )
    assert r_unfinished.returncode != 0

    # Step 4: Human decides both pairs & solo rule cleanly
    decided_pairs = [
        {"gt1_rule_id": "R1-A", "gt2_rule_id": "R2-A", "agreed": False, "reconciled_statement": "disagree on rounding"},
        {"gt1_rule_id": "R1-SOLO", "gt2_rule_id": None, "agreed": True, "reconciled_statement": "solo rule only Alice saw"},
    ]
    decided_file = tmp_path / "pairs_decided.json"
    decided_file.write_text(json.dumps(decided_pairs), encoding="utf-8")
    reconciled_file = tmp_path / "intcalc_agreed_new.json"
    r_rec = subprocess.run(
        [sys.executable, "-m", "eval.adjudicate_stage1", "--reconcile", "--gt1", str(gt1), "--gt2", str(gt2), "--pairs", str(decided_file), "--out", str(reconciled_file)],
        capture_output=True,
        text=True,
    )
    assert r_rec.returncode == 0, r_rec.stderr
    rec_data = json.loads(reconciled_file.read_text(encoding="utf-8"))
    assert rec_data["agreed_rule_count"] == 1

    # Scoring must refuse unagreed file (containing R1-A with agreed=False)
    ext = tmp_path / "ext.json"
    adj = tmp_path / "adj.json"
    ext.write_text(json.dumps([{"rule_id": "R-INTCALC-001", "module": "INTCALC", "statement": "s", "category": "status", "lines": [{"file": "INTCALC.cbl", "start": 450, "end": 460}]}]), encoding="utf-8")
    adj.write_text(json.dumps([{"extracted_rule_id": "R-INTCALC-001", "gt_rule_id": "R1-SOLO", "semantic_equivalent": True}]), encoding="utf-8")
    r_refuse = subprocess.run(
        [sys.executable, "-m", "eval.adjudicate_stage1", "--gt", str(reconciled_file), "--extracted", str(ext), "--adjudications", str(adj)],
        capture_output=True,
        text=True,
    )
    assert r_refuse.returncode != 0


def test_manual_check_health_base64_empty_error_negative_and_exact_row(tmp_path: Path) -> None:
    # Real SandboxClient.health() returns "unreachable" instead of raising
    class UnreachableSandbox(SandboxClient):
        def __init__(self) -> None:
            pass

        def health(self, target: str) -> str:
            return "unreachable"

    assert run_manual_check("VALENGN", "VALENGN-0001", out_dir=tmp_path, sandbox_client=UnreachableSandbox()) is None
    assert list(tmp_path.glob("*.json")) == []

    # Valid VALENGN with empty error code and base64-encoded stdout
    class ValengnBase64Sandbox(SandboxClient):
        def __init__(self) -> None:
            pass

        def health(self, target: str) -> str:
            return "ok"

        def run_cobol(self, req):
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                outputs={"stdout": _b64("RESULT=Y\nERROR_CODE=\nERROR_MESSAGE=\nAS_OF_DATE=20240229\n")},
                duration_ms=2,
            )

    ans_val = iter(["Alice", "Y", ""])
    p_val = run_manual_check("VALENGN", "VALENGN-0001", out_dir=tmp_path, sandbox_client=ValengnBase64Sandbox(), input_fn=lambda _: next(ans_val))
    assert p_val is not None
    assert json.loads(p_val.read_text(encoding="utf-8"))["matched_expected"] is True

    # Real INTCALC row: interest is column 7 ($1.92), NOT balance ($1,001.92); preserve negative interest sign
    class IntcalcBase64Sandbox(SandboxClient):
        def __init__(self) -> None:
            pass

        def health(self, target: str) -> str:
            return "ok"

        def run_cobol(self, req):
            rpt = "BNKA000100000001 SV  $1,000.00  5.000000 ACT/365  14  $1.92  $1,001.92\n"
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                outputs={"INTEREST.RPT": _b64(rpt)},
                duration_ms=2,
            )

    ans_int = iter(["Bob", "14", "1.92"])
    p_int = run_manual_check("INTCALC", "INTCALC-0001", out_dir=tmp_path, sandbox_client=IntcalcBase64Sandbox(), input_fn=lambda _: next(ans_int))
    assert p_int is not None
    assert json.loads(p_int.read_text(encoding="utf-8"))["matched_expected"] is True

    # Negative interest keeps minus sign ($12.34- -> -12.34)
    class NegIntcalcSandbox(IntcalcBase64Sandbox):
        def run_cobol(self, req):
            rpt = "BNKA000100000001 SV  $-500.00  5.000000 ACT/365  -14  $12.34-  $-512.34\n"
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                outputs={"INTEREST.RPT": _b64(rpt)},
                duration_ms=2,
            )

    ans_neg = iter(["Bob", "-14", "-12.34"])
    p_neg = run_manual_check("INTCALC", "INTCALC-0001", out_dir=tmp_path, sandbox_client=NegIntcalcSandbox(), input_fn=lambda _: next(ans_neg))
    assert p_neg is not None
    assert json.loads(p_neg.read_text(encoding="utf-8"))["matched_expected"] is True


def test_acceptance_guide_commands_and_parity_counts(tmp_path: Path) -> None:
    runs_dir = tmp_path / "runs" / "v2_suite"
    art_root = tmp_path / "artifacts" / "v2_suite"
    for rid, matched, total in [("r1", 2, 2), ("r2", 1, 2)]:
        d = art_root / rid
        d.mkdir(parents=True)
        (d / "final_translation.java").write_text("public class T {}", encoding="utf-8")
        (d / "units.json").write_text(json.dumps([{"change_id": f"C-{rid}-001"}]), encoding="utf-8")
        (runs_dir / f"{rid}.jsonl").parent.mkdir(parents=True, exist_ok=True)
        (runs_dir / f"{rid}.jsonl").write_text(
            json.dumps({"run_id": rid, "arm": "B2", "module": "VALENGN", "status": "passed", "heldout_total": total, "heldout_matched": matched}) + "\n",
            encoding="utf-8",
        )

    ledger = runs_dir / "acceptance.jsonl"
    assert len(list_pending_runs(art_root, ledger)) == 2
    assert "Not recorded (0 of 2 reviewed)" in render_human_acceptance(runs_dir, ledger, artifacts_dir=art_root)

    # Rejection without reason refused
    with pytest.raises(ValueError, match="reason"):
        record_human_acceptance(ledger_path=ledger, run_id="r1", suite_artifacts_dir=art_root, runs_dir=runs_dir, reviewer="Manvil", unit_decisions=[{"change_id": "C-r1-001", "decision": "rejected"}])

    # Unknown unit refused
    with pytest.raises(ValueError, match="Unknown"):
        record_human_acceptance(ledger_path=ledger, run_id="r1", suite_artifacts_dir=art_root, runs_dir=runs_dir, reviewer="Manvil", unit_decisions=[{"change_id": "C-r1-001", "decision": "accepted"}, {"change_id": "C-FAKE", "decision": "accepted"}])

    # Accepting non-full-parity run without reason refused
    with pytest.raises(ValueError, match="reason"):
        record_human_acceptance(ledger_path=ledger, run_id="r2", suite_artifacts_dir=art_root, runs_dir=runs_dir, reviewer="Manvil", unit_decisions=[{"change_id": "C-r2-001", "decision": "accepted"}])

    record_human_acceptance(ledger_path=ledger, run_id="r1", suite_artifacts_dir=art_root, runs_dir=runs_dir, reviewer="Manvil", unit_decisions=[{"change_id": "C-r1-001", "decision": "accepted"}])
    record_human_acceptance(ledger_path=ledger, run_id="r2", suite_artifacts_dir=art_root, runs_dir=runs_dir, reviewer="Manvil", unit_decisions=[{"change_id": "C-r2-001", "decision": "rejected", "reason": "Wrong date"}])

    # Ledger must never be counted as a benchmark run
    assert summarize(runs_dir)["runs"]["B2 VALENGN"]["runs"] == 2
    assert verify_suite_records(art_root, ledger) == (2, 0)
    md = render_human_acceptance(runs_dir, ledger, artifacts_dir=art_root)
    assert "| B2 VALENGN | 3/4 | 2/2 | 1 | 1 | 0 |" in md


def test_run_baseline_writes_artifacts_only_under_runs_dir(tmp_path: Path) -> None:
    real_art = BASELINE_REPO_ROOT / "reports" / "artifacts"
    before = {p.name for p in real_art.iterdir()} if real_art.exists() else set()
    runs_dir = tmp_path / "isolated_runs"
    run_baseline(
        arm="B0",
        module="VALENGN",
        run_id="iso-run-1",
        cases=[{"case_id": "VALENGN-0001", "module": "VALENGN", "split": "repair", "as_of_date": "20260329", "origin": "manual", "inputs": {"function_code": "VDAT", "input_data": "20240229"}}],
        runs_dir=runs_dir,
        llm_fn=lambda _r, _f, _p: type("R", (), {"text": "class A{}", "prompt_tokens": 1, "completion_tokens": 1, "model_id": "gemini-3.5-flash-lite", "served_model": "gemini-3.5-flash-lite"})(),
        sandbox_fn=lambda _m, _c, case: type("S", (), {"ok": True, "stage": "run", "exit_code": 0, "stderr": ""})(),
    )
    after = {p.name for p in real_art.iterdir()} if real_art.exists() else set()
    assert before == after
    assert (runs_dir / "artifacts" / "iso-run-1" / "final_translation.java").exists()
