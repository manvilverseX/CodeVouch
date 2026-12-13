"""Focused tests for Stage 2 rule validation (backend.stages.stage2_tests)."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.core.contracts import (
    TEST_ID_REGEX,
    CanonicalFixture,
    DiffKind,
    ExtractedRule,
    FixtureOrigin,
    FixtureSplit,
    OutputChannel,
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
from backend.stages.stage2_tests import (
    RulePrediction,
    Stage2Error,
    index_cobol_structure,
    load_module_cases,
    parse_gnucobol_trace,
    parse_valengn_driver_stdout,
    validate_rules_against_cobol,
)


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _sample_valengn_rules() -> list[ExtractedRule]:
    return [
        ExtractedRule(
            rule_id="R-VALENGN-001",
            module="VALENGN",
            statement="Validates YYYYMMDD leap-year dates (divisible by 4, except 100 unless 400).",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=247, end=312)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-002",
            module="VALENGN",
            statement="Validates account bank prefix against BNKA/BNKB/BNKC/CRDU/SAVL and numeric sequence.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=186, end=237)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-003",
            module="VALENGN",
            statement="Validates 15-character numeric amount <= 999999999999999.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=320, end=339)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-004",
            module="VALENGN",
            statement="Computes Luhn checksum mod 10 across digits.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=358, end=422)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-VALENGN-005",
            module="VALENGN",
            statement="FULL validation runs account then date validation and displays confirmation to stdout.",
            category=RuleCategory.IO,
            lines=[SourceLineRange(file="VALENGN.cbl", start=430, end=447)],
            static_verified=True,
        ),
    ]


def _simulate_valengn_cobol(req: SandboxRunRequest) -> SandboxRunResponse:
    """Deterministic simulation of unmodified VALENGN.cbl + VALENGN_DRIVER.cbl inside sandbox-cobol."""
    assert req.kind == SandboxKind.RUN
    assert req.entrypoint == "VALENGN_DRIVER.cbl"
    assert "samples/cobol-banking-masterclass/VALENGN.cbl" in req.workdir_files
    assert "samples/cobol-banking-masterclass/ERRCODES.cpy" in req.workdir_files
    assert "AS_OF_DATE" in req.env

    raw_input = base64.b64decode(req.workdir_files["valengn_input.txt"]).decode("utf-8").rstrip("\r\n")
    fn = raw_input[:4]
    data = raw_input[4:84].ljust(80)
    as_of = req.env["AS_OF_DATE"]

    trace_lines = [
        "PROGRAM-ID: VALENGNDRV  Line: 59  Section/Paragraph: 0000-MAIN  Source: 'VALENGN_DRIVER.cbl'",
        "PROGRAM-ID: VALENGN  Line: 154  Section/Paragraph: 0000-MAIN-DISPATCH  Source: '/work/cv_gnucobol_x/samples/cobol-banking-masterclass/VALENGN.cbl'",
        "PROGRAM-ID: VALENGN  Line: 159  Section/Paragraph: 0000-MAIN-DISPATCH  Source: '/work/cv_gnucobol_x/samples/cobol-banking-masterclass/VALENGN.cbl'",
    ]
    subprogram_stdout = ""
    res = "Y"
    err_code = "    "
    err_msg = " " * 80

    if fn == "VDAT":
        trace_lines.extend(
            [
                "PROGRAM-ID: VALENGN  Line: 247  Section/Paragraph: 2000-VALIDATE-DATE  Source: '/work/cv_gnucobol_x/samples/cobol-banking-masterclass/VALENGN.cbl'",
                "PROGRAM-ID: VALENGN  Line: 248  Section/Paragraph: 2000-VALIDATE-DATE  Source: '/work/cv_gnucobol_x/samples/cobol-banking-masterclass/VALENGN.cbl'",
                "PROGRAM-ID: VALENGN  Line: 285  Section/Paragraph: 2000-VALIDATE-DATE  Source: '/work/cv_gnucobol_x/samples/cobol-banking-masterclass/VALENGN.cbl'",
            ]
        )
        if data[:8] == "20230229":
            res = "N"
            err_code = "1005"
            err_msg = "Day must be between 01 and 28 for month 02".ljust(80)
    elif fn == "VACT":
        trace_lines.extend(
            [
                "PROGRAM-ID: VALENGN  Line: 186  Section/Paragraph: 1000-VALIDATE-ACCOUNT-NUMBER  Source: 'VALENGN.cbl'",
                "PROGRAM-ID: VALENGN  Line: 188  Section/Paragraph: 1000-VALIDATE-ACCOUNT-NUMBER  Source: 'VALENGN.cbl'",
            ]
        )
        if data[:4] not in ("BNKA", "BNKB", "BNKC", "CRDU", "SAVL"):
            res = "N"
            err_code = "1001"
            err_msg = "Invalid bank code in account number".ljust(80)
        else:
            trace_lines.append(
                "PROGRAM-ID: VALENGN  Line: 373  Section/Paragraph: 4100-CALCULATE-LUHN  Source: 'VALENGN.cbl'"
            )
    elif fn == "VAMT":
        trace_lines.extend(
            [
                "PROGRAM-ID: VALENGN  Line: 320  Section/Paragraph: 3000-VALIDATE-AMOUNT  Source: 'VALENGN.cbl'",
                "PROGRAM-ID: VALENGN  Line: 324  Section/Paragraph: 3000-VALIDATE-AMOUNT  Source: 'VALENGN.cbl'",
            ]
        )
    elif fn == "LUHN":
        trace_lines.extend(
            [
                "PROGRAM-ID: VALENGN  Line: 358  Section/Paragraph: 4000-LUHN-CHECK  Source: 'VALENGN.cbl'",
                "PROGRAM-ID: VALENGN  Line: 373  Section/Paragraph: 4100-CALCULATE-LUHN  Source: 'VALENGN.cbl'",
                "PROGRAM-ID: VALENGN  Line: 411  Section/Paragraph: 4100-CALCULATE-LUHN  Source: 'VALENGN.cbl'",
            ]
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
            subprogram_stdout = f"  Full validation passed for {data[20:28]}        \n"

    driver_out = (
        f"{subprogram_stdout}"
        f"RESULT={res}\n"
        f"ERROR_CODE={err_code}\n"
        f"ERROR_MESSAGE={err_msg}\n"
        f"AS_OF_DATE={as_of}\n"
    )
    return SandboxRunResponse(
        job_id=req.job_id,
        status=SandboxStatus.OK,
        exit_code=0,
        duration_ms=42,
        outputs={
            "stdout": _b64(driver_out),
            "stderr": _b64(""),
            "trace": _b64("\n".join(trace_lines) + "\n"),
        },
    )


def test_load_canonical_valengn_fixtures() -> None:
    fixtures = load_module_cases("VALENGN")
    assert len(fixtures) == 9
    assert fixtures[0].case_id == "VALENGN-0001"
    assert fixtures[0].inputs["function_code"] == "VDAT"
    assert {fx.split.value for fx in fixtures} == {"repair", "heldout"}


def test_stage2_valengn_pass_rate_mismatch_flags_and_trace_coverage() -> None:
    import re

    rules = _sample_valengn_rules()
    fixtures = load_module_cases("VALENGN")

    # Gemini predicts outputs from Stage 1 rules, including two seeded prediction mistakes:
    # 1) VALENGN-0004 (VACT invalid bank): predicts Y/"" instead of N/1001 -> flags 3 linkage field mismatches
    # 2) VALENGN-0008 (FULL valid): predicts stdout with account number instead of overwritten date -> flags stdout mismatch
    gemini_payload = {
        "predictions": [
            {
                "case_id": "VALENGN-0001",
                "rule_ids": ["R-VALENGN-001"],
                "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0002",
                "rule_ids": ["R-VALENGN-001"],
                "expected_linkage": {
                    "LS-RESULT-CODE": "N",
                    "LS-ERROR-CODE": "1005",
                    "LS-ERROR-MESSAGE": "Day must be between 01 and 28 for month 02",
                },
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0003",
                "rule_ids": ["R-VALENGN-002"],
                "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0004",
                "rule_ids": ["R-VALENGN-002"],
                "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0005",
                "rule_ids": ["R-VALENGN-003"],
                "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0006",
                "rule_ids": ["R-VALENGN-004"],
                "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0007",
                "rule_ids": ["R-VALENGN-004"],
                "expected_linkage": {
                    "LS-RESULT-CODE": "N",
                    "LS-ERROR-CODE": "1010",
                    "LS-ERROR-MESSAGE": "Luhn check failed (sum=00081, mod=1)",
                },
                "expected_stdout": "",
            },
            {
                "case_id": "VALENGN-0008",
                "rule_ids": ["R-VALENGN-005"],
                "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                "expected_stdout": "  Full validation passed for BNKA000100000011",
            },
            {
                "case_id": "VALENGN-0009",
                "rule_ids": ["R-VALENGN-005"],
                "expected_linkage": {
                    "LS-RESULT-CODE": "N",
                    "LS-ERROR-CODE": "1005",
                    "LS-ERROR-MESSAGE": "Day must be between 01 and 28 for month 02",
                },
                "expected_stdout": "",
            },
        ]
    }

    gemini = GeminiClient(
        sdk_caller=lambda _m, _p, _t, _s: (json.dumps(gemini_payload), 900, 350),
        sleep_fn=lambda _: None,
    )
    sandbox = SandboxClient(handler=lambda target, req: _simulate_valengn_cobol(req))

    outcome = validate_rules_against_cobol(
        module="VALENGN",
        rules=rules,
        fixtures=fixtures,
        sandbox_client=sandbox,
        gemini_client=gemini,
        run_id="run-s2-test",
    )

    assert outcome.module == "VALENGN"
    assert outcome.total_cases == 9
    assert outcome.passed_cases == 7
    assert outcome.failed_cases == 2
    assert outcome.rule_validation_pass_rate == round(7 / 9, 4)

    # Every mismatch field is flagged individually (3 linkage fields on VALENGN-0004 + 1 stdout diff on VALENGN-0008)
    assert outcome.mismatch_count == 4
    flagged_pairs = {(f.case_id, f.channel, f.field) for f in outcome.mismatch_flags}
    assert flagged_pairs == {
        ("VALENGN-0004", OutputChannel.LINKAGE, "LS-RESULT-CODE"),
        ("VALENGN-0004", OutputChannel.LINKAGE, "LS-ERROR-CODE"),
        ("VALENGN-0004", OutputChannel.LINKAGE, "LS-ERROR-MESSAGE"),
        ("VALENGN-0008", OutputChannel.STDOUT, "stdout_line[5]"),
    }
    for flag in outcome.mismatch_flags:
        assert re.match(TEST_ID_REGEX, flag.test_id)

    # Verify FULL path checked both linkage and stdout channels
    full_case = next(c for c in outcome.case_results if c.case_id == "VALENGN-0008")
    assert [p.channel for p in full_case.parity_results] == [OutputChannel.LINKAGE, OutputChannel.STDOUT]
    assert full_case.parity_results[0].verdict == ParityVerdict.MATCH
    assert full_case.parity_results[1].verdict == ParityVerdict.MISMATCH

    # Verify GnuCOBOL -ftrace paragraph & statement coverage (and NO branch coverage)
    assert outcome.coverage.total_paragraphs == 7
    assert len(outcome.coverage.covered_paragraphs) == 7
    assert outcome.coverage.paragraph_coverage == 1.0
    assert outcome.coverage.total_statement_lines > 0
    assert len(outcome.coverage.covered_statement_lines) > 0
    assert 0.0 < outcome.coverage.statement_coverage <= 1.0
    assert "branch" not in outcome.model_dump_json().lower()
    assert outcome.ledger_entry is not None
    assert outcome.ledger_entry.stage == "stage2"


def test_parse_driver_stdout_and_trace_variants() -> None:
    raw_out = (
        "  Full validation passed for 20260329        \n"
        "RESULT=Y\n"
        "ERROR_CODE=    \n"
        "ERROR_MESSAGE=" + (" " * 80) + "\n"
        "AS_OF_DATE=20260329\n"
    )
    linkage, sub_out, as_of = parse_valengn_driver_stdout(raw_out)
    assert linkage["LS-RESULT-CODE"] == "Y"
    assert linkage["LS-ERROR-CODE"] == "    "
    assert sub_out == "  Full validation passed for 20260329        "
    assert as_of == "20260329"

    paras, stmts = index_cobol_structure(
        Path("samples/cobol-banking-masterclass/VALENGN.cbl")
    )
    assert len(paras) == 7
    assert 159 in stmts

    trace_raw = "\n".join(
        [
            "VALENGN.cbl:155: VALENGN 0000-MAIN-DISPATCH",
            "PROGRAM-ID: VALENGN  2000-VALIDATE-DATE",
            '{"seq": 2, "program": "VALENGN", "paragraph": "2000-VALIDATE-DATE", "file": "VALENGN.cbl", "line": 248}',
        ]
    )
    events = parse_gnucobol_trace(trace_raw, paragraph_lines=paras)
    assert len(events) == 3
    assert events[0].line == 155
    assert events[1].paragraph == "2000-VALIDATE-DATE"
    assert events[1].line == paras["2000-VALIDATE-DATE"]
    assert events[2].line == 248


def test_stage2_with_gnucobol_runner_http_contract(monkeypatch) -> None:
    """Integration test wiring stage2_tests -> SandboxClient -> gnucobol/runner.py FastAPI app."""
    client = TestClient(cobol_runner.app)

    def fake_run_subprocess(cmd, cwd, env, timeout_s, phase):
        if phase == "compile":
            assert "-ftraceall" in cmd
            assert "-I" in cmd
            (cwd / "VALENGN_DRIVER").write_bytes(b"fake-bin")
            return SandboxStatus.OK, 0, b"", b""
        trace_path = Path(env["COB_TRACE_FILE"])
        trace_path.write_text(
            "PROGRAM-ID: VALENGN  Line: 154  Section/Paragraph: 0000-MAIN-DISPATCH  Source: 'VALENGN.cbl'\n"
            "PROGRAM-ID: VALENGN  Line: 248  Section/Paragraph: 2000-VALIDATE-DATE  Source: 'VALENGN.cbl'\n",
            encoding="utf-8",
        )
        as_of = env.get("AS_OF_DATE", "")
        out = (
            "RESULT=Y\n"
            "ERROR_CODE=    \n"
            f"ERROR_MESSAGE={' ' * 80}\n"
            f"AS_OF_DATE={as_of}\n"
        ).encode("utf-8")
        return SandboxStatus.OK, 0, out, b""

    monkeypatch.setattr(cobol_runner, "_run_subprocess", fake_run_subprocess)

    def testclient_handler(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        assert target == "cobol"
        resp = client.post("/run", json=req.model_dump(mode="json"))
        assert resp.status_code == 200
        return SandboxRunResponse.model_validate(resp.json())

    fixtures = load_module_cases("VALENGN")[:1]
    preds = [
        RulePrediction(
            test_id="T-VALENGN-0001",
            case_id="VALENGN-0001",
            rule_ids=["R-VALENGN-001"],
            expected_linkage={"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
        )
    ]

    outcome = validate_rules_against_cobol(
        module="VALENGN",
        rules=_sample_valengn_rules()[:1],
        fixtures=fixtures,
        predictions=preds,
        sandbox_client=SandboxClient(handler=testclient_handler),
        run_id="run-http-int",
    )

    assert outcome.total_cases == 1
    assert outcome.passed_cases == 1
    assert outcome.rule_validation_pass_rate == 1.0
    assert outcome.coverage.covered_paragraphs == ["0000-MAIN-DISPATCH", "2000-VALIDATE-DATE"]
    assert 248 in outcome.coverage.covered_statement_lines


def _sample_intcalc_rules() -> list[ExtractedRule]:
    return [
        ExtractedRule(
            rule_id="R-INTCALC-001",
            module="INTCALC",
            statement="Computes daily interest with bare COBOL ROUNDED (half away from zero).",
            category=RuleCategory.ROUNDING,
            lines=[SourceLineRange(file="INTCALC.cbl", start=571, end=575)],
            static_verified=True,
        ),
        ExtractedRule(
            rule_id="R-INTCALC-002",
            module="INTCALC",
            statement="Selects ACT/365 for checking/savings, ACT/360 for MM/CD, and 30/360 for loan/mortgage.",
            category=RuleCategory.DAYCOUNT,
            lines=[SourceLineRange(file="INTCALC.cbl", start=521, end=537)],
            static_verified=True,
        ),
    ]


def _make_intcalc_rpt_line(acct_num: str, acct_type: str, bal: str, rate_pct: str, conv: str, days: int, int_amt: str, new_bal: str) -> str:
    return (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE         \n"
        " ===================================================================================================================================\n"
        f" {acct_num:<16s} {acct_type:<4s} {('$' + bal):>15s}     {rate_pct}% {conv:<7s} {days:>5d} {('$' + int_amt):>19s} {('$' + new_bal):>19s} \n"
    )


def test_load_canonical_intcalc_fixtures_and_reject_malformed(tmp_path: Path) -> None:
    fixtures = load_module_cases("INTCALC")
    assert len(fixtures) == 10
    assert [fx.case_id for fx in fixtures] == [f"INTCALC-{i:04d}" for i in range(1, 11)]
    assert all(fx.module == "INTCALC" for fx in fixtures)
    assert all(isinstance(fx.inputs["accounts"], list) and fx.inputs["accounts"] for fx in fixtures)

    # Malformed INTCALC fixture (missing accounts) must fail clearly, never fall back to VALENGN.
    bad_dir = tmp_path / "INTCALC" / "INTCALC-BAD-001"
    bad_dir.mkdir(parents=True)
    (bad_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "INTCALC-BAD-001",
                "module": "INTCALC",
                "split": "repair",
                "as_of_date": "20260329",
                "origin": "manual",
                "inputs": {"function_code": "VDAT", "input_data": "20240229"},
            }
        ),
        encoding="utf-8",
    )
    import pytest

    with pytest.raises(ValueError, match="accounts"):
        load_module_cases("INTCALC", fixtures_dir=tmp_path)


def test_stage2_dual_module_intcalc_driver_c15_rounding_and_c4_trace(tmp_path: Path) -> None:
    import pytest

    rules = _sample_intcalc_rules()
    all_intcalc = load_module_cases("INTCALC")
    repair_only = [fx for fx in all_intcalc if fx.split == FixtureSplit.REPAIR]
    heldout_case = next(fx for fx in all_intcalc if fx.split == FixtureSplit.HELDOUT)

    # C15 guard rejects held-out case when enforce_repair_only=True
    with pytest.raises(Stage2Error) as guard_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=rules,
            fixtures=[heldout_case],
            predictions=[
                RulePrediction(
                    test_id="T-INTCALC-0001",
                    case_id=heldout_case.case_id,
                    rule_ids=["R-INTCALC-001"],
                    expected_interest_rpt="",
                )
            ],
            sandbox_client=SandboxClient(
                handler=lambda _t, r: SandboxRunResponse(job_id=r.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=5)
            ),
            enforce_repair_only=True,
        )
    assert guard_exc.value.code == "C15_HELDOUT_VIOLATION"

    # Missing split.json fails closed when enforce_repair_only=True
    with pytest.raises(Stage2Error) as missing_split_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=rules,
            fixtures=repair_only[:1],
            predictions=[
                RulePrediction(
                    test_id="T-INTCALC-0001",
                    case_id=repair_only[0].case_id,
                    rule_ids=["R-INTCALC-001"],
                    expected_interest_rpt="",
                )
            ],
            sandbox_client=SandboxClient(
                handler=lambda _t, r: SandboxRunResponse(job_id=r.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=5)
            ),
            fixtures_dir=tmp_path,
            enforce_repair_only=True,
        )
    assert missing_split_exc.value.code == "C15_HELDOUT_VIOLATION"

    # Run Stage 2 on repair INTCALC cases + R4 rounding oracle + C4 trace attribution
    seen_entrypoints: list[str] = []
    seen_files: list[set[str]] = []

    def intcalc_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        assert target == "cobol"
        seen_entrypoints.append(req.entrypoint)
        seen_files.append(set(req.workdir_files.keys()))
        accts_txt = base64.b64decode(req.workdir_files["intcalc_accounts.txt"]).decode("utf-8").splitlines()
        acct_num = accts_txt[0][:16].strip()

        # Handle R4 rounding oracle fixtures (R4HALFUP00000001..0003)
        r4_map = {
            "R4HALFUP00000001": ("100.00", "0.01", "100.01"),
            "R4HALFUP00000002": ("300.00", "0.02", "300.02"),
            "R4HALFUP00000003": ("500.00", "0.03", "500.03"),
        }
        if acct_num in r4_map:
            bal, int_amt, new_bal = r4_map[acct_num]
            rpt = _make_intcalc_rpt_line(acct_num, "LN", bal, "01.800000", "30/360", 1, int_amt, new_bal)
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={"INTEREST.RPT": _b64(rpt)},
            )

        # Standard repair cases: INTCALC-0001 vs INTCALC-0002
        if acct_num == "BNKA000100000001":
            rpt = _make_intcalc_rpt_line(acct_num, "SV", "10,000.00", "02.000000", "ACT/365", 29, "15.89", "10,015.89")
        else:
            rpt = _make_intcalc_rpt_line(acct_num, "MM", "250,000.00", "04.850000", "ACT/360", 29, "976.74", "250,976.74")

        trace_raw = "\n".join(
            [
                "PROGRAM-ID: INTCALC  Line: 249  Section/Paragraph: 0000-MAIN-CONTROL  Source: 'samples/cobol-banking-masterclass/INTCALC.cbl'",
                "PROGRAM-ID: INTCALC  Line: 521  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'",
                "PROGRAM-ID: INTCALC  Line: 571  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'",
                "PROGRAM-ID: INTCALC  Line: 592  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'",
                "PROGRAM-ID: INTCALC  Line: 595  Section/Paragraph: 3100-CALC-ACCOUNT-INTEREST  Source: 'INTCALC.cbl'",
            ]
        )
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=15,
            outputs={
                "stdout": _b64(f"Calculation Date: {req.env['AS_OF_DATE']}\n"),
                "stderr": _b64(""),
                "INTEREST.RPT": _b64(rpt),
                "trace": _b64(trace_raw + "\n"),
            },
        )

    subset = repair_only[:2]  # INTCALC-0001 (match) and INTCALC-0002 (seeded 0.01 rounding mismatch)
    preds = [
        RulePrediction(
            test_id="T-INTCALC-0001",
            case_id=subset[0].case_id,
            rule_ids=["R-INTCALC-001", "R-INTCALC-002"],
            expected_interest_rpt=_make_intcalc_rpt_line(
                "BNKA000100000001", "SV", "10,000.00", "02.000000", "ACT/365", 29, "15.89", "10,015.89"
            ),
        ),
        RulePrediction(
            test_id="T-INTCALC-0002",
            case_id=subset[1].case_id,
            rule_ids=["R-INTCALC-001"],
            expected_interest_rpt=_make_intcalc_rpt_line(
                "BNKA000100000002", "MM", "250,000.00", "04.850000", "ACT/360", 29, "976.73", "250,976.73"
            ),
        ),
    ]

    outcome = validate_rules_against_cobol(
        module="INTCALC",
        rules=rules,
        fixtures=subset,
        predictions=preds,
        sandbox_client=SandboxClient(handler=intcalc_sandbox),
        run_id="run-s2-intcalc",
        enforce_repair_only=True,
        verify_rounding=True,
    )

    assert outcome.module == "INTCALC"
    assert outcome.total_cases == 2
    assert outcome.passed_cases == 1
    assert outcome.failed_cases == 1
    assert outcome.rule_validation_pass_rate == 0.5
    assert all(ep == "INTCALC_LOADER.cbl" for ep in seen_entrypoints)
    assert all("intcalc_accounts.txt" in files and "samples/cobol-banking-masterclass/INTCALC.cbl" in files for files in seen_files)
    assert outcome.split_verified is True
    assert outcome.rounding_observed_rule == "half_away_from_zero"
    assert outcome.rounding_comment_contradiction is True

    # Mismatches on INTCALC-0002 retain exact C4 trace source location INTCALC.cbl:571
    int_amt_flag = next(f for f in outcome.mismatch_flags if f.field == "INT-AMT")
    assert int_amt_flag.channel == OutputChannel.INTEREST_RPT
    assert int_amt_flag.kind == DiffKind.ROUNDING
    assert int_amt_flag.legacy_source == SourceLocation(file="INTCALC.cbl", line=571)
    assert outcome.case_results[1].parity_results[0].diffs[0].legacy_source == SourceLocation(
        file="INTCALC.cbl", line=571
    )
    assert "0000-MAIN-CONTROL" in outcome.coverage.covered_paragraphs
    assert "3100-CALC-ACCOUNT-INTEREST" in outcome.coverage.covered_paragraphs
    assert "branch" not in outcome.model_dump_json().lower()


def test_stage2_rejects_unknown_module_and_propagates_driver_errors() -> None:
    import pytest

    dummy_sandbox = SandboxClient(
        handler=lambda _t, r: SandboxRunResponse(job_id=r.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=1)
    )

    with pytest.raises(Stage2Error) as mod_exc:
        validate_rules_against_cobol(
            module="UNKNOWN",
            rules=[],
            fixtures=[],
            predictions=[],
            sandbox_client=dummy_sandbox,
        )
    assert mod_exc.value.code == "UNSUPPORTED_MODULE"

    # Driver validation errors for both VALENGN and INTCALC propagate consistently as Stage2Error
    bad_valengn = CanonicalFixture(
        case_id="VALENGN-BAD-1",
        module="VALENGN",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={"input_data": "missing function_code"},
    )
    with pytest.raises(Stage2Error) as val_exc:
        validate_rules_against_cobol(
            module="VALENGN",
            rules=[],
            fixtures=[bad_valengn],
            predictions=[RulePrediction(test_id="T-VALENGN-0001", case_id="VALENGN-BAD-1")],
            sandbox_client=dummy_sandbox,
        )
    assert val_exc.value.code == "INVALID_FIXTURE"

    bad_intcalc = CanonicalFixture(
        case_id="INTCALC-BAD-1",
        module="INTCALC",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={"accounts": []},
    )
    with pytest.raises(Stage2Error) as int_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=[],
            fixtures=[bad_intcalc],
            predictions=[RulePrediction(test_id="T-INTCALC-0001", case_id="INTCALC-BAD-1")],
            sandbox_client=dummy_sandbox,
        )
    assert int_exc.value.code == "INVALID_FIXTURE"


def test_stage2_pic_boundary_and_gemini_generators_plus_copybook_predictions() -> None:
    from backend.core.contracts import TraceEvent
    from backend.sandboxes.fixture_split import generate_pic_boundary_fixtures
    from backend.stages.stage2_tests import (
        compute_cobol_trace_coverage,
        format_stage2_counterexamples,
        generate_gemini_fixtures,
        predict_expectations_from_rules,
    )

    val_bounds, val_manifest = generate_pic_boundary_fixtures("VALENGN")
    int_bounds, int_manifest = generate_pic_boundary_fixtures("INTCALC")
    assert all(fx.origin == FixtureOrigin.BOUNDARY for fx in val_bounds + int_bounds)
    assert val_manifest.repair_case_ids and val_manifest.heldout_case_ids
    assert int_manifest.repair_case_ids and int_manifest.heldout_case_ids

    prompts_seen: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        if "input generator" in prompt or "edge-case test fixtures" in prompt:
            return (
                json.dumps(
                    {
                        "cases": [
                            {
                                "as_of_date": "20260329",
                                "inputs": {"function_code": "VACT", "input_data": "BNKA000100000011".ljust(80)},
                            },
                            {
                                "as_of_date": "20260329",
                                "inputs": {"function_code": "VDAT", "input_data": "20230229".ljust(80)},
                            },
                        ]
                    }
                ),
                400,
                120,
            )
        return (
            json.dumps(
                {
                    "predictions": [
                        {
                            "case_id": val_bounds[0].case_id,
                            "rule_ids": ["R-VALENGN-001"],
                            "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                            "expected_stdout": "",
                        }
                    ]
                }
            ),
            350,
            100,
        )

    gemini = GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None)
    gen_cases, gen_ledger, gen_manifest = generate_gemini_fixtures(
        module="VALENGN",
        rules=_sample_valengn_rules(),
        gemini_client=gemini,
        count=2,
    )
    assert len(gen_cases) == 2
    assert all(fx.origin == FixtureOrigin.GEMINI for fx in gen_cases)
    assert gen_ledger.stage == "stage2_gen"
    assert gen_manifest.total_cases == 2

    # Prediction prompt includes ERRCODES.cpy constants for VALENGN
    preds, pred_ledger = predict_expectations_from_rules(
        module="VALENGN",
        rules=_sample_valengn_rules(),
        fixtures=val_bounds[:1],
        gemini_client=gemini,
    )
    assert len(preds) == 1
    assert pred_ledger.stage == "stage2"
    assert "ERR-LUHN-CHECK-FAILED" in prompts_seen[-1]
    assert '"1010"' in prompts_seen[-1]

    # Coverage excludes driver harness events (VALENGN_DRIVER.cbl / VALENGNDRV)
    cov = compute_cobol_trace_coverage(
        module="VALENGN",
        trace_events=[
            TraceEvent(seq=0, program="VALENGNDRV", paragraph="0000-MAIN", file="VALENGN_DRIVER.cbl", line=60),
            TraceEvent(seq=1, program="VALENGN", paragraph="0000-MAIN", file="VALENGN_DRIVER.cbl", line=60),
            TraceEvent(seq=2, program="VALENGN", paragraph="0000-MAIN-DISPATCH", file="VALENGN.cbl", line=155),
        ],
    )
    assert cov.covered_statement_lines == [155]
    assert cov.covered_paragraphs == ["0000-MAIN-DISPATCH"]

    # Counterexamples helper formats repair summary cleanly
    sandbox = SandboxClient(handler=lambda _t, req: _simulate_valengn_cobol(req))
    outcome = validate_rules_against_cobol(
        module="VALENGN",
        rules=_sample_valengn_rules(),
        fixtures=val_bounds[:1],
        predictions=preds,
        sandbox_client=sandbox,
        run_id="run-s2-cex",
    )
    summary_txt = format_stage2_counterexamples(outcome)
    assert "Stage 2 COBOL Characterization Summary" in summary_txt
    assert val_bounds[0].case_id in summary_txt


def test_stage2_counterexamples_preserve_interest_rpt_leading_spaces() -> None:
    from backend.core.contracts import OutputChannel, ParityResult, ParityVerdict
    from backend.stages.stage2_tests import (
        CaseValidationResult,
        CobolTraceCoverage,
        Stage2Outcome,
        format_stage2_counterexamples,
    )

    fake_outcome = Stage2Outcome(
        module="INTCALC",
        total_cases=1,
        passed_cases=0,
        failed_cases=1,
        rule_validation_pass_rate=0.0,
        mismatch_count=1,
        mismatch_flags=[],
        case_results=[
            CaseValidationResult(
                test_id="T-INTCALC-0001",
                case_id="INTCALC-0001",
                function_code="INTCALC",
                rule_ids=["R-INTCALC-001"],
                passed=False,
                actual_interest_rpt=(
                    " INTEREST ACCRUAL REPORT\n"
                    " ===================================================================================================================================\n"
                    " ACCOUNT          TYPE BALANCE\n"
                ),
                parity_results=[
                    ParityResult(
                        case_id="INTCALC-0001",
                        channel=OutputChannel.INTEREST_RPT,
                        verdict=ParityVerdict.MISMATCH,
                    )
                ],
            )
        ],
        rule_breakdown=[],
        coverage=CobolTraceCoverage(
            module="INTCALC",
            source_file="INTCALC.cbl",
            total_paragraphs=8,
            paragraph_coverage=1.0,
            total_statement_lines=236,
            statement_coverage=0.72,
            trace_event_count=100,
        ),
    )
    txt = format_stage2_counterexamples(fake_outcome)
    assert "| INTEREST ACCRUAL REPORT|" in txt
    assert "| ACCOUNT          TYPE BALANCE|" in txt


def test_intcalc_structured_prediction_renders_ws_rpt_and_catches_math_diffs() -> None:
    from backend.core.contracts import ParityVerdict
    from backend.sandboxes.semantic_diff import compare_interest_rpt
    from backend.stages.stage2_tests import _render_predicted_interest_rpt

    cobol_rpt = (
        " INTEREST ACCRUAL REPORT\n"
        " ===================================================================================================================================\n"
        " ACCOUNT          TYPE BALANCE              RATE       CONV    DAYS  INTEREST ACCRUED     NEW BALANCE\n"
        " ===================================================================================================================================\n"
        " BNKA000100000001 SV           $10,000.00   2.000000  ACT/365     29             $15.89          $10,015.89\n"
        " -----------------------------------------------------------------------------------------------------------------------------------\n"
        " TOTAL INTEREST ACCRUED:                $15.89     ACCOUNTS PROCESSED:      1\n"
    )
    exact_item = {
        "expected_records": [
            {
                "ACCT-NUMBER": "BNKA000100000001",
                "ACCT-TYPE": "SV",
                "BAL": "$10,000.00",
                "RATE": "2.000000%",
                "CONV": "ACT/365",
                "DAYS": "29",
                "INT-AMT": "$15.89",
                "NEW-BAL": "$10,015.89",
            }
        ],
        "expected_total_interest": "$15.89",
        "expected_accounts_processed": "1",
    }
    res_ok = compare_interest_rpt(case_id="INTCALC-0001", legacy=cobol_rpt, candidate=_render_predicted_interest_rpt(exact_item))
    assert res_ok.verdict == ParityVerdict.MATCH

    wrong_math = {
        "expected_records": [{**exact_item["expected_records"][0], "INT-AMT": "$15.88"}],
        "expected_total_interest": "$15.89",
        "expected_accounts_processed": "1",
    }
    res_bad = compare_interest_rpt(case_id="INTCALC-0001", legacy=cobol_rpt, candidate=_render_predicted_interest_rpt(wrong_math))
    assert res_bad.verdict == ParityVerdict.MISMATCH
    assert any(d.field == "INT-AMT" and d.legacy == "$15.89" and d.candidate == "$15.88" for d in res_bad.diffs)


