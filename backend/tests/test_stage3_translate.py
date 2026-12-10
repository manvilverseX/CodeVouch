"""Tests for Stage 3 Java C16 generation, C1 sandbox execution, and C3 parity."""

from __future__ import annotations

import base64
import json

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

    changes2, _ = translate_and_verify(
        module="VALENGN",
        run_id="run-s3-unreach",
        rules=[],
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=SandboxClient(handler=unreachable_cobol),
        compare_legacy=True,
    )
    assert changes2[0].evidence_valid is False
    assert changes2[0].parity_results[0].verdict == ParityVerdict.LEGACY_ERROR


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
