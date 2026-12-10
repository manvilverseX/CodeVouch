"""Tests for INTCALC.cbl Stage 1 tuning (R3/R4, day-count, boilerplate filter) & Stage 3 C16."""

from __future__ import annotations

import base64
import json

from backend.core.contracts import (
    CanonicalFixture,
    FixtureOrigin,
    FixtureSplit,
    OutputChannel,
    ParityVerdict,
    RuleCategory,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
)
from backend.core.gemini_client import GeminiClient
from backend.core.prompt_guard import UNTRUSTED_OPEN_TAG
from backend.core.sandbox_client import SandboxClient
from backend.stages.stage1_rules import extract_rules_detailed
from backend.stages.stage3_translate import translate_and_verify

INTCALC_JAVA = """package com.codevouch.gen.intcalc;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;

public class IntcalcTranslation {
    public static void main(String[] args) {
        BigDecimal interest = new BigDecimal("10.50").setScale(2, RoundingMode.HALF_UP);
        BigDecimal truncated = new BigDecimal("4.85").setScale(2, RoundingMode.DOWN);
        Clock clock = Clock.fixed(LocalDate.of(2026, 3, 29).atStartOfDay(ZoneOffset.UTC).toInstant(), ZoneOffset.UTC);
        System.out.println(interest.toPlainString());
    }
}
"""


def test_intcalc_stage1_rules_skip_boilerplate_and_flag_r4_contradiction() -> None:
    payload = {
        "rules": [
            {
                "statement": "GOBACK",
                "category": "status",
                "lines": [{"file": "INTCALC.cbl", "start": 253, "end": 253}],
                "risk_flags": [],
                "comment_claims": [],
            },
            {
                "statement": "Selects ACT/365 for CHECKING/SAVINGS, ACT/360 for MONEY-MARKET/CD, and 30/360 for LOAN/MORTGAGE accounts.",
                "category": "daycount",
                "lines": [{"file": "INTCALC.cbl", "start": 521, "end": 537}],
                "risk_flags": [],
                "comment_claims": [],
            },
            {
                "statement": "Applies US 30/360 day-count adjustment: D1=31 becomes 30, and D2=31 becomes 30 when D1=30.",
                "category": "daycount",
                "lines": [{"file": "INTCALC.cbl", "start": 427, "end": 438}],
                "risk_flags": [],
                "comment_claims": [],
            },
            {
                "statement": "Computes compounded monthly interest using ROUNDED arithmetic (half away from zero), contradicting the comment claiming banker's rounding.",
                "category": "rounding",
                "lines": [{"file": "INTCALC.cbl", "start": 366, "end": 367}],
                "risk_flags": [],
                "comment_claims": [],
            },
            {
                "statement": "Uses system CURRENT-DATE as the interest calculation end date.",
                "category": "io",
                "lines": [{"file": "INTCALC.cbl", "start": 266, "end": 267}],
                "risk_flags": [],
                "comment_claims": [],
            },
        ]
    }
    prompts_seen: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        return json.dumps(payload), 2500, 500

    outcome = extract_rules_detailed(
        module="INTCALC",
        run_id="run-intcalc-s1",
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
    )

    prompt = prompts_seen[0]
    assert UNTRUSTED_OPEN_TAG in prompt
    assert "ACT/360" in prompt
    assert "ACT/365" in prompt
    assert "30/360" in prompt
    assert "FUNCTION CURRENT-DATE" in prompt
    assert "354-357" in prompt
    assert "Skip boilerplate" in prompt

    # GOBACK boilerplate filtered out; 4 domain rules remain
    assert len(outcome.rules) == 4
    assert [r.rule_id for r in outcome.rules] == [
        "R-INTCALC-001",
        "R-INTCALC-002",
        "R-INTCALC-003",
        "R-INTCALC-004",
    ]
    assert all(r.static_verified for r in outcome.rules)

    rounding_rule = outcome.rules[2]
    assert rounding_rule.category == RuleCategory.ROUNDING
    assert "comment_contradicts_code:rounded_half_away_from_zero" in rounding_rule.risk_flags
    assert any("banker's rounding" in c.lower() for c in rounding_rule.comment_claims)


def test_intcalc_stage3_c16_and_interest_rpt_parity() -> None:
    prompts_seen: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        return f"```java\n{INTCALC_JAVA}\n```", 1800, 600

    cobol_reqs: list[SandboxRunRequest] = []
    java_reqs: list[SandboxRunRequest] = []

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            assert "src/com/codevouch/gen/intcalc/IntcalcTranslation.java" in req.workdir_files
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=100)
        (cobol_reqs if target == "cobol" else java_reqs).append(req)
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=40,
            outputs={"INTEREST.RPT": base64.b64encode(b"BNKA000100000011 10.50").decode("ascii")},
        )

    fixtures = [
        CanonicalFixture(
            case_id="INTCALC-0001",
            module="INTCALC",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.BOUNDARY,
            inputs={
                "accounts": [
                    {
                        "ACCT-NUMBER": "BNKA000100000011",
                        "ACCT-TYPE": "SV",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "1000.00",
                        "ACCT-INTEREST-RATE": "0.020000",
                        "ACCT-OPEN-DATE": "20240101",
                        "ACCT-LAST-STMT-DATE": "20260228",
                    }
                ]
            },
        )
    ]

    changes, _ = translate_and_verify(
        module="INTCALC",
        run_id="run-intcalc-s3",
        rules=[],
        fixtures=fixtures,
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
        compare_legacy=True,
    )

    prompt = prompts_seen[0]
    assert UNTRUSTED_OPEN_TAG in prompt
    assert "com.codevouch.gen.intcalc" in prompt
    assert "IntcalcTranslation" in prompt
    assert "INTEREST.RPT" in prompt
    assert "RoundingMode.HALF_UP" in prompt
    assert "RoundingMode.DOWN" in prompt

    ch = changes[0]
    assert ch.java_package == "com.codevouch.gen.intcalc"
    assert ch.java_class == "IntcalcTranslation"
    assert ch.evidence_valid is True
    assert ch.parity_results[0].channel == OutputChannel.INTEREST_RPT
    assert ch.parity_results[0].verdict == ParityVerdict.MATCH

    # The legacy side runs through the shared ACCTREC loader, not a bare "INTCALC" entrypoint.
    assert len(cobol_reqs) == 1
    assert cobol_reqs[0].entrypoint == "INTCALC_LOADER.cbl"
    assert "intcalc_accounts.txt" in cobol_reqs[0].workdir_files
    assert "samples/cobol-banking-masterclass/INTCALC.cbl" in cobol_reqs[0].workdir_files
    # Java gets a pre-created out/ directory as args[1].
    assert java_reqs[0].args == ["case.json", "out"]
    assert "out/.keep" in java_reqs[0].workdir_files


def test_intcalc_stage3_bad_fixture_is_a_legacy_error_not_a_crash() -> None:
    def fake_sdk(_m: str, _prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        return INTCALC_JAVA, 10, 10

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        assert target == "java", "an unloadable fixture must never reach sandbox-cobol"
        return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=1)

    bad = CanonicalFixture(
        case_id="INTCALC-BAD",
        module="INTCALC",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={"accounts": [{"ACCT-NUMBER": "BNKA000100000011", "ACCT-CURRENT-BAL": "1000.00"}]},
    )
    changes, _ = translate_and_verify(
        module="INTCALC",
        run_id="run-intcalc-bad",
        rules=[],
        fixtures=[bad],
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    )
    result = changes[0].parity_results[0]
    assert result.verdict == ParityVerdict.LEGACY_ERROR
    assert result.diffs[0].field == "fixture_layout"
    assert changes[0].evidence_valid is False
