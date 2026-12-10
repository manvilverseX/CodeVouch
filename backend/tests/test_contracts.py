"""Unit tests for CodeVouch C1-C16 Pydantic v2 contracts."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.core.contracts import (
    CHANGE_ID_REGEX,
    MUTANT_ID_REGEX,
    RULE_ID_REGEX,
    SANDBOX_TIMEOUT_COMPILE_S,
    SANDBOX_TIMEOUT_MUTATE_S,
    SANDBOX_TIMEOUT_RUN_S,
    TEST_ID_REGEX,
    AppEnv,
    AuditEvent,
    CanonicalFixture,
    ChangeReviewState,
    ChangeUnit,
    CreateRunRequest,
    DiffKind,
    ErrorDetail,
    ErrorEnvelope,
    ExtractedRule,
    FaultMode,
    FieldDiff,
    FixtureOrigin,
    FixtureSplit,
    GroundTruthRule,
    HealthResponse,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    ReviewAction,
    ReviewChangeRequest,
    RuleCategory,
    RunResponse,
    RunStatus,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLineRange,
    SourceLocation,
    TokenLedgerEntry,
    TraceEvent,
)


def test_sandbox_contracts_and_timeouts() -> None:
    assert SANDBOX_TIMEOUT_COMPILE_S == 60
    assert SANDBOX_TIMEOUT_RUN_S == 15
    assert SANDBOX_TIMEOUT_MUTATE_S == 120

    req = SandboxRunRequest(
        job_id="job-1",
        kind=SandboxKind.RUN,
        workdir_files={"INTCALC.cbl": "YmFzZTY0"},
        entrypoint="INTCALC",
        env={"AS_OF_DATE": "20260329"},
        timeout_s=SANDBOX_TIMEOUT_RUN_S,
        collect=["stdout", "INTEREST.RPT", "trace"],
    )
    assert req.kind == SandboxKind.RUN

    resp = SandboxRunResponse(
        job_id="job-1",
        status=SandboxStatus.OK,
        exit_code=0,
        duration_ms=412,
        outputs={"stdout": "b2s="},
        truncated=False,
    )
    assert resp.status == SandboxStatus.OK


def test_canonical_fixture_as_of_date_and_no_floats() -> None:
    valid = CanonicalFixture(
        case_id="INTCALC-0001",
        module="INTCALC",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.BOUNDARY,
        inputs={
            "accounts": [
                {"ACCT-NUMBER": "BNKA000100000011", "ACCT-CURRENT-BAL": "12345.67"}
            ]
        },
    )
    assert valid.as_of_date == "20260329"

    with pytest.raises(ValidationError):
        CanonicalFixture(
            case_id="INTCALC-0002",
            module="INTCALC",
            split=FixtureSplit.HELDOUT,
            as_of_date="2026-03-29",
            origin=FixtureOrigin.GEMINI,
            inputs={"accounts": []},
        )

    with pytest.raises(ValidationError):
        CanonicalFixture(
            case_id="INTCALC-0003",
            module="INTCALC",
            split=FixtureSplit.HELDOUT,
            as_of_date="20260230",
            origin=FixtureOrigin.GEMINI,
            inputs={"accounts": []},
        )

    with pytest.raises(ValidationError):
        CanonicalFixture(
            case_id="INTCALC-0004",
            module="INTCALC",
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={"accounts": [{"ACCT-CURRENT-BAL": 12345.67}]},
        )


def test_one_based_line_validation_and_parity() -> None:
    loc = SourceLocation(file="INTCALC.cbl", line=571)
    assert loc.line == 571

    with pytest.raises(ValidationError):
        SourceLocation(file="INTCALC.cbl", line=0)

    with pytest.raises(ValidationError):
        SourceLineRange(file="INTCALC.cbl", start=10, end=5)

    with pytest.raises(ValidationError):
        TraceEvent(
            seq=1,
            program="INTCALC",
            paragraph="3000-PROCESS-ACCOUNTS",
            file="INTCALC.cbl",
            line=0,
        )

    parity = ParityResult(
        case_id="INTCALC-0001",
        channel=OutputChannel.INTEREST_RPT,
        verdict=ParityVerdict.MISMATCH,
        diffs=[
            FieldDiff(
                record=47,
                field="INT-AMT",
                pic="S9(13)V99",
                legacy="10.50",
                candidate="10.49",
                kind=DiffKind.ROUNDING,
                legacy_source=loc,
            )
        ],
    )
    assert parity.diffs[0].kind == DiffKind.ROUNDING


def test_c5_id_regexes_and_c6_ground_truth() -> None:
    assert re.match(RULE_ID_REGEX, "R-INTCALC-001")
    assert re.match(TEST_ID_REGEX, "T-VALENGN-0042")
    assert re.match(CHANGE_ID_REGEX, "C-run1-003")
    assert re.match(MUTANT_ID_REGEX, "M-INTCALC-007")

    gt = GroundTruthRule(
        rule_id="GT-INTCALC-012",
        module="INTCALC",
        statement="Interest uses ROUNDED arithmetic.",
        lines=[SourceLineRange(file="INTCALC.cbl", start=520, end=536)],
        category=RuleCategory.ROUNDING,
        labeled_by=["Suhas", "Swarna"],
        agreed=True,
    )
    assert gt.agreed is True


def test_c8_c9_c12_and_api_dtos() -> None:
    err = ErrorEnvelope(
        error=ErrorDetail(
            code="GEMINI_RATE_LIMIT",
            message="Upstream 429 received",
            retryable=True,
            attempt=3,
        )
    )
    assert err.model_dump() == {
        "error": {
            "code": "GEMINI_RATE_LIMIT",
            "message": "Upstream 429 received",
            "retryable": True,
            "attempt": 3,
        }
    }

    audit = AuditEvent(
        seq=1,
        run_id="run-123",
        event_type="RUN_CREATED",
        timestamp=datetime.now(timezone.utc),
        prev_hash="0" * 64,
        event_hash="a" * 64,
        payload={"module": "VALENGN"},
    )
    assert audit.event_type == "RUN_CREATED"

    health = HealthResponse(status="ok", app_env=AppEnv.DEV)
    assert health.app_env == AppEnv.DEV

    req = CreateRunRequest(module="VALENGN", fault_mode=FaultMode.RATE_LIMIT_429X3)
    assert req.fault_mode == FaultMode.RATE_LIMIT_429X3

    ledger = TokenLedgerEntry(
        run_id="run-123",
        stage="stage1",
        model="gemini-2.5-flash",
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        estimated_cost_usd="0.000125",
        latency_ms=320,
    )
    assert ledger.estimated_cost_usd == "0.000125"

    with pytest.raises(ValidationError):
        TokenLedgerEntry(
            run_id="run-123",
            stage="stage1",
            model="gemini-2.5-flash",
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            estimated_cost_usd="not-a-number",
            latency_ms=320,
        )

    rule = ExtractedRule(
        rule_id="R-VALENGN-001",
        module="VALENGN",
        statement="Validates bank code against table.",
        category=RuleCategory.VALIDATION,
        source_lines=[SourceLineRange(file="VALENGN.cbl", start=160, end=190)],
    )
    change = ChangeUnit(
        change_id="C-run123-001",
        run_id="run-123",
        module="VALENGN",
        rule_ids=["R-VALENGN-001"],
        legacy_lines=[SourceLineRange(file="VALENGN.cbl", start=160, end=190)],
        java_code="public class ValengnTranslation {}",
        state=ChangeReviewState.CHECKED,
    )
    review = ReviewChangeRequest(action=ReviewAction.ACCEPT)
    assert review.action == ReviewAction.ACCEPT

    run = RunResponse(
        run_id=uuid4(),
        module="VALENGN",
        status=RunStatus.COMPLETED,
        created_at=datetime.now(timezone.utc),
        rules=[rule],
        changes=[change],
        token_ledger=[ledger],
    )
    assert run.status == RunStatus.COMPLETED


def test_model_json_schema_generation() -> None:
    for model_cls in (
        SandboxRunRequest,
        SandboxRunResponse,
        CanonicalFixture,
        ParityResult,
        TraceEvent,
        GroundTruthRule,
        AuditEvent,
        ErrorEnvelope,
        HealthResponse,
        CreateRunRequest,
        ReviewChangeRequest,
        RunResponse,
    ):
        schema = model_cls.model_json_schema()
        assert "properties" in schema
        assert schema["type"] == "object"
