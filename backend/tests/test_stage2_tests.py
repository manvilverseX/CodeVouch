"""Focused tests for Stage 2 rule validation (backend.stages.stage2_tests)."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.core.contracts import (
    TEST_ID_REGEX,
    DiffKind,
    ExtractedRule,
    OutputChannel,
    ParityVerdict,
    RuleCategory,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLineRange,
)
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.gnucobol import runner as cobol_runner
from backend.stages.stage2_tests import (
    RulePrediction,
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
            assert "-ftrace" in cmd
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
