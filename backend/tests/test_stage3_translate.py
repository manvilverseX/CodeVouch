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
