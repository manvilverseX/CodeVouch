"""Tests for Stage 3 Java C16 generation, C1 sandbox execution, and C3 parity."""

from __future__ import annotations

import base64
import json

import pytest

from backend.core.contracts import (
    CHANGE_ID_REGEX,
    CanonicalFixture,
    ChangeReviewState,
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
)
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient
from backend.stages.stage3_translate import translate_and_verify

VALID_VALENGN_JAVA = """package com.codevouch.gen.valengn;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;

public class ValengnTranslation {
    public static void main(String[] args) {
        BigDecimal scaleCheck = new BigDecimal("0.00").setScale(2, RoundingMode.HALF_UP);
        Clock clock = Clock.fixed(LocalDate.of(2026, 3, 29).atStartOfDay(ZoneOffset.UTC).toInstant(), ZoneOffset.UTC);
        System.out.println("{\\"result_code\\":\\"Y\\",\\"err_code\\":\\"    \\"}");
    }
}
"""


def test_stage3_c16_and_c1_sandbox_parity() -> None:
    calls: list[tuple[str, SandboxRunRequest]] = []

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        calls.append((target, req))
        if req.kind == SandboxKind.COMPILE:
            assert "src/com/codevouch/gen/valengn/ValengnTranslation.java" in req.workdir_files
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=120,
                outputs={},
            )
        out_b64 = base64.b64encode(b'{"result_code":"Y","err_code":"    "}').decode("ascii")
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=45,
            outputs={"stdout": out_b64},
        )

    gemini = GeminiClient(
        sdk_caller=lambda _m, _p, _t, _s: (f"```java\n{VALID_VALENGN_JAVA}\n```", 1000, 400),
        sleep_fn=lambda _: None,
    )
    sandbox = SandboxClient(handler=fake_sandbox)

    rules = [
        ExtractedRule(
            rule_id="R-VALENGN-001",
            module="VALENGN",
            statement="Validates YYYYMMDD leap-year dates.",
            category=RuleCategory.VALIDATION,
            lines=[SourceLineRange(file="VALENGN.cbl", start=159, end=175)],
            static_verified=True,
        )
    ]
    fixtures = [
        CanonicalFixture(
            case_id="VALENGN-0001",
            module="VALENGN",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={"function_code": "VDAT", "input_data": "20240229".ljust(80)},
        )
    ]

    changes, ledger = translate_and_verify(
        module="VALENGN",
        run_id="run-s3-123",
        rules=rules,
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=sandbox,
        compare_legacy=True,
    )

    assert ledger.stage == "stage3"
    assert len(changes) == 1
    ch = changes[0]
    import re

    assert re.match(CHANGE_ID_REGEX, ch.change_id)
    assert ch.java_package == "com.codevouch.gen.valengn"
    assert ch.java_class == "ValengnTranslation"
    assert ch.state == ChangeReviewState.CHECKED
    assert ch.evidence_valid is True
    assert ch.parity_results[0].channel == OutputChannel.LINKAGE
    assert ch.parity_results[0].verdict == ParityVerdict.MATCH
    assert [t for t, _ in calls] == ["java", "java", "cobol"]
    assert json.loads(base64.b64decode(calls[1][1].workdir_files["case.json"]))["as_of_date"] == "20260329"


def test_stage3_compile_failure_marks_candidate_error_and_invalid_evidence() -> None:
    def failing_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.COMPILE_ERROR,
            exit_code=1,
            duration_ms=50,
            outputs={"stderr": base64.b64encode(b"javac: syntax error").decode("ascii")},
        )

    gemini = GeminiClient(
        sdk_caller=lambda _m, _p, _t, _s: (VALID_VALENGN_JAVA, 800, 200),
        sleep_fn=lambda _: None,
    )
    sandbox = SandboxClient(handler=failing_sandbox)
    fixtures = [
        CanonicalFixture(
            case_id="VALENGN-0002",
            module="VALENGN",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.BOUNDARY,
            inputs={"function_code": "VDAT", "input_data": "20230229".ljust(80)},
        )
    ]

    changes, _ = translate_and_verify(
        module="VALENGN",
        run_id="run-s3-fail",
        rules=[],
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=sandbox,
    )

    ch = changes[0]
    assert ch.evidence_valid is False
    assert ch.state == ChangeReviewState.PROPOSED
    assert ch.parity_results[0].verdict == ParityVerdict.CANDIDATE_ERROR


def test_stage3_compare_legacy_false_returns_skipped_never_match() -> None:
    def ok_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=20,
            outputs={"stdout": base64.b64encode(b"Y").decode("ascii")},
        )

    gemini = GeminiClient(
        sdk_caller=lambda _m, _p, _t, _s: (VALID_VALENGN_JAVA, 500, 100),
        sleep_fn=lambda _: None,
    )
    fixtures = [
        CanonicalFixture(
            case_id="VALENGN-0003",
            module="VALENGN",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={"function_code": "VDAT", "input_data": "20240229".ljust(80)},
        )
    ]

    changes, _ = translate_and_verify(
        module="VALENGN",
        run_id="run-s3-skip",
        rules=[],
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=SandboxClient(handler=ok_sandbox),
        compare_legacy=False,
    )

    ch = changes[0]
    assert ch.evidence_valid is False
    assert ch.state == ChangeReviewState.PROPOSED
    assert ch.parity_results[0].verdict == ParityVerdict.SKIPPED


def test_stage3_mismatch_and_unreachable_sandbox() -> None:
    from backend.core.sandbox_client import SandboxClientError

    def mismatch_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "cobol":
            assert req.entrypoint == "VALENGN_DRIVER.cbl"
            out = b'{"result_code":"Y"}'
        else:
            out = b'{"result_code":"N"}'
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"stdout": base64.b64encode(out).decode("ascii")},
        )

    gemini = GeminiClient(
        sdk_caller=lambda _m, _p, _t, _s: (VALID_VALENGN_JAVA, 500, 100),
        sleep_fn=lambda _: None,
    )
    fixtures = [
        CanonicalFixture(
            case_id="VALENGN-0004",
            module="VALENGN",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={"function_code": "VDAT", "input_data": "20240229".ljust(80)},
        )
    ]

    changes, _ = translate_and_verify(
        module="VALENGN",
        run_id="run-s3-mm",
        rules=[],
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=SandboxClient(handler=mismatch_sandbox),
        compare_legacy=True,
    )
    assert changes[0].evidence_valid is False
    assert changes[0].parity_results[0].verdict == ParityVerdict.MISMATCH

    def unreachable_cobol(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if target == "cobol":
            raise SandboxClientError("SANDBOX_UNAVAILABLE", "Connection refused")
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"stdout": base64.b64encode(b"Y").decode("ascii")},
        )

    # An outage is an infrastructure failure, not a verdict on the Java.
    with pytest.raises(SandboxClientError) as outage:
        translate_and_verify(
            module="VALENGN",
            run_id="run-s3-unreach",
            rules=[],
            fixtures=fixtures,
            gemini_client=gemini,
            sandbox_client=SandboxClient(handler=unreachable_cobol),
            compare_legacy=True,
        )
    assert outage.value.code == "SANDBOX_UNAVAILABLE"
    assert outage.value.retryable is True


def test_valengn_stage3_prompt_mandates_bigdecimal_and_clock() -> None:
    prompts_seen: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        return VALID_VALENGN_JAVA, 400, 100

    fixtures = [
        CanonicalFixture(
            case_id="VALENGN-0005",
            module="VALENGN",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={"function_code": "VDAT", "input_data": "20240229".ljust(80)},
        )
    ]
    translate_and_verify(
        module="VALENGN",
        run_id="run-s3-prompt",
        rules=[],
        fixtures=fixtures,
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(
            handler=lambda _t, r: SandboxRunResponse(
                job_id=r.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10
            )
        ),
    )

    assert len(prompts_seen) == 1
    assert "java.math.BigDecimal" in prompts_seen[0]
    assert "java.time.Clock" in prompts_seen[0]
    assert "VAMT" in prompts_seen[0]
    assert "VDAT" in prompts_seen[0]


def test_intcalc_collects_out_interest_rpt_from_java_outdir() -> None:
    java_collect_seen: list[list[str]] = []

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "java":
            java_collect_seen.append(list(req.collect))
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={"out/INTEREST.RPT": base64.b64encode(b"BNKA0001 10.50").decode("ascii")},
            )
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"INTEREST.RPT": base64.b64encode(b"BNKA0001 10.50").decode("ascii")},
        )

    intcalc_java = (
        "package com.codevouch.gen.intcalc;\n"
        "import java.math.BigDecimal;\n"
        "import java.time.Clock;\n"
        "public class IntcalcTranslation {\n"
        "  public static void main(String[] args) {}\n"
        "}\n"
    )
    fixtures = [
        CanonicalFixture(
            case_id="INTCALC-0001",
            module="INTCALC",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={
                "accounts": [
                    {
                        "ACCT-NUMBER": "BNKA0001",
                        "ACCT-TYPE": "SV",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "100.00",
                        "ACCT-INTEREST-RATE": "0.020000",
                    }
                ]
            },
        )
    ]
    changes, _ = translate_and_verify(
        module="INTCALC",
        run_id="run-intcalc-outdir",
        rules=[],
        fixtures=fixtures,
        gemini_client=GeminiClient(sdk_caller=lambda _m, _p, _t, _s: (intcalc_java, 100, 50), sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
        compare_legacy=True,
    )

    assert java_collect_seen and "out/INTEREST.RPT" in java_collect_seen[0]
    assert changes[0].evidence_valid is True
    assert changes[0].parity_results[0].channel == OutputChannel.INTEREST_RPT
    assert changes[0].parity_results[0].verdict == ParityVerdict.MATCH


def test_stage3_prompts_include_canonical_c2_case_json_schema() -> None:
    prompts: dict[str, str] = {}

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        if "module VALENGN" in prompt:
            prompts["VALENGN"] = prompt
            return VALID_VALENGN_JAVA, 100, 50
        prompts["INTCALC"] = prompt
        return (
            "package com.codevouch.gen.intcalc;\nimport java.math.BigDecimal;\nimport java.time.Clock;\n"
            "public class IntcalcTranslation { public static void main(String[] args) {} }\n",
            100,
            50,
        )

    gemini = GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None)
    sandbox = SandboxClient(
        handler=lambda _t, r: SandboxRunResponse(job_id=r.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=1)
    )

    translate_and_verify(
        module="VALENGN",
        run_id="run-c2-valengn",
        rules=[],
        fixtures=[
            CanonicalFixture(
                case_id="VALENGN-0001",
                module="VALENGN",
                split=FixtureSplit.REPAIR,
                as_of_date="20260329",
                origin=FixtureOrigin.MANUAL,
                inputs={"function_code": "VDAT", "input_data": "20240229".ljust(80)},
            )
        ],
        gemini_client=gemini,
        sandbox_client=sandbox,
    )
    translate_and_verify(
        module="INTCALC",
        run_id="run-c2-intcalc",
        rules=[],
        fixtures=[
            CanonicalFixture(
                case_id="INTCALC-0001",
                module="INTCALC",
                split=FixtureSplit.REPAIR,
                as_of_date="20260329",
                origin=FixtureOrigin.MANUAL,
                inputs={"accounts": [{"ACCT-NUMBER": "BNKA0001", "ACCT-CURRENT-BAL": "100.00"}]},
            )
        ],
        gemini_client=gemini,
        sandbox_client=sandbox,
    )

    for key in ("as_of_date", "inputs", "function_code", "input_data"):
        assert key in prompts["VALENGN"]
    for key in ("as_of_date", "inputs", "accounts", "ACCT-CURRENT-BAL"):
        assert key in prompts["INTCALC"]


def test_case_json_helper_integrity_and_identical_across_arms() -> None:
    from backend.core.case_json import CASE_JSON_HELPER_PATH, CASE_JSON_HELPER_SHA256, CASE_JSON_JAVA
    from backend.stages.stage3_translate import build_java_run_request, c16_translation_spec
    from eval.baselines import build_c16_prompt, java_request

    # Pure JSON parsing/access only — zero COBOL domain logic, rounding, or date math.
    for forbidden in ("VALENGN", "INTCALC", "RoundingMode", "HALF_UP", "Clock", "LocalDate", "ChronoUnit"):
        assert forbidden not in CASE_JSON_JAVA

    case_dict = {
        "case_id": "VALENGN-0007",
        "module": "VALENGN",
        "split": "heldout",
        "as_of_date": "20260329",
        "origin": "boundary",
        "inputs": {"function_code": "LUHN", "input_data": "4539148803436468".ljust(80)},
    }
    stage3_req = build_java_run_request(
        module="VALENGN",
        java_code="package com.codevouch.gen.valengn; public class ValengnTranslation { public static void main(String[] a) {} }",
        case_json=json.dumps(case_dict),
        as_of_date="20260329",
        job_id="s3-job",
    )
    baseline_req = java_request(
        "VALENGN",
        "package com.codevouch.gen.valengn; public class ValengnTranslation { public static void main(String[] a) {} }",
        case_dict,
    )

    assert CASE_JSON_HELPER_PATH in stage3_req.workdir_files
    assert CASE_JSON_HELPER_PATH in baseline_req.workdir_files
    assert stage3_req.workdir_files[CASE_JSON_HELPER_PATH] == baseline_req.workdir_files[CASE_JSON_HELPER_PATH]
    decoded_helper = base64.b64decode(stage3_req.workdir_files[CASE_JSON_HELPER_PATH]).decode("utf-8")
    assert decoded_helper == CASE_JSON_JAVA
    assert len(CASE_JSON_HELPER_SHA256) == 64

    b0_b1_prompt = build_c16_prompt("VALENGN", "       GOBACK.", {})
    assert c16_translation_spec("VALENGN") in b0_b1_prompt
    assert "CaseJson.parseFile" in c16_translation_spec("VALENGN")


def test_case_json_compiles_and_runs_with_translation_in_java_runner() -> None:
    """Actual sandbox compilation compiles both CaseJson.java and ValengnTranslation.java together."""
    import shutil
    from fastapi.testclient import TestClient
    from backend.sandboxes.java_jacoco import runner as java_runner
    from backend.stages.stage3_translate import build_java_run_request

    if shutil.which("javac") is None:
        pytest.skip("Host javac not installed; sandbox-java container verification runs in Docker step")

    translation = (
        "package com.codevouch.gen.valengn;\n"
        "import com.codevouch.gen.CaseJson;\n"
        "import java.nio.file.Path;\n"
        "import java.util.Map;\n"
        "public class ValengnTranslation {\n"
        "    public static void main(String[] args) {\n"
        "        Map<String, Object> root = CaseJson.parseFile(Path.of(args[0]));\n"
        "        Map<String, Object> inputs = CaseJson.getObject(root, \"inputs\");\n"
        "        String fn = CaseJson.getString(inputs, \"function_code\", \"\");\n"
        "        String data = CaseJson.getString(inputs, \"input_data\", \"\");\n"
        "        String dt = CaseJson.getString(root, \"as_of_date\", \"\");\n"
        "        System.out.println(fn + \"|\" + data.length() + \"|\" + dt);\n"
        "    }\n"
        "}\n"
    )
    case_dict = {
        "case_id": "VALENGN-0007",
        "module": "VALENGN",
        "split": "heldout",
        "as_of_date": "20260329",
        "origin": "boundary",
        "inputs": {"function_code": "LUHN", "input_data": "4539148803436468".ljust(80)},
    }
    req = build_java_run_request(
        module="VALENGN",
        java_code=translation,
        case_json=json.dumps(case_dict),
        as_of_date="20260329",
        job_id="casejson-real-compile",
    )
    resp = TestClient(java_runner.app).post("/run", json=req.model_dump(mode="json"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["exit_code"] == 0
    stdout = base64.b64decode(body["outputs"]["stdout"]).decode("utf-8").strip()
    assert stdout == "LUHN|80|20260329"

    # Missing file still fails closed via UncheckedIOException (runtime_error, non-zero exit).
    req_missing = req.model_copy(update={"job_id": "casejson-missing-file", "args": ["does_not_exist.json", "out"]})
    resp_missing = TestClient(java_runner.app).post("/run", json=req_missing.model_dump(mode="json"))
    assert resp_missing.status_code == 200
    body_missing = resp_missing.json()
    assert body_missing["status"] == "runtime_error"
    assert body_missing["exit_code"] != 0
    stderr_missing = base64.b64decode(body_missing["outputs"]["stderr"]).decode("utf-8", "replace")
    assert "UncheckedIOException" in stderr_missing


def test_c16_spec_and_comparator_cover_all_four_valengn_mismatch_classes() -> None:
    """Verify general C16 formatting/semantic clauses and exact C3 detection of all 4 VALENGN mismatch shapes."""
    from backend.stages.stage3_translate import c16_translation_spec, compare_case_outputs

    spec = c16_translation_spec("VALENGN")
    assert "UncheckedIOException" in spec
    assert "blanket integer-padding" in spec
    assert "SIGN" in spec or "sign clause" in spec
    assert "USAGE (DISPLAY vs COMP-3)" in spec
    assert "PERFORM boundaries" in spec
    # Strictly general COBOL rules — no VALENGN variable/literal hardcoding
    for leaked in ("WS-LUHN-LENGTH", "00081", "VALENGN-0003", "Full validation passed for"):
        assert leaked not in spec

    def _b64(text: str) -> dict[str, str]:
        return {"stdout": base64.b64encode(text.encode("utf-8")).decode("ascii")}

    # 1. VALENGN-0003 shape (unexecuted PERFORM loop returns Y vs spurious 1010)
    r3 = compare_case_outputs(
        module="VALENGN",
        case_id="VALENGN-0003",
        channel=OutputChannel.STDOUT,
        legacy_outputs=_b64("RESULT=Y\nERROR_CODE=    \nERROR_MESSAGE=\nAS_OF_DATE=20260329\n"),
        candidate_outputs=_b64("RESULT=N\nERROR_CODE=1010\nERROR_MESSAGE=Luhn check failed\nAS_OF_DATE=20260329\n"),
    )
    assert r3.verdict == ParityVerdict.MISMATCH

    # 2. VALENGN-0008 shape (LINKAGE mutation before DISPLAY)
    r8 = compare_case_outputs(
        module="VALENGN",
        case_id="VALENGN-0008",
        channel=OutputChannel.STDOUT,
        legacy_outputs=_b64("  Full validation passed for 20260329        \nRESULT=Y\nERROR_CODE=    \nAS_OF_DATE=20260329\n"),
        candidate_outputs=_b64("  Full validation passed for BNKA000100000011\nRESULT=Y\nERROR_CODE=    \nAS_OF_DATE=20260329\n"),
    )
    assert r8.verdict == ParityVerdict.MISMATCH
    assert r8.diffs[0].record == 1

    # 3. VALENGN-0007 shape (PIC 9(5) zero-padding 00081 vs 81)
    r7 = compare_case_outputs(
        module="VALENGN",
        case_id="VALENGN-0007",
        channel=OutputChannel.STDOUT,
        legacy_outputs=_b64("RESULT=N\nERROR_CODE=1010\nERROR_MESSAGE=Luhn check failed (sum=00081, mod=1)\nAS_OF_DATE=20260329\n"),
        candidate_outputs=_b64("RESULT=N\nERROR_CODE=1010\nERROR_MESSAGE=Luhn check failed (sum=81, mod=1)\nAS_OF_DATE=20260329\n"),
    )
    assert r7.verdict == ParityVerdict.MISMATCH
    assert r7.diffs[0].record == 3

    # 4. VALENGN-0009 shape (step 1 pass -> step 2 VDAT 1005 vs aborted step 1 1010)
    r9 = compare_case_outputs(
        module="VALENGN",
        case_id="VALENGN-0009",
        channel=OutputChannel.STDOUT,
        legacy_outputs=_b64("RESULT=N\nERROR_CODE=1005\nERROR_MESSAGE=Day must be between 01 and 28 for month 02\nAS_OF_DATE=20260329\n"),
        candidate_outputs=_b64("RESULT=N\nERROR_CODE=1010\nERROR_MESSAGE=Luhn check failed (sum=4, mod=4)\nAS_OF_DATE=20260329\n"),
    )
    assert r9.verdict == ParityVerdict.MISMATCH
    assert [d.record for d in r9.diffs] == [2, 3]


def test_valengn_stdout_diff_gets_c4_legacy_source_and_detailed_outcome() -> None:
    """VALENGN stdout diffs must map to traced COBOL lines and translate_and_verify_detailed tracks repair telemetry."""
    from backend.stages.stage3_translate import compare_case_outputs, translate_and_verify_detailed

    def _b64(text: str) -> dict[str, str]:
        return {"stdout": base64.b64encode(text.encode("utf-8")).decode("ascii")}

    # Compare VALENGN stdout against a real VALENGN.cbl write line in trace output
    res = compare_case_outputs(
        module="VALENGN",
        case_id="VALENGN-0007",
        channel=OutputChannel.STDOUT,
        legacy_outputs={
            **_b64("RESULT=N\nERROR_CODE=1010\nERROR_MESSAGE=Luhn check failed (sum=00081, mod=1)\nAS_OF_DATE=20260329\n"),
            "trace": base64.b64encode(
                b"VALENGN.cbl:118: VALENGN 1000-MAIN\n"
                b"VALENGN.cbl:416: VALENGN 2300-VALIDATE-LUHN\n"
                b"VALENGN.cbl:417: VALENGN 2300-VALIDATE-LUHN\n"
            ).decode("ascii"),
        },
        candidate_outputs=_b64("RESULT=N\nERROR_CODE=1010\nERROR_MESSAGE=Luhn check failed (sum=81, mod=1)\nAS_OF_DATE=20260329\n"),
    )
    assert res.verdict == ParityVerdict.MISMATCH
    assert res.diffs[0].field == "ERROR_MESSAGE"
    assert res.diffs[0].legacy_source is not None
    assert res.diffs[0].legacy_source.file == "VALENGN.cbl"

    prompts_seen: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        if len(prompts_seen) == 1:
            return VALID_VALENGN_JAVA.replace("VALID", "BAD"), 200, 100
        return VALID_VALENGN_JAVA, 210, 110

    def fake_sandbox(_target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if _target == "cobol":
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs=_b64("RESULT=VALID\nAS_OF_DATE=20260329\n"),
            )
        out = "RESULT=VALID\nAS_OF_DATE=20260329\n" if "repair" in req.job_id else "RESULT=BAD\nAS_OF_DATE=20260329\n"
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs=_b64(out),
        )

    outcome = translate_and_verify_detailed(
        module="VALENGN",
        run_id="run-detailed-001",
        rules=[
            ExtractedRule(
                rule_id="R-VALENGN-001",
                module="VALENGN",
                statement="Validate amount.",
                lines=[SourceLineRange(file="VALENGN.cbl", start=118, end=125)],
                category=RuleCategory.VALIDATION,
            )
        ],
        fixtures=[
            CanonicalFixture(
                case_id="VALENGN-0001",
                module="VALENGN",
                split=FixtureSplit.REPAIR,
                as_of_date="20260329",
                origin=FixtureOrigin.MANUAL,
                inputs={"function_code": "VAMT", "input_data": "000100.00"},
            )
        ],
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
        enable_repair=True,
        stage2_context="Stage 2 mismatch note on VAMT zero-padding",
    )
    assert outcome.repair_attempts == 1
    assert outcome.repair_status == "repaired"
    assert len(outcome.repair_ledger_entries) == 1
    assert "Stage 2 mismatch note on VAMT zero-padding" in outcome.stage3_prompt
    assert "Stage 2 mismatch note on VAMT zero-padding" in outcome.repair_prompts[0]
    assert outcome.changes[0].evidence_valid is True


def test_c16_spec_enforces_full_move_replacement_and_literal_edited_pic_widths() -> None:
    from backend.stages.stage3_translate import c16_translation_spec

    for mod in ("VALENGN", "INTCALC"):
        spec = c16_translation_spec(mod)
        assert "OVERWRITES the entire" in spec
        assert "19 characters wide" in spec
        assert "23 characters wide" in spec




