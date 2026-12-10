"""End-to-end Phase 3 integration test tying C15 split, INTCALC loader, R3 clock, R4 rounding, C3 diff, and C4 trace mapping."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from backend.core.contracts import (
    CanonicalFixture,
    DiffKind,
    OutputChannel,
    ParityVerdict,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLocation,
)
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.fixture_split import SplitGuardError, enforce_repair_split_guard
from backend.sandboxes.gnucobol.intcalc_driver import build_intcalc_run_request
from backend.sandboxes.rounding_oracle import verify_intcalc_rounding
from backend.sandboxes.semantic_diff import compare_interest_rpt
from backend.sandboxes.trace_mapper import annotate_parity_diffs_with_trace, normalize_trace_to_jsonl


def test_phase3_end_to_end_intcalc_mismatch_traces_to_line_571(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    heldout_case = CanonicalFixture.model_validate(
        json.loads((repo_root / "fixtures" / "INTCALC" / "INTCALC-0004" / "case.json").read_text(encoding="utf-8"))
    )
    repair_case = CanonicalFixture.model_validate(
        json.loads((repo_root / "fixtures" / "INTCALC" / "INTCALC-0001" / "case.json").read_text(encoding="utf-8"))
    )
    split_path = repo_root / "fixtures" / "INTCALC" / "split.json"

    # C15 guard blocks held-out INTCALC-0004 from repair and permits repair INTCALC-0001
    with pytest.raises(SplitGuardError):
        enforce_repair_split_guard([heldout_case], split_path=split_path)
    assert len(enforce_repair_split_guard([repair_case], split_path=split_path)) == 1

    # Simulated GnuCOBOL sandbox run for INTCALC-0004 (100.00 * 0.018 * 1 / 360 = 0.005 -> 0.01)
    cobol_rpt = (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        " BNKA000100000004 LN              $100.00     01.800000% 30/360      1               $0.01          $100.01 \n"
    )
    java_wrong_rpt = (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        " BNKA000100000004 LN              $100.00     01.800000% 30/360      1               $0.00          $100.00 \n"
    )
    trace_raw = "\n".join(
        [
            "PROGRAM-ID: INTCALC\tLine: 249\tSection/Paragraph: 0000-MAIN-CONTROL\tSource: 'INTCALC.cbl'",
            "PROGRAM-ID: INTCALC\tLine: 303\tSection/Paragraph: 2000-DEMONSTRATE-CONVENTIONS\tSource: 'INTCALC.cbl'",
            "PROGRAM-ID: INTCALC\tLine: 571\tSection/Paragraph: 3100-CALC-ACCOUNT-INTEREST\tSource: 'INTCALC.cbl'",
            "PROGRAM-ID: INTCALC\tLine: 592\tSection/Paragraph: 3100-CALC-ACCOUNT-INTEREST\tSource: 'INTCALC.cbl'",
            "PROGRAM-ID: INTCALC\tLine: 595\tSection/Paragraph: 3100-CALC-ACCOUNT-INTEREST\tSource: 'INTCALC.cbl'",
        ]
    )

    def fake_cobol(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        assert target == "cobol"
        assert req.env["AS_OF_DATE"] == "20260310"
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=25,
            outputs={
                "INTEREST.RPT": base64.b64encode(cobol_rpt.encode("utf-8")).decode("ascii"),
                "trace": base64.b64encode(trace_raw.encode("utf-8")).decode("ascii"),
            },
        )

    client = SandboxClient(handler=fake_cobol)
    req = build_intcalc_run_request(heldout_case.model_dump(mode="json"))
    resp = client.run_cobol(req)
    actual_rpt = base64.b64decode(resp.outputs["INTEREST.RPT"]).decode("utf-8")
    actual_trace = base64.b64decode(resp.outputs["trace"]).decode("utf-8")

    parity = compare_interest_rpt(
        case_id=heldout_case.case_id,
        legacy=actual_rpt,
        candidate=java_wrong_rpt,
    )
    assert parity.channel == OutputChannel.INTEREST_RPT
    assert parity.verdict == ParityVerdict.MISMATCH
    assert parity.diffs[0].field == "INT-AMT"
    assert parity.diffs[0].kind == DiffKind.ROUNDING

    trace_jsonl_path = tmp_path / "trace.jsonl"
    bundle = normalize_trace_to_jsonl(
        actual_trace,
        module="INTCALC",
        run_id="run-p3-e2e",
        case_id=heldout_case.case_id,
        output_path=trace_jsonl_path,
    )
    annotated = annotate_parity_diffs_with_trace(parity, trace_records=bundle.records, module="INTCALC")
    assert annotated.diffs[0].legacy_source == SourceLocation(file="INTCALC.cbl", line=571)
    assert trace_jsonl_path.is_file()

    # Verify R4 rounding oracle matches half_away_from_zero on the same boundary logic
    def fake_r4(target: str, r: SandboxRunRequest) -> SandboxRunResponse:
        accts = base64.b64decode(r.workdir_files["intcalc_accounts.txt"]).decode("utf-8").splitlines()
        anum = accts[0][:16].strip()
        vals = {
            "R4HALFUP00000001": ("100.00", "0.01", "100.01"),
            "R4HALFUP00000002": ("300.00", "0.02", "300.02"),
            "R4HALFUP00000003": ("500.00", "0.03", "500.03"),
        }[anum]
        rpt = (
            " INTEREST ACCRUAL REPORT\n"
            f" {anum:<16s} LN          {('$' + vals[0]):>11s}     01.800000% 30/360      1               {('$' + vals[1]):>6s}          {('$' + vals[2]):>8s} \n"
        )
        return SandboxRunResponse(
            job_id=r.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"INTEREST.RPT": base64.b64encode(rpt.encode("utf-8")).decode("ascii")},
        )

    r4_report = verify_intcalc_rounding(SandboxClient(handler=fake_r4))
    assert r4_report.observed_rule == "half_away_from_zero"
    assert r4_report.comment_contradiction_confirmed is True
