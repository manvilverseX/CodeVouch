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


def test_equal_score_non_regressing_candidate_advances_working_draft() -> None:
    """Both 0->0 and k->k ties must advance working_code/best_valid_code without changing best_passing_code."""
    # Baseline passes 1/2 (V0_PASS1).
    # Attempt 1 ties at 1/2 (V1_TIE1) -> preserves case 1 -> working_code for Attempt 2 MUST be V1_TIE1!
    # Attempt 2 breaks compilation (V2_BAD_COMPILE) -> working_code reverts to V0_PASS1/V1_TIE1; Attempt 3 sees compiler diagnostic!
    # Attempt 3 ties at 1/2 (V3_TIE1) -> never strictly beats V0_PASS1 (1/2) -> escalated returns best_passing_code (V0_PASS1).
    candidates = [
        JAVA_TEMPLATE.replace("__VER__", "V1_TIE1"),
        JAVA_TEMPLATE.replace("__VER__", "V2_BAD_COMPILE"),
        JAVA_TEMPLATE.replace("__VER__", "V3_TIE1"),
    ]
    prompts_seen: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        return candidates.pop(0), 200, 80

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            java_src = base64.b64decode(req.workdir_files["src/com/codevouch/gen/intcalc/IntcalcTranslation.java"]).decode()
            if "V2_BAD_COMPILE" in java_src:
                return SandboxRunResponse(
                    job_id=req.job_id,
                    status=SandboxStatus.COMPILE_ERROR,
                    exit_code=1,
                    duration_ms=10,
                    outputs={"stderr": base64.b64encode(b"missing semicolon on line 99").decode("ascii")},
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
        is_case1 = b"INTCALC-0001" in base64.b64decode(req.workdir_files["case.json"])
        out = b"10.50" if is_case1 else b"10.49"
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"INTEREST.RPT": base64.b64encode(out).decode("ascii")},
        )

    outcome = run_bounded_repair(
        run_id="run-tie-advance",
        module="INTCALC",
        initial_java_code=JAVA_TEMPLATE.replace("__VER__", "V0_PASS1"),
        fixtures=_repair_fixtures(2),
        sources={"INTCALC.cbl": ["       COMPUTE WS-INTEREST-AMOUNT ROUNDED = 1."]},
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    )

    assert outcome.status == "escalated"
    assert outcome.has_valid_executable is True
    # Attempt 2 received V1_TIE1 as working_code (equal-score non-regressing candidate advanced)!
    assert "V1_TIE1" in prompts_seen[1]
    # Attempt 2 saw sample failing repair fixture input in prompt
    assert "INTCALC-0002" in prompts_seen[0]
    # Attempt 3 did NOT get erased by V2_BAD_COMPILE and saw Attempt 2's javac error in attempt_history!
    assert "V2_BAD_COMPILE" not in prompts_seen[2]
    assert "missing semicolon on line 99" in prompts_seen[2]
    # Exhaustion returns best_passing_code (V0_PASS1), unchanged on strict-improvement rule
    assert "V0_PASS1" in outcome.final_java_code


def test_repair_explicit_failure_when_no_candidate_ever_compiles() -> None:
    """When baseline and all 3 attempts fail compilation, report explicit compile_failed with has_valid_executable=False."""
    candidates = [
        JAVA_TEMPLATE.replace("__VER__", f"V{i}_BROKEN")
        for i in range(1, 4)
    ]

    def fake_sdk(_m: str, _p: str, _t: float, _s: int) -> tuple[str, int, int]:
        return candidates.pop(0), 100, 50

    def fail_compile_sandbox(_target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.COMPILE_ERROR,
                exit_code=1,
                duration_ms=5,
                outputs={"stderr": base64.b64encode(b"syntax failure").decode("ascii")},
            )
        return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=5)

    outcome = run_bounded_repair(
        run_id="run-all-broken",
        module="INTCALC",
        initial_java_code=JAVA_TEMPLATE.replace("__VER__", "V0_BROKEN"),
        fixtures=_repair_fixtures(1),
        sources={"INTCALC.cbl": ["       GOBACK."]},
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fail_compile_sandbox),
    )

    assert outcome.status == "compile_failed"
    assert outcome.has_valid_executable is False
    assert outcome.evidence_valid is False
    assert outcome.attempts == 3


def test_repair_prompt_includes_execution_checklist_and_excludes_heldout() -> None:
    """Repair prompt must guide inspection of initialization, PERFORM bounds, mutations, and PIC formatting without leaking heldout."""
    from backend.stages.repair_loop import _format_repair_prompt, RepairAttemptLog

    prompt = _format_repair_prompt(
        module="VALENGN",
        java_package="com.codevouch.gen.valengn",
        java_class="ValengnTranslation",
        current_java="class ValengnTranslation {}",
        failing_results=[],
        repair_samples=[{"case_id": "VALENGN-0003", "split": "repair", "inputs": {"function_code": "VACT"}}],
        attempt_history=[RepairAttemptLog(attempt=1, status="mismatch", passed_count=5, total_count=7, detail="5/7")],
        wrapped_sources="<UNTRUSTED_LEGACY_CODE>\n1:        GOBACK.\n</UNTRUSTED_LEGACY_CODE>",
    )
    assert "WORKING-STORAGE initial/zero defaults" in prompt
    assert "PERFORM ... UNTIL" in prompt
    assert "LINKAGE fields" in prompt
    assert "Sample failing repair fixture inputs" in prompt
    assert "VALENGN-0003" in prompt
    assert "VALENGN-0007" not in prompt
    assert "VALENGN-0009" not in prompt
    # Full C16 spec (canonical case.json keys and formatting rules) preserved inside repair prompt
    assert "as_of_date" in prompt
    assert "function_code" in prompt
    assert "CaseJson.parseFile" in prompt


def test_repair_skips_duplicate_baseline_when_initial_parity_supplied() -> None:
    """When Stage 3 supplies initial_parity_results, repair must reuse them rather than re-running baseline."""
    from backend.core.contracts import OutputChannel, ParityResult

    calls: list[str] = []

    def fake_sdk(_m: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        assert "Stage 2 trace failure note" in prompt
        return JAVA_TEMPLATE.replace("__VER__", "V1_FIXED"), 100, 50

    def fake_sandbox(_target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        calls.append(f"{_target}:{req.kind.value}:{req.job_id}")
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=5)
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=5,
            outputs={"INTEREST.RPT": base64.b64encode(b"OK").decode("ascii")},
        )

    precomputed = [
        ParityResult(
            case_id="INTCALC-0001",
            channel=OutputChannel.INTEREST_RPT,
            verdict=ParityVerdict.MISMATCH,
            diffs=[],
        )
    ]
    outcome = run_bounded_repair(
        run_id="run-no-dup-base",
        module="INTCALC",
        initial_java_code=JAVA_TEMPLATE.replace("__VER__", "V0"),
        fixtures=_repair_fixtures(1),
        sources={"INTCALC.cbl": ["       GOBACK."]},
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
        stage2_context="Stage 2 trace failure note",
        initial_parity_results=precomputed,
    )
    assert outcome.status == "repaired"
    assert not any("baseline" in c for c in calls)
    assert len(outcome.repair_prompts) == 1


