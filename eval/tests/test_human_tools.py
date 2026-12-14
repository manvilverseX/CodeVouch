"""Tests for human task tools: manual_check, adjudicate_stage1 flow, acceptance CLI, vertex_smoke."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.core.contracts import SandboxRunResponse, SandboxStatus
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from eval.acceptance import list_pending_runs, record_human_acceptance, sha256_text, verify_suite_records
from eval.manual_check import run_manual_check
from eval.run_benchmark import render_human_acceptance


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_manual_check_aborts_cleanly_when_sandbox_down(tmp_path: Path) -> None:
    class DownSandbox(SandboxClient):
        def __init__(self) -> None:
            pass

        def health(self, target: str) -> dict:
            raise SandboxClientError("DOWN", "offline")

    out = run_manual_check("VALENGN", "VALENGN-0001", out_dir=tmp_path, sandbox_client=DownSandbox())
    assert out is None
    assert list(tmp_path.glob("*.json")) == []


def test_manual_check_exact_match_and_never_overwrites(tmp_path: Path) -> None:
    class OkSandbox(SandboxClient):
        def __init__(self) -> None:
            pass

        def health(self, target: str) -> dict:
            return {"status": "ok"}

        def run_cobol(self, req):
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                outputs={"stdout": "RESULT=Y\nERROR_CODE=\nAS_OF_DATE=20240229\n"},
                duration_ms=2,
            )

    answers = iter(["Alice", "Y", "0000"])
    # Empty ERROR_CODE in fake output vs "0000" -> exact comparison catches difference without substring tricks
    p1 = run_manual_check("VALENGN", "VALENGN-0001", out_dir=tmp_path, sandbox_client=OkSandbox(), input_fn=lambda _: next(answers))
    assert p1 is not None and p1.exists()
    data1 = json.loads(p1.read_text(encoding="utf-8"))
    assert data1["n"] == 1
    assert data1["matched_expected"] is False

    answers2 = iter(["Bob", "Y", "0000"])
    class MatchSandbox(OkSandbox):
        def run_cobol(self, req):
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                outputs={"stdout": "RESULT=Y\nERROR_CODE=0000\n"},
                duration_ms=2,
            )

    p2 = run_manual_check("VALENGN", "VALENGN-0001", out_dir=tmp_path, sandbox_client=MatchSandbox(), input_fn=lambda _: next(answers2))
    assert p2 is not None and p2 != p1
    assert json.loads(p2.read_text(encoding="utf-8"))["matched_expected"] is True


def test_acceptance_cli_validation_and_benchmark_reporting(tmp_path: Path) -> None:
    suite_dir = tmp_path / "artifacts" / "demo_suite" / "run-1"
    suite_dir.mkdir(parents=True)
    java_path = suite_dir / "final_translation.java"
    java_path.write_text("public class Demo {}", encoding="utf-8")
    (suite_dir / "units.json").write_text(json.dumps([{"change_id": "C-run1-001"}, {"change_id": "C-run1-002"}]), encoding="utf-8")

    runs_dir = tmp_path / "runs" / "demo_suite"
    runs_dir.mkdir(parents=True)
    (runs_dir / "run-1.jsonl").write_text(
        json.dumps({"run_id": "run-1", "arm": "B2", "module": "VALENGN", "status": "passed", "heldout_total": 2, "heldout_matched": 2}) + "\n",
        encoding="utf-8",
    )
    ledger = runs_dir / "acceptance.jsonl"

    assert len(list_pending_runs(suite_dir.parent, ledger)) == 1
    assert "Not recorded (0 of 1 reviewed)" in render_human_acceptance(runs_dir, ledger)

    with pytest.raises(ValueError, match="Reviewer name"):
        record_human_acceptance(ledger_path=ledger, run_id="run-1", suite_artifacts_dir=suite_dir.parent, reviewer=" ", unit_decisions=[{"change_id": "C-run1-001", "decision": "accepted"}, {"change_id": "C-run1-002", "decision": "accepted"}])

    with pytest.raises(ValueError, match="Missing"):
        record_human_acceptance(ledger_path=ledger, run_id="run-1", suite_artifacts_dir=suite_dir.parent, reviewer="Manvil", unit_decisions=[{"change_id": "C-run1-001", "decision": "accepted"}])

    with pytest.raises(ValueError, match="Duplicate"):
        record_human_acceptance(ledger_path=ledger, run_id="run-1", suite_artifacts_dir=suite_dir.parent, reviewer="Manvil", unit_decisions=[{"change_id": "C-run1-001", "decision": "accepted"}, {"change_id": "C-run1-001", "decision": "accepted"}])

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        record_human_acceptance(ledger_path=ledger, run_id="run-1", suite_artifacts_dir=suite_dir.parent, expected_sha256="deadbeef", reviewer="Manvil", unit_decisions=[{"change_id": "C-run1-001", "decision": "accepted"}, {"change_id": "C-run1-002", "decision": "accepted"}])

    rec = record_human_acceptance(
        ledger_path=ledger,
        run_id="run-1",
        suite_artifacts_dir=suite_dir.parent,
        expected_sha256=sha256_text("public class Demo {}"),
        reviewer="Manvil",
        unit_decisions=[{"change_id": "C-run1-001", "decision": "accepted"}, {"change_id": "C-run1-002", "decision": "accepted"}],
    )
    assert rec["all_accepted"] is True
    assert verify_suite_records(suite_dir.parent, ledger) == (1, 0)
    assert "1 of 1 accepted" in render_human_acceptance(runs_dir, ledger)


def test_adjudicate_stage1_documented_cli_sequence(tmp_path: Path) -> None:
    pkt_dir = tmp_path / "packets"
    subprocess.run([sys.executable, "-m", "eval.adjudicate_stage1", "--prepare-packet", "INTCALC", "--packet-dir", str(pkt_dir)], capture_output=True, text=True, check=True)
    gt_tpl = json.loads((pkt_dir / "INTCALC_annotator2_blank.json").read_text(encoding="utf-8"))
    gt1 = tmp_path / "gt1.json"
    gt2 = tmp_path / "gt2.json"
    filled_rules_1 = [{**gt_tpl["rules"][0], "statement": "Simple interest", "category": "calculation", "lines": [{"file": "INTCALC.cbl", "start": 400, "end": 410}], "labeled_by": ["Alice"]}]
    filled_rules_2 = [{**gt_tpl["rules"][0], "statement": "Simple interest", "category": "calculation", "lines": [{"file": "INTCALC.cbl", "start": 400, "end": 410}], "labeled_by": ["Bob"]}]
    gt1_data = {**gt_tpl, "annotator": "Alice", "rules": filled_rules_1}
    gt2_data = {**gt_tpl, "annotator": "Bob", "rules": filled_rules_2}
    gt1.write_text(json.dumps(gt1_data), encoding="utf-8")
    gt2.write_text(json.dumps(gt2_data), encoding="utf-8")

    reconciled = tmp_path / "agreed.json"
    r2 = subprocess.run([sys.executable, "-m", "eval.adjudicate_stage1", "--reconcile", "--gt1", str(gt1), "--gt2", str(gt2), "--out", str(reconciled)], capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    rec_data = json.loads(reconciled.read_text(encoding="utf-8"))
    assert rec_data["agreed_rule_count"] >= 1
    assert all(r["agreed"] is True for r in rec_data["rules"])

    first_gt = rec_data["rules"][0]
    ext = tmp_path / "ext.json"
    adj = tmp_path / "adj.json"
    ext.write_text(json.dumps([{"rule_id": "R-INTCALC-001", "module": "INTCALC", "statement": first_gt["statement"], "category": first_gt["category"], "lines": first_gt["lines"]}]), encoding="utf-8")
    adj.write_text(json.dumps([{"extracted_rule_id": "R-INTCALC-001", "gt_rule_id": first_gt["rule_id"], "semantic_equivalent": True}]), encoding="utf-8")
    r3 = subprocess.run([sys.executable, "-m", "eval.adjudicate_stage1", "--gt", str(reconciled), "--extracted", str(ext), "--adjudications", str(adj)], capture_output=True, text=True)
    assert r3.returncode == 0, r3.stderr
    assert "precision" in r3.stdout


def test_vertex_smoke_dry_run() -> None:
    r = subprocess.run([sys.executable, "-m", "eval.vertex_smoke"], capture_output=True, text=True)
    assert r.returncode == 0
    assert "Dry-run only" in r.stdout
