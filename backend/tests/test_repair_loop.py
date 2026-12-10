"""Tests for bounded repair loop (C15 repair-split isolation, max 3 tries, snapshot rollback)."""

from __future__ import annotations

import base64

import pytest

from backend.core.contracts import (
    CanonicalFixture,
    FixtureOrigin,
    FixtureSplit,
    ParityVerdict,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
)
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient
from backend.stages.repair_loop import HeldOutIsolationError, MAX_REPAIR_ATTEMPTS, run_bounded_repair

JAVA_TEMPLATE = """package com.codevouch.gen.intcalc;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;

public class IntcalcTranslation {
    // VERSION: __VER__
    public static void main(String[] args) {
        BigDecimal x = new BigDecimal("10.50");
        Clock c = Clock.systemUTC();
    }
}
"""


def _repair_fixtures(count: int = 2) -> list[CanonicalFixture]:
    return [
        CanonicalFixture(
            case_id=f"INTCALC-000{i}",
            module="INTCALC",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.BOUNDARY,
            inputs={
                "accounts": [
                    {
                        "ACCT-NUMBER": f"BNKA00010000001{i}",
                        "ACCT-TYPE": "SV",
                        "ACCT-STATUS": "A",
                        "ACCT-CURRENT-BAL": "1000.00",
                        "ACCT-INTEREST-RATE": "0.020000",
                    }
                ]
            },
        )
        for i in range(1, count + 1)
    ]


def test_repair_rejects_heldout_fixture() -> None:
    heldout = CanonicalFixture(
        case_id="INTCALC-9001",
        module="INTCALC",
        split=FixtureSplit.HELDOUT,
        as_of_date="20260329",
        origin=FixtureOrigin.BOUNDARY,
        inputs={"accounts": []},
    )
    gemini = GeminiClient(sdk_caller=lambda _m, _p, _t, _s: ("", 1, 1), sleep_fn=lambda _: None)
    sandbox = SandboxClient(
        handler=lambda _t, r: SandboxRunResponse(job_id=r.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=1)
    )
    with pytest.raises(HeldOutIsolationError, match="split=='repair'"):
        run_bounded_repair(
            run_id="run-heldout",
            module="INTCALC",
            initial_java_code=JAVA_TEMPLATE.replace("__VER__", "V0"),
            fixtures=[heldout],
            sources={"INTCALC.cbl": ["       GOBACK."]},
            gemini_client=gemini,
            sandbox_client=sandbox,
        )


def test_repair_succeeds_within_three_attempts_using_repair_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_MODEL_REPAIR", "gemini-2.5-pro")
    repair_versions = [
        JAVA_TEMPLATE.replace("__VER__", "V1_STILL_BAD"),
        JAVA_TEMPLATE.replace("__VER__", "V2_PASS"),
    ]
    models_seen: list[str] = []

    def fake_sdk(model: str, _prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        models_seen.append(model)
        return repair_versions.pop(0), 300, 100

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "cobol":
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={"INTEREST.RPT": base64.b64encode(b"10.50").decode("ascii")},
            )
        java_src = base64.b64decode(req.workdir_files["src/com/codevouch/gen/intcalc/IntcalcTranslation.java"]).decode()
        out = b"10.50" if "V2_PASS" in java_src else b"10.49"
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"INTEREST.RPT": base64.b64encode(out).decode("ascii")},
        )

    outcome = run_bounded_repair(
        run_id="run-rep-ok",
        module="INTCALC",
        initial_java_code=JAVA_TEMPLATE.replace("__VER__", "V0_BAD"),
        fixtures=_repair_fixtures(1),
        sources={"INTCALC.cbl": ["       COMPUTE WS-INTEREST-AMOUNT ROUNDED = 1."]},
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    )

    assert outcome.status == "repaired"
    assert outcome.evidence_valid is True
    assert outcome.attempts == 2
    assert "V2_PASS" in outcome.final_java_code
    assert models_seen == ["gemini-2.5-pro", "gemini-2.5-pro"]
    assert outcome.attempt_logs[-1].status == "repaired"


def test_repair_reverts_on_regression_and_escalates_after_three_attempts() -> None:
    # V0 passes case 1, fails case 2 (1/2 passing).
    # V1 regresses (breaks case 1 -> 0/2 passing) -> rollback to V0!
    # V2 fails compile -> rollback to V0!
    # V3 still fails case 2 (1/2) -> escalated after 3 tries with V0 snapshot preserved!
    candidates = [
        JAVA_TEMPLATE.replace("__VER__", "V1_REGRESS"),
        JAVA_TEMPLATE.replace("__VER__", "V2_COMPILE_ERR"),
        JAVA_TEMPLATE.replace("__VER__", "V3_STILL_PARTIAL"),
    ]

    def fake_sdk(_m: str, _p: str, _t: float, _s: int) -> tuple[str, int, int]:
        return candidates.pop(0), 200, 80

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            java_src = base64.b64decode(req.workdir_files["src/com/codevouch/gen/intcalc/IntcalcTranslation.java"]).decode()
            if "V2_COMPILE_ERR" in java_src:
                return SandboxRunResponse(
                    job_id=req.job_id,
                    status=SandboxStatus.COMPILE_ERROR,
                    exit_code=1,
                    duration_ms=10,
                    outputs={"stderr": base64.b64encode(b"javac error").decode("ascii")},
                )
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)

        if target == "cobol":
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={"INTEREST.RPT": base64.b64encode(b"10.50").decode("ascii")},
            )

        case_id = req.workdir_files["case.json"]
        is_case1 = b"INTCALC-0001" in base64.b64decode(case_id)
        java_src = base64.b64decode(req.workdir_files["src/com/codevouch/gen/intcalc/IntcalcTranslation.java"]).decode()
        if "V1_REGRESS" in java_src:
            out = b"99.99"  # breaks case 1 too!
        else:
            out = b"10.50" if is_case1 else b"10.49"
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"INTEREST.RPT": base64.b64encode(out).decode("ascii")},
        )

    v0_code = JAVA_TEMPLATE.replace("__VER__", "V0_SNAPSHOT")
    outcome = run_bounded_repair(
        run_id="run-rep-esc",
        module="INTCALC",
        initial_java_code=v0_code,
        fixtures=_repair_fixtures(2),
        sources={"INTCALC.cbl": ["       COMPUTE WS-INTEREST-AMOUNT ROUNDED = 1."]},
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    )

    assert outcome.status == "escalated"
    assert outcome.evidence_valid is False
    assert outcome.attempts == MAX_REPAIR_ATTEMPTS == 3
    assert outcome.rollbacks == 2
    assert "V0_SNAPSHOT" in outcome.final_java_code
    assert outcome.attempt_logs[0].status == "reverted_on_regression"
    assert outcome.attempt_logs[1].status == "reverted_on_regression"
    assert outcome.attempt_logs[-1].status == "escalated"
    assert outcome.final_parity_results[0].verdict == ParityVerdict.MATCH
    assert outcome.final_parity_results[1].verdict == ParityVerdict.MISMATCH
