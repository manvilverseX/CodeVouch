"""Phase 4 Objective C: Cross-module non-Docker integration tests.

Exercises full local integration boundaries across:
- Canonical fixture loading (VALENGN 0001..0009 and INTCALC 0001..0010)
- Driver request construction (build_valengn_run_request / build_intcalc_run_request)
- GnuCOBOL & Java runner FastAPI endpoints (/health, /run) via TestClient
- Stage 2 dual-module validation with GeminiClient predictions, C15 split guard,
  R4 empirical rounding oracle, C4 trace-to-line attribution, and AS_OF_DATE pinning
- Sandbox failure & malformed output handling
"""

from __future__ import annotations

import base64
import json
import shutil
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.core.contracts import (
    DiffKind,
    ExtractedRule,
    FixtureSplit,
    ParityVerdict,
    RuleCategory,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLineRange,
    SourceLocation,
)
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.gnucobol import runner as cobol_runner
from backend.sandboxes.java_jacoco import runner as java_runner
from backend.stages.stage2_tests import (
    RulePrediction,
    Stage2Error,
    load_module_cases,
    validate_rules_against_cobol,
)


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _valengn_rules() -> list[ExtractedRule]:
    return [
        ExtractedRule(
            rule_id="R-VALENGN-001",
            module="VALENGN",
            statement="Validates YYYYMMDD leap-year dates.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=247, end=312)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-002",
            module="VALENGN",
            statement="Validates bank prefix against approved codes.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=186, end=237)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-003",
            module="VALENGN",
            statement="Validates 15-digit amount field.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=320, end=339)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-004",
            module="VALENGN",
            statement="Computes Luhn checksum mod 10.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=358, end=422)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-005",
            module="VALENGN",
            statement="FULL validation runs account then date checks and displays confirmation.",
            category=RuleCategory.IO,
            lines=[SourceLineRange(file="VALENGN.cbl", start=430, end=447)],
            static_verified=True,
        ),
    ]


def _intcalc_rules() -> list[ExtractedRule]:
    return [
        ExtractedRule(
            rule_id="R-INTCALC-001",
            module="INTCALC",
            statement="Computes daily interest with COBOL ROUNDED (half away from zero).",
            category=RuleCategory.ROUNDING,
            lines=[SourceLineRange(file="INTCALC.cbl", start=571, end=575)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-INTCALC-002",
            module="INTCALC",
            statement="Selects ACT/365, ACT/360, or 30/360 daycount convention.",
            category=RuleCategory.DAYCOUNT,
            lines=[SourceLineRange(file="INTCALC.cbl", start=521, end=537)],
            static_verified=True,
        ),
    ]


def _make_rpt(
    acct_num: str,
    acct_type: str,
    bal: str,
    rate_pct: str,
    conv: str,
    days: int,
    int_amt: str,
    new_bal: str,
) -> str:
    return (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        f" {acct_num:<16s} {acct_type:<4s} {('$' + bal):>15s}     {rate_pct}% {conv:<7s} {days:>5d} {('$' + int_amt):>19s} {('$' + new_bal):>19s} \n"
    )


def test_valengn_full_9_cases_http_integration_and_clock_determinism(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """All 9 canonical VALENGN cases run deterministically through cobol_runner /run."""
    observed_as_of_dates: list[str] = []

    def fake_run_subprocess(
        cmd: list[str],
        cwd: Path,
        env: dict[str, str],
        timeout_s: int,
        phase: str,
    ) -> tuple[SandboxStatus, int, bytes, bytes]:
        if phase == "compile":
            assert "-ftraceall" in cmd
            assert "-I" in cmd
            (cwd / "VALENGN_DRIVER").write_bytes(b"fake-bin")
            return SandboxStatus.OK, 0, b"", b""

        assert (cwd / "samples" / "cobol-banking-masterclass" / "VALENGN.cbl").is_file()
        assert (cwd / "samples" / "cobol-banking-masterclass" / "ERRCODES.cpy").is_file()
        assert (cwd / "VALENGN_DRIVER.cbl").is_file()

        as_of = env.get("AS_OF_DATE", "")
        assert as_of == "20260329"
        assert env.get("COB_CURRENT_DATE", "").startswith("2026/03/29")
        observed_as_of_dates.append(as_of)

        raw_input = (cwd / "valengn_input.txt").read_text(encoding="utf-8").rstrip("\r\n")
        fn = raw_input[:4]
        data = raw_input[4:84].ljust(80)

        res = "Y"
        err_code = "    "
        err_msg = " " * 80
        sub_out = ""
        trace_lines = [
            f"PROGRAM-ID: VALENGN  Line: 154  Section/Paragraph: 0000-MAIN-DISPATCH  Source: '{cwd}/samples/cobol-banking-masterclass/VALENGN.cbl'",
        ]

        if fn == "VDAT":
            trace_lines.append(
                "PROGRAM-ID: VALENGN  Line: 248  Section/Paragraph: 2000-VALIDATE-DATE  Source: 'VALENGN.cbl'"
            )
            if data[:8] == "20230229":
                res = "N"
                err_code = "1005"
                err_msg = "Day must be between 01 and 28 for month 02".ljust(80)
        elif fn == "VACT":
            trace_lines.append(
                "PROGRAM-ID: VALENGN  Line: 186  Section/Paragraph: 1000-VALIDATE-ACCOUNT-NUMBER  Source: 'VALENGN.cbl'"
            )
            if data[:4] not in ("BNKA", "BNKB", "BNKC", "CRDU", "SAVL"):
                res = "N"
                err_code = "1001"
                err_msg = "Invalid bank code in account number".ljust(80)
        elif fn == "VAMT":
            trace_lines.append(
                "PROGRAM-ID: VALENGN  Line: 320  Section/Paragraph: 3000-VALIDATE-AMOUNT  Source: 'VALENGN.cbl'"
            )
        elif fn == "LUHN":
            trace_lines.append(
                "PROGRAM-ID: VALENGN  Line: 358  Section/Paragraph: 4000-LUHN-CHECK  Source: 'VALENGN.cbl'"
            )
            if data.strip() == "4539148803436468":
                res = "N"
                err_code = "1010"
                err_msg = "Luhn check failed (sum=00081, mod=1)".ljust(80)
        elif fn == "FULL":
            trace_lines.extend(
                [
                    "PROGRAM-ID: VALENGN  Line: 430  Section/Paragraph: 5000-FULL-VALIDATION  Source: 'VALENGN.cbl'",
                    "PROGRAM-ID: VALENGN  Line: 186  Section/Paragraph: 1000-VALIDATE-ACCOUNT-NUMBER  Source: 'VALENGN.cbl'",
                    "PROGRAM-ID: VALENGN  Line: 247  Section/Paragraph: 2000-VALIDATE-DATE  Source: 'VALENGN.cbl'",
                ]
            )
            if data[20:28] == "20230229":
                res = "N"
                err_code = "1005"
                err_msg = "Day must be between 01 and 28 for month 02".ljust(80)
            else:
                trace_lines.append(
                    "PROGRAM-ID: VALENGN  Line: 445  Section/Paragraph: 5000-FULL-VALIDATION  Source: 'VALENGN.cbl'"
                )
                sub_out = f"  Full validation passed for {data[20:28]}        \n"

        if "COB_TRACE_FILE" in env:
            Path(env["COB_TRACE_FILE"]).write_text("\n".join(trace_lines) + "\n", encoding="utf-8")

        driver_out = (
            f"{sub_out}"
            f"RESULT={res}\n"
            f"ERROR_CODE={err_code}\n"
            f"ERROR_MESSAGE={err_msg}\n"
            f"AS_OF_DATE={as_of}\n"
        )
        return SandboxStatus.OK, 0, driver_out.encode("utf-8"), b""

    monkeypatch.setattr(cobol_runner, "_run_subprocess", fake_run_subprocess)
    http_client = TestClient(cobol_runner.app)
    sandbox = SandboxClient(
        handler=lambda _target, req: SandboxRunResponse.model_validate(
            http_client.post("/run", json=req.model_dump(mode="json")).json()
        )
    )

    gemini_payload = {
        "predictions": [
            {"case_id": "VALENGN-0001", "rule_ids": ["R-VALENGN-001"], "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}, "expected_stdout": ""},
            {"case_id": "VALENGN-0002", "rule_ids": ["R-VALENGN-001"], "expected_linkage": {"LS-RESULT-CODE": "N", "LS-ERROR-CODE": "1005", "LS-ERROR-MESSAGE": "Day must be between 01 and 28 for month 02"}, "expected_stdout": ""},
            {"case_id": "VALENGN-0003", "rule_ids": ["R-VALENGN-002"], "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}, "expected_stdout": ""},
            {"case_id": "VALENGN-0004", "rule_ids": ["R-VALENGN-002"], "expected_linkage": {"LS-RESULT-CODE": "N", "LS-ERROR-CODE": "1001", "LS-ERROR-MESSAGE": "Invalid bank code in account number"}, "expected_stdout": ""},
            {"case_id": "VALENGN-0005", "rule_ids": ["R-VALENGN-003"], "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}, "expected_stdout": ""},
            {"case_id": "VALENGN-0006", "rule_ids": ["R-VALENGN-004"], "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}, "expected_stdout": ""},
            {"case_id": "VALENGN-0007", "rule_ids": ["R-VALENGN-004"], "expected_linkage": {"LS-RESULT-CODE": "N", "LS-ERROR-CODE": "1010", "LS-ERROR-MESSAGE": "Luhn check failed (sum=00081, mod=1)"}, "expected_stdout": ""},
            {"case_id": "VALENGN-0008", "rule_ids": ["R-VALENGN-005"], "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}, "expected_stdout": "  Full validation passed for 20260329"},
            {"case_id": "VALENGN-0009", "rule_ids": ["R-VALENGN-005"], "expected_linkage": {"LS-RESULT-CODE": "N", "LS-ERROR-CODE": "1005", "LS-ERROR-MESSAGE": "Day must be between 01 and 28 for month 02"}, "expected_stdout": ""},
        ]
    }
    gemini = GeminiClient(
        sdk_caller=lambda _m, _p, _t, _s: (json.dumps(gemini_payload), 600, 300),
        sleep_fn=lambda _: None,
    )

    rules = _valengn_rules()
    fixtures = load_module_cases("VALENGN")
    assert len(fixtures) == 9

    # Run 1 under host clock A / timezone A
    monkeypatch.setenv("TZ", "America/New_York")
    monkeypatch.setattr(time, "time", lambda: 1700000000.0)
    outcome_a = validate_rules_against_cobol(
        module="VALENGN",
        rules=rules,
        fixtures=fixtures,
        sandbox_client=sandbox,
        gemini_client=gemini,
        run_id="run-valengn-det",
    )

    # Run 2 under host clock B / timezone B
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    monkeypatch.setattr(time, "time", lambda: 1900000000.0)
    outcome_b = validate_rules_against_cobol(
        module="VALENGN",
        rules=rules,
        fixtures=fixtures,
        sandbox_client=sandbox,
        gemini_client=gemini,
        run_id="run-valengn-det",
    )

    assert len(observed_as_of_dates) == 18
    assert outcome_a.total_cases == 9
    assert outcome_a.passed_cases == 9
    assert outcome_a.failed_cases == 0
    assert outcome_a.rule_validation_pass_rate == 1.0
    assert outcome_a.case_results == outcome_b.case_results
    assert outcome_a.coverage == outcome_b.coverage
    assert "branch" not in outcome_a.model_dump_json().lower()


def test_intcalc_full_stage2_http_gemini_c15_rounding_c4_and_unresolved_trace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """INTCALC flows through GeminiClient -> build_intcalc_run_request -> /run -> C15 -> R4 -> C4."""
    def fake_run_subprocess(
        cmd: list[str],
        cwd: Path,
        env: dict[str, str],
        timeout_s: int,
        phase: str,
    ) -> tuple[SandboxStatus, int, bytes, bytes]:
        if phase == "compile":
            assert "-ftraceall" in cmd
            assert "-I" in cmd
            (cwd / "INTCALC_LOADER").write_bytes(b"fake-bin")
            return SandboxStatus.OK, 0, b"", b""

        assert (cwd / "samples" / "cobol-banking-masterclass" / "INTCALC.cbl").is_file()
        assert (cwd / "samples" / "cobol-banking-masterclass" / "ACCTREC.cpy").is_file()
        assert (cwd / "INTCALC_LOADER.cbl").is_file()
        as_of = env.get("AS_OF_DATE", "")
        assert len(as_of) == 8 and as_of.isdigit()
        assert env.get("COB_CURRENT_DATE", "").startswith(f"{as_of[:4]}/{as_of[4:6]}/{as_of[6:8]}")

        acct_line = (cwd / "intcalc_accounts.txt").read_text(encoding="utf-8").splitlines()[0]
        acct_num = acct_line[:16].strip()

        r4_outputs = {
            "R4HALFUP00000001": ("100.00", "0.01", "100.01"),
            "R4HALFUP00000002": ("300.00", "0.02", "300.02"),
            "R4HALFUP00000003": ("500.00", "0.03", "500.03"),
        }
        if acct_num in r4_outputs:
            bal, int_amt, new_bal = r4_outputs[acct_num]
            rpt = _make_rpt(acct_num, "LN", bal, "01.800000", "30/360", 1, int_amt, new_bal)
            (cwd / "INTEREST.RPT").write_text(rpt, encoding="utf-8")
            return SandboxStatus.OK, 0, b"R4\n", b""

        trace_text = ""
        if acct_num == "BNKA000100000001":
            rpt = _make_rpt(acct_num, "SV", "10,000.00", "02.000000", "ACT/365", 29, "15.89", "10,015.89")
            trace_text = (
                "PROGRAM-ID: INTCALC  Line: 249  Section/Paragraph: 0000-MAIN-CONTROL  Source: 'INTCALC.cbl'\n"
                "PROGRAM-ID: INTCALC  Line: 571  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'\n"
            )
        elif acct_num == "BNKA000100000002":
            rpt = _make_rpt(acct_num, "MM", "250,000.00", "04.850000", "ACT/360", 29, "976.74", "250,976.74")
            trace_text = (
                "PROGRAM-ID: INTCALC  Line: 249  Section/Paragraph: 0000-MAIN-CONTROL  Source: 'INTCALC.cbl'\n"
                "PROGRAM-ID: INTCALC  Line: 521  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'\n"
                "PROGRAM-ID: INTCALC  Line: 571  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'\n"
                "PROGRAM-ID: INTCALC  Line: 595  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'\n"
            )
        else:
            # Unresolved trace metadata: malformed/non-attributed trace lines (must NOT invent line numbers)
            rpt = _make_rpt(acct_num, "CD", "50,000.00", "04.250000", "ACT/360", 29, "171.18", "50,171.18")
            trace_text = "MALFORMED TRACE LINE WITHOUT FILE OR LINE\n"

        if "COB_TRACE_FILE" in env:
            Path(env["COB_TRACE_FILE"]).write_text(trace_text, encoding="utf-8")
        (cwd / "INTEREST.RPT").write_text(rpt, encoding="utf-8")
        return SandboxStatus.OK, 0, b"Calculation Date: 20260329\n", b""

    monkeypatch.setattr(cobol_runner, "_run_subprocess", fake_run_subprocess)
    http_client = TestClient(cobol_runner.app)
    sandbox = SandboxClient(
        handler=lambda _target, req: SandboxRunResponse.model_validate(
            http_client.post("/run", json=req.model_dump(mode="json")).json()
        )
    )

    all_intcalc = load_module_cases("INTCALC")
    repair_cases = [fx for fx in all_intcalc if fx.split == FixtureSplit.REPAIR][:3]
    heldout_case = next(fx for fx in all_intcalc if fx.split == FixtureSplit.HELDOUT)

    # 1. C15 guard blocks held-out fixture AND tampered split manifest fails closed
    with pytest.raises(Stage2Error) as heldout_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=_intcalc_rules(),
            fixtures=[heldout_case],
            predictions=[RulePrediction(test_id="T-INTCALC-0001", case_id=heldout_case.case_id, expected_interest_rpt="")],
            sandbox_client=sandbox,
            enforce_repair_only=True,
        )
    assert heldout_exc.value.code == "C15_HELDOUT_VIOLATION"

    tampered_split = tmp_path / "split.json"
    orig_split = json.loads(Path("fixtures/INTCALC/split.json").read_text(encoding="utf-8"))
    orig_split["integrity_sha256"] = "0" * 64
    tampered_split.write_text(json.dumps(orig_split), encoding="utf-8")
    with pytest.raises(Stage2Error) as tamper_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=_intcalc_rules(),
            fixtures=repair_cases[:1],
            predictions=[RulePrediction(test_id="T-INTCALC-0001", case_id=repair_cases[0].case_id, expected_interest_rpt="")],
            sandbox_client=sandbox,
            split_path=tampered_split,
            enforce_repair_only=True,
        )
    assert tamper_exc.value.code == "C15_HELDOUT_VIOLATION"

    # 2. Full Stage 2 flow via GeminiClient predictions=None on first 3 repair cases
    gemini_prompts: list[str] = []
    gemini_payload = {
        "predictions": [
            {
                "case_id": repair_cases[0].case_id,
                "rule_ids": ["R-INTCALC-001", "R-INTCALC-002"],
                "expected_interest_rpt": _make_rpt("BNKA000100000001", "SV", "10,000.00", "02.000000", "ACT/365", 29, "15.89", "10,015.89"),
            },
            {
                "case_id": repair_cases[1].case_id,
                "rule_ids": ["R-INTCALC-001"],
                "expected_interest_rpt": _make_rpt("BNKA000100000002", "MM", "250,000.00", "04.850000", "ACT/360", 29, "976.73", "250,976.73"),
            },
            {
                "case_id": repair_cases[2].case_id,
                "rule_ids": ["R-UNATTRIBUTED"],
                "expected_interest_rpt": _make_rpt("BNKA000100000003", "CD", "50,000.00", "04.250000", "ACT/360", 29, "171.17", "50,171.17"),
            },
        ]
    }

    def gemini_caller(_model: str, prompt: str, _temp: float, _seed: int | None) -> tuple[str, int, int]:
        gemini_prompts.append(prompt)
        return json.dumps(gemini_payload), 800, 400

    outcome = validate_rules_against_cobol(
        module="INTCALC",
        rules=_intcalc_rules(),
        fixtures=repair_cases,
        predictions=None,
        sandbox_client=sandbox,
        gemini_client=GeminiClient(sdk_caller=gemini_caller, sleep_fn=lambda _: None),
        run_id="run-intcalc-p4",
        enforce_repair_only=True,
        verify_rounding=True,
    )

    assert len(gemini_prompts) == 1
    assert heldout_case.case_id not in gemini_prompts[0]
    assert outcome.total_cases == 3
    assert outcome.passed_cases == 1
    assert outcome.failed_cases == 2
    assert outcome.split_verified is True
    assert outcome.rounding_observed_rule == "half_away_from_zero"
    assert outcome.rounding_comment_contradiction is True
    assert outcome.ledger_entry is not None

    case2_flags = [f for f in outcome.mismatch_flags if f.case_id == repair_cases[1].case_id]
    assert len(case2_flags) == 2
    int_amt_flag = next(f for f in case2_flags if f.field == "INT-AMT")
    assert int_amt_flag.kind == DiffKind.ROUNDING
    assert int_amt_flag.legacy_source == SourceLocation(file="INTCALC.cbl", line=571)

    case3_flags = [f for f in outcome.mismatch_flags if f.case_id == repair_cases[2].case_id]
    assert case3_flags
    assert all(f.legacy_source is None for f in case3_flags)


@pytest.mark.parametrize(
    "sim_mode,expected_fragment",
    [
        ("compile_error", "syntax error"),
        ("runtime_error", "runtime abort"),
        ("timeout", "timeout"),
        ("oom", "oom"),
        ("empty_rpt", "missing_or_empty"),
        ("malformed_b64", "malformed_base64"),
    ],
)
def test_stage2_flags_sandbox_failures_and_malformed_outputs_as_legacy_error(
    monkeypatch: pytest.MonkeyPatch,
    sim_mode: str,
    expected_fragment: str,
) -> None:
    """Sandbox compile/runtime/timeout/OOM errors and missing/malformed OK outputs never yield false MATCH."""
    fixtures = load_module_cases("INTCALC")[:1]
    preds = [RulePrediction(test_id="T-INTCALC-0001", case_id=fixtures[0].case_id, rule_ids=["R-INTCALC-001"], expected_interest_rpt="")]

    if sim_mode in ("empty_rpt", "malformed_b64"):
        def direct_handler(_target: str, req: SandboxRunRequest) -> SandboxRunResponse:
            outputs = (
                {"stdout": _b64("ok\n"), "INTEREST.RPT": _b64("   ")}
                if sim_mode == "empty_rpt"
                else {"stdout": _b64("ok\n"), "INTEREST.RPT": "!!!not-valid-base64!!!"}
            )
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=5,
                outputs=outputs,
            )

        sandbox = SandboxClient(handler=direct_handler)
    else:
        def fake_run_subprocess(
            cmd: list[str],
            cwd: Path,
            env: dict[str, str],
            timeout_s: int,
            phase: str,
        ) -> tuple[SandboxStatus, int, bytes, bytes]:
            if phase == "compile":
                if sim_mode == "compile_error":
                    return SandboxStatus.COMPILE_ERROR, 1, b"", b"cobc: syntax error"
                (cwd / "INTCALC_LOADER").write_bytes(b"fake-bin")
                return SandboxStatus.OK, 0, b"", b""
            if sim_mode == "runtime_error":
                return SandboxStatus.RUNTIME_ERROR, 2, b"", b"runtime abort"
            if sim_mode == "timeout":
                return SandboxStatus.TIMEOUT, -1, b"", b""
            return SandboxStatus.OOM, 137, b"", b""

        monkeypatch.setattr(cobol_runner, "_run_subprocess", fake_run_subprocess)
        http_client = TestClient(cobol_runner.app)
        sandbox = SandboxClient(
            handler=lambda _t, req: SandboxRunResponse.model_validate(
                http_client.post("/run", json=req.model_dump(mode="json")).json()
            )
        )

    outcome = validate_rules_against_cobol(
        module="INTCALC",
        rules=_intcalc_rules(),
        fixtures=fixtures,
        predictions=preds,
        sandbox_client=sandbox,
        run_id=f"run-err-{sim_mode}",
    )

    assert outcome.total_cases == 1
    assert outcome.passed_cases == 0
    assert outcome.failed_cases == 1
    assert outcome.rule_validation_pass_rate == 0.0
    parity = outcome.case_results[0].parity_results[0]
    assert parity.verdict == ParityVerdict.LEGACY_ERROR
    assert any(expected_fragment in diff.legacy.lower() for diff in parity.diffs)


def test_runners_health_degraded_predecode_workdir_cap_and_java_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify both runners report degraded health properly, block oversized b64 pre-decode, and pass validated env."""
    monkeypatch.setattr(cobol_runner, "_is_dir_writable", lambda _p: False)
    monkeypatch.setattr(java_runner, "_is_dir_writable", lambda _p: False)
    for app_obj, expected_service, compiler_key in (
        (cobol_runner.app, "sandbox-cobol", "cobc_available"),
        (java_runner.app, "sandbox-java", "javac_available"),
    ):
        client = TestClient(app_obj)
        health = client.get("/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "degraded"
        assert body["service"] == expected_service
        assert body["workdir_writable"] is False
        assert compiler_key in body and "workdir" in body

    monkeypatch.undo()

    orig_b64decode = base64.b64decode
    max_b64_len = ((cobol_runner.MAX_WORKDIR_BYTES * 4) // 3) + 4

    def guarded_b64decode(s: Any, *args: Any, **kwargs: Any) -> bytes:
        if isinstance(s, (str, bytes)) and len(s) > max_b64_len:
            raise AssertionError("base64.b64decode was called on oversized payload before pre-decode length check")
        return orig_b64decode(s, *args, **kwargs)

    monkeypatch.setattr(cobol_runner.base64, "b64decode", guarded_b64decode)
    monkeypatch.setattr(java_runner.base64, "b64decode", guarded_b64decode)

    oversized_b64 = "QUFB" * ((cobol_runner.MAX_WORKDIR_BYTES // 3) + 100)
    for app_obj, kind, entry in (
        (cobol_runner.app, SandboxKind.RUN, "MAIN.cbl"),
        (java_runner.app, SandboxKind.RUN, "Main"),
    ):
        client = TestClient(app_obj)
        resp = client.post(
            "/run",
            json=SandboxRunRequest(
                job_id=f"oversize-{kind.value}",
                kind=kind,
                entrypoint=entry,
                workdir_files={"big.txt": oversized_b64},
            ).model_dump(mode="json"),
        )
        assert resp.status_code == 413

    if shutil.which("javac") and shutil.which("java"):
        java_src = (
            "public class DateEcho {\n"
            "  public static void main(String[] args) {\n"
            '    System.out.println("AS_OF=" + System.getProperty("as.of.date", System.getenv("AS_OF_DATE")));\n'
            "  }\n"
            "}\n"
        )
        java_client = TestClient(java_runner.app)
        bad_resp = java_client.post(
            "/run",
            json=SandboxRunRequest(
                job_id="java-date-bad",
                kind=SandboxKind.RUN,
                entrypoint="DateEcho",
                workdir_files={"DateEcho.java": _b64(java_src)},
                env={"AS_OF_DATE": "2026-03-29"},
            ).model_dump(mode="json"),
        )
        assert bad_resp.status_code == 400

        run_resp = java_client.post(
            "/run",
            json=SandboxRunRequest(
                job_id="java-date-echo",
                kind=SandboxKind.RUN,
                entrypoint="DateEcho",
                workdir_files={"DateEcho.java": _b64(java_src)},
                env={"AS_OF_DATE": " 20260329 "},
            ).model_dump(mode="json"),
        )
        assert run_resp.status_code == 200
        payload = SandboxRunResponse.model_validate(run_resp.json())
        assert payload.status == SandboxStatus.OK
        decoded_out = orig_b64decode(payload.outputs["stdout"]).decode("utf-8")
        assert "AS_OF=20260329" in decoded_out
