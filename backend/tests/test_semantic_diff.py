"""Focused tests for C3 copybook-aware semantic diff (backend.sandboxes.semantic_diff)."""

from __future__ import annotations

import base64
import shutil

import pytest
from fastapi.testclient import TestClient

from backend.core.contracts import (
    DiffKind,
    OutputChannel,
    ParityVerdict,
    SandboxKind,
    SandboxRunRequest,
    SandboxStatus,
    SourceLocation,
)
from backend.sandboxes.copybook_parser import load_standard_copybooks
from backend.sandboxes.java_jacoco import runner as java_runner
from backend.sandboxes.semantic_diff import (
    classify_diff,
    compare_interest_rpt,
    compare_linkage,
    compare_outputs,
    compare_stdout,
)


def test_seeded_001_rounding_regression_1050_vs_1049() -> None:
    """Required Phase 2 regression test: 10.50 vs 10.49 seeded 0.01 discrepancy -> mismatch + rounding."""
    # Direct INTEREST.RPT scalar/line comparison
    res_direct = compare_outputs(
        case_id="INTCALC-SEED-001",
        channel=OutputChannel.INTEREST_RPT,
        legacy="10.50",
        candidate="10.49",
        legacy_sources={"INT-AMT": SourceLocation(file="INTCALC.cbl", line=571)},
    )
    assert res_direct.verdict == ParityVerdict.MISMATCH
    assert res_direct.channel == OutputChannel.INTEREST_RPT
    assert len(res_direct.diffs) == 1
    diff = res_direct.diffs[0]
    assert diff.legacy == "10.50"
    assert diff.candidate == "10.49"
    assert diff.kind == DiffKind.ROUNDING
    assert diff.legacy_source == SourceLocation(file="INTCALC.cbl", line=571)

    # Full INTCALC INTEREST.RPT formatted report row with seeded 0.01 discrepancy
    legacy_rpt = (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        " BNKA000100000011 SV          $10,000.00     02.000000% ACT/365    30              $10.50          $10,010.50 \n"
    )
    candidate_rpt = (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        " BNKA000100000011 SV          $10,000.00     02.000000% ACT/365    30              $10.49          $10,010.49 \n"
    )
    res_rpt = compare_interest_rpt(case_id="INTCALC-SEED-002", legacy=legacy_rpt, candidate=candidate_rpt)
    assert res_rpt.verdict == ParityVerdict.MISMATCH
    assert len(res_rpt.diffs) == 2
    assert res_rpt.diffs[0].field == "INT-AMT"
    assert res_rpt.diffs[0].pic == "S9(13)V99"
    assert res_rpt.diffs[0].kind == DiffKind.ROUNDING
    assert res_rpt.diffs[1].field == "NEW-BAL"
    assert res_rpt.diffs[1].kind == DiffKind.ROUNDING

    # Structured record comparison
    res_rec = compare_outputs(
        case_id="INTCALC-SEED-003",
        channel=OutputChannel.INTEREST_RPT,
        legacy=[{"ACCT-NUMBER": "BNKA000100000011", "INT-AMT": "10.50"}],
        candidate=[{"ACCT-NUMBER": "BNKA000100000011", "INT-AMT": "10.49"}],
    )
    assert res_rec.verdict == ParityVerdict.MISMATCH
    assert res_rec.diffs[0].kind == DiffKind.ROUNDING


def test_classify_all_six_diff_kinds() -> None:
    assert classify_diff("10.50", "10.49", pic="S9(13)V99") == DiffKind.ROUNDING
    assert classify_diff("10.50", "10.00", pic="S9(13)V99") == DiffKind.TRUNCATION
    assert classify_diff("-123.45", "123.45", pic="S9(13)V99") == DiffKind.SIGN
    assert classify_diff("20260329", "20260330", pic="9(8)", field_name="ACCT-OPEN-DATE") == DiffKind.DATE
    assert classify_diff("VALUE  ", "VALUE") == DiffKind.WHITESPACE
    assert classify_diff("1001", "1005", pic="X(4)") == DiffKind.OTHER


def test_compare_linkage_with_copybook_and_driver_lines() -> None:
    books = load_standard_copybooks()
    acct_copy = books["ACCTREC.cpy"]

    # Driver-style stdout lines parsed into linkage channel
    leg_driver = "RESULT=Y\nERROR_CODE=    \nERROR_MESSAGE=" + (" " * 80) + "\n"
    cand_dict = {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}
    matched = compare_linkage(case_id="VALENGN-0001", legacy=leg_driver, candidate=cand_dict)
    assert matched.verdict == ParityVerdict.MATCH
    assert matched.diffs == []

    # Strict whitespace catches trailing padding
    strict_res = compare_linkage(
        case_id="VALENGN-0001",
        legacy=leg_driver,
        candidate=cand_dict,
        whitespace_mode="strict",
    )
    assert strict_res.verdict == ParityVerdict.MISMATCH
    assert all(d.kind == DiffKind.WHITESPACE for d in strict_res.diffs)

    # Copybook PIC resolution for ACCT-CURRENT-BAL
    bal_res = compare_linkage(
        case_id="ACCT-0001",
        legacy={"ACCT-CURRENT-BAL": "10.50", "ACCT-OPEN-DATE": "20260329"},
        candidate={"ACCT-CURRENT-BAL": "10.49", "ACCT-OPEN-DATE": "20260330"},
        copybook=acct_copy,
    )
    assert bal_res.verdict == ParityVerdict.MISMATCH
    by_field = {d.field: d for d in bal_res.diffs}
    assert by_field["ACCT-CURRENT-BAL"].pic == "S9(13)V99"
    assert by_field["ACCT-CURRENT-BAL"].kind == DiffKind.ROUNDING
    assert by_field["ACCT-OPEN-DATE"].pic == "9(8)"
    assert by_field["ACCT-OPEN-DATE"].kind == DiffKind.DATE


def test_compare_stdout_channel() -> None:
    match_res = compare_stdout(
        case_id="VALENGN-FULL-1",
        legacy_text="  Full validation passed for 20260329        \n",
        candidate_text="  Full validation passed for 20260329\n",
    )
    assert match_res.verdict == ParityVerdict.MATCH

    mismatch_res = compare_stdout(
        case_id="VALENGN-FULL-2",
        legacy_text="  Full validation passed for 20260329\n",
        candidate_text="  Full validation passed for BNKA000100000011\n",
    )
    assert mismatch_res.verdict == ParityVerdict.MISMATCH
    assert mismatch_res.diffs[0].kind == DiffKind.OTHER


@pytest.mark.skipif(
    shutil.which("javac") is None or shutil.which("java") is None,
    reason="Local JDK (javac/java) not available",
)
def test_java_runner_real_execution_rounding_mismatch() -> None:
    """Compile and run real Java BigDecimal code via java_jacoco runner and detect 10.50 vs 10.49 rounding diff."""
    java_code = (
        "package com.codevouch.gen.intcalc;\n"
        "import java.math.BigDecimal;\n"
        "import java.math.RoundingMode;\n"
        "public class IntcalcTranslation {\n"
        "    public static void main(String[] args) {\n"
        "        BigDecimal amt = new BigDecimal(\"10.494\").setScale(2, RoundingMode.HALF_UP);\n"
        "        System.out.println(amt.toPlainString());\n"
        "    }\n"
        "}\n"
    )
    client = TestClient(java_runner.app)
    req = SandboxRunRequest(
        job_id="java-rounding-regression",
        kind=SandboxKind.RUN,
        workdir_files={
            "src/com/codevouch/gen/intcalc/IntcalcTranslation.java": base64.b64encode(
                java_code.encode("utf-8")
            ).decode("ascii")
        },
        entrypoint="com.codevouch.gen.intcalc.IntcalcTranslation",
        collect=["stdout", "stderr"],
    )
    resp = client.post("/run", json=req.model_dump(mode="json"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == SandboxStatus.OK.value
    assert body["exit_code"] == 0
    candidate_out = base64.b64decode(body["outputs"]["stdout"]).decode("utf-8")

    parity = compare_outputs(
        case_id="INTCALC-JAVA-SEED-001",
        channel=OutputChannel.INTEREST_RPT,
        legacy="10.50",
        candidate=candidate_out,
    )
    assert parity.verdict == ParityVerdict.MISMATCH
    assert len(parity.diffs) == 1
    assert parity.diffs[0].kind == DiffKind.ROUNDING
