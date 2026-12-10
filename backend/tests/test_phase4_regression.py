"""Phase 4 Objective D: Cross-phase regression hardening tests.

Covers confirmed edge defects and previously untested boundary conditions across
Phases 1-4 without duplicating existing module suites:
- VALENGN driver invalid calendar AS_OF_DATE, None function_code, newline injection
- INTCALC / VALENGN Stage 2 silent missing RESULT= driver output handling
- GnuCOBOL runner invalid AS_OF_DATE with missing entrypoint & collect path traversal
- GnuCOBOL runner MAX_OUTPUT_BYTES truncation on collected INTEREST.RPT artifact
- R4 rounding oracle malformed base64 handling
- COMP-3 15-digit S9(13)V99 bounds, negative zero, alternate sign nibbles, overflow
- Semantic diff trailing-minus signs, negative rounding, row-count mismatch, scale equality
- C4 trace mapper copybook file:line preservation
"""

from __future__ import annotations

import base64
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from backend.core.contracts import (
    DiffKind,
    ExtractedRule,
    FixtureOrigin,
    FixtureSplit,
    CanonicalFixture,
    OutputChannel,
    ParityVerdict,
    RuleCategory,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLineRange,
)
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.copybook_parser import decode_comp3, encode_comp3, parse_pic
from backend.sandboxes.gnucobol import runner as cobol_runner
from backend.sandboxes.gnucobol.intcalc_driver import format_intcalc_loader_records, load_intcalc_case
from backend.sandboxes.gnucobol.valengn_driver import format_valengn_input_line, load_valengn_case
from backend.sandboxes.java_jacoco import runner as java_runner
from backend.sandboxes.rounding_oracle import verify_intcalc_rounding
from backend.sandboxes.semantic_diff import classify_diff, compare_interest_rpt
from backend.sandboxes.trace_mapper import normalize_trace_to_jsonl
from backend.stages.stage2_tests import RulePrediction, validate_rules_against_cobol


def _b64(text: str | bytes) -> str:
    raw = text.encode("utf-8") if isinstance(text, str) else text
    return base64.b64encode(raw).decode("ascii")


def test_valengn_driver_rejects_bad_calendar_date_none_fn_and_newlines() -> None:
    base_case = {
        "case_id": "VALENGN-REG-01",
        "module": "VALENGN",
        "split": "repair",
        "as_of_date": "20230229",  # non-leap year Feb 29 (passes regex, invalid calendar date)
        "origin": "manual",
        "inputs": {"function_code": "VDAT", "input_data": "20240229"},
    }
    with pytest.raises(ValueError, match="as_of_date"):
        load_valengn_case(base_case)

    none_fn_case = CanonicalFixture(
        case_id="VALENGN-REG-02",
        module="VALENGN",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={"function_code": None, "input_data": "20240229"},
    )
    with pytest.raises(ValueError, match="function_code"):
        format_valengn_input_line(none_fn_case)

    newline_case = CanonicalFixture(
        case_id="VALENGN-REG-03",
        module="VALENGN",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={"function_code": "VDAT", "input_data": "20240229\nEXTRA"},
    )
    with pytest.raises(ValueError, match="newline"):
        format_valengn_input_line(newline_case)


def test_stage2_valengn_flags_missing_driver_result_marker_as_legacy_error() -> None:
    fixtures = load_valengn_case(
        {
            "case_id": "VALENGN-0001",
            "module": "VALENGN",
            "split": "repair",
            "as_of_date": "20260329",
            "origin": "manual",
            "inputs": {"function_code": "VDAT", "input_data": "20240229"},
        }
    )
    rules = [
        ExtractedRule(
            rule_id="R-VALENGN-001",
            module="VALENGN",
            statement="Validates YYYYMMDD date.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=247, end=312)],
            static_verified=True,
        )
    ]
    preds = [
        RulePrediction(
            test_id="T-VALENGN-0001",
            case_id="VALENGN-0001",
            rule_ids=["R-VALENGN-001"],
            expected_linkage={"LS-RESULT-CODE": "", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
        )
    ]
    sandbox = SandboxClient(
        handler=lambda _t, req: SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=5,
            outputs={"stdout": _b64("UNEXPECTED SILENT STDOUT WITHOUT RESULT\n")},
        )
    )
    outcome = validate_rules_against_cobol(
        module="VALENGN",
        rules=rules,
        fixtures=[fixtures],
        predictions=preds,
        sandbox_client=sandbox,
        run_id="run-valengn-missing-marker",
    )
    assert outcome.passed_cases == 0
    assert outcome.failed_cases == 1
    assert outcome.case_results[0].parity_results[0].verdict == ParityVerdict.LEGACY_ERROR
    assert any("missing_result_marker" in d.legacy for d in outcome.case_results[0].parity_results[0].diffs)


def test_runners_reject_bad_date_even_missing_entry_reject_collect_traversal_and_truncate_artifacts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cobol_client = TestClient(cobol_runner.app)
    java_client = TestClient(java_runner.app)

    # 1. Invalid AS_OF_DATE rejected with HTTP 400 even when entrypoint file is absent from workdir_files
    bad_date_missing_entry = SandboxRunRequest(
        job_id="bad-date-no-entry",
        kind=SandboxKind.COMPILE,
        entrypoint="MISSING.cbl",
        workdir_files={"other.txt": _b64("x")},
        env={"AS_OF_DATE": "20260230"},
    )
    resp = cobol_client.post("/run", json=bad_date_missing_entry.model_dump(mode="json"))
    assert resp.status_code == 400

    # 2. Path traversal in req.collect rejected cleanly with HTTP 400 in both runners
    for app_client, kind, entry in (
        (cobol_client, SandboxKind.COMPILE, "MISSING.cbl"),
        (java_client, SandboxKind.COMPILE, "Missing"),
    ):
        trav_collect = SandboxRunRequest(
            job_id="collect-trav",
            kind=kind,
            entrypoint=entry,
            workdir_files={"a.txt": _b64("ok")},
            collect=["../secret.txt"],
        )
        t_resp = app_client.post("/run", json=trav_collect.model_dump(mode="json"))
        assert t_resp.status_code == 400

    # 3. Collected INTEREST.RPT artifact exceeding MAX_OUTPUT_BYTES triggers truncated=True
    def fake_run_subprocess(cmd, cwd, env, timeout_s, phase):
        if phase == "compile":
            (cwd / "INTCALC_LOADER").write_bytes(b"fake-bin")
            return SandboxStatus.OK, 0, b"", b""
        (cwd / "INTEREST.RPT").write_bytes(b"R" * (cobol_runner.MAX_OUTPUT_BYTES + 256))
        return SandboxStatus.OK, 0, b"OK\n", b""

    monkeypatch.setattr(cobol_runner, "_run_subprocess", fake_run_subprocess)
    trunc_req = SandboxRunRequest(
        job_id="trunc-artifact",
        kind=SandboxKind.RUN,
        entrypoint="INTCALC_LOADER.cbl",
        workdir_files={"INTCALC_LOADER.cbl": _b64("       IDENTIFICATION DIVISION.")},
        collect=["stdout", "INTEREST.RPT"],
    )
    trunc_resp = SandboxRunResponse.model_validate(
        cobol_client.post("/run", json=trunc_req.model_dump(mode="json")).json()
    )
    assert trunc_resp.status == SandboxStatus.OK
    assert trunc_resp.truncated is True
    assert len(base64.b64decode(trunc_resp.outputs["INTEREST.RPT"])) == cobol_runner.MAX_OUTPUT_BYTES


def test_rounding_oracle_malformed_base64_raises_contextual_error() -> None:
    bad_client = SandboxClient(
        handler=lambda _t, req: SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=5,
            outputs={"INTEREST.RPT": "!!!not-base64!!!"},
        )
    )
    with pytest.raises(ValueError, match="INTEREST.RPT"):
        verify_intcalc_rounding(bad_client)


def test_comp3_and_intcalc_driver_15_digit_bounds_and_sign_nibbles() -> None:
    pic = parse_pic("S9(13)V99", usage="COMP-3")

    max_pos = Decimal("9999999999999.99")
    max_neg = Decimal("-9999999999999.99")
    assert decode_comp3(encode_comp3(max_pos, pic), pic) == max_pos
    assert decode_comp3(encode_comp3(max_neg, pic), pic) == max_neg

    # Overflow beyond 13 integer digits must fail
    with pytest.raises(ValueError, match="exceeds"):
        encode_comp3(Decimal("10000000000000.00"), pic)

    # IBM alternate positive nibbles (0xF, 0xA, 0xE) and negative nibble (0xB), plus negative zero
    assert decode_comp3(b"\x00\x00\x00\x00\x00\x00\x12\x3F", pic) == Decimal("1.23")
    assert decode_comp3(b"\x00\x00\x00\x00\x00\x00\x12\x3A", pic) == Decimal("1.23")
    assert decode_comp3(b"\x00\x00\x00\x00\x00\x00\x12\x3E", pic) == Decimal("1.23")
    assert decode_comp3(b"\x00\x00\x00\x00\x00\x00\x12\x3B", pic) == Decimal("-1.23")
    neg_zero = decode_comp3(b"\x00\x00\x00\x00\x00\x00\x00\x0D", pic)
    assert neg_zero == Decimal("0.00") and not neg_zero.is_signed()

    # INTCALC driver preserves 77-char width on max 15-digit negative/positive amounts
    case = load_intcalc_case(
        {
            "case_id": "INTCALC-BOUND-01",
            "module": "INTCALC",
            "split": "repair",
            "as_of_date": "20260329",
            "origin": "boundary",
            "inputs": {
                "accounts": [
                    {
                        "ACCT-NUMBER": "BNKA999999999999",
                        "ACCT-TYPE": "LN",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "-9999999999999.99",
                        "ACCT-INTEREST-RATE": "0.018000",
                        "ACCT-OPEN-DATE": "20240101",
                        "ACCT-LAST-STMT-DATE": "20260228",
                    }
                ]
            },
        }
    )
    rows = format_intcalc_loader_records(case).splitlines()
    assert len(rows) == 1 and len(rows[0]) == 77
    assert "-999999999999999" in rows[0]


def test_semantic_diff_trailing_minus_sign_multi_row_mismatch_and_format_diff() -> None:
    assert classify_diff("$10.50-", "$10.50", pic="S9(13)V99") == DiffKind.SIGN
    assert classify_diff("-$10.50", "-$10.49", pic="S9(13)V99") == DiffKind.ROUNDING
    assert classify_diff("$10,000.00", "10000.00", pic="S9(13)V99") == DiffKind.OTHER

    legacy_multi = (
        " BNKA000100000001 SV          $10,000.00     02.000000% ACT/365    29              $15.89          $10,015.89 \n"
        " BNKA000100000002 LN            $300.00-    01.800000% 30/360      1               $0.02-            $300.02-\n"
    )
    candidate_missing_second = (
        " BNKA000100000001 SV          $10,000.00     02.000000% ACT/365    29              $15.89          $10,015.89 \n"
    )
    res = compare_interest_rpt(case_id="INTCALC-MULTI-RPT", legacy=legacy_multi, candidate=candidate_missing_second)
    assert res.verdict == ParityVerdict.MISMATCH
    assert len(res.diffs) == 1


def test_c4_trace_preserves_copybook_source_file_and_line() -> None:
    raw = (
        "PROGRAM-ID: INTCALC  Line: 20  Section/Paragraph: 9000-DATE-CALC  Source: '/work/samples/cobol-banking-masterclass/DATEUTIL.cpy'\n"
        "PROGRAM-ID: INTCALC  Line: 571  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'\n"
    )
    bundle = normalize_trace_to_jsonl(raw, module="INTCALC", run_id="r-cpy", case_id="INTCALC-0001")
    assert len(bundle.records) == 2
    assert bundle.records[0].file == "DATEUTIL.cpy"
    assert bundle.records[0].line == 20
    assert bundle.records[0].statement is not None
    assert bundle.records[1].file == "INTCALC.cbl"
    assert bundle.records[1].line == 571
