"""Single source of truth for CodeVouch cross-team contracts (C1-C16) and API DTOs."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# C1: Sandbox Runner Timeouts (seconds)
# ---------------------------------------------------------------------------
SANDBOX_TIMEOUT_COMPILE_S = 60
SANDBOX_TIMEOUT_RUN_S = 15
SANDBOX_TIMEOUT_MUTATE_S = 120

SANDBOX_TIMEOUTS_S: dict[str, int] = {
    "compile": SANDBOX_TIMEOUT_COMPILE_S,
    "run": SANDBOX_TIMEOUT_RUN_S,
    "mutate": SANDBOX_TIMEOUT_MUTATE_S,
}

# ---------------------------------------------------------------------------
# C5: Backend-Minted ID Regex Constants
# ---------------------------------------------------------------------------
RULE_ID_REGEX = r"^R-[A-Z0-9]+-\d{3}$"
TEST_ID_REGEX = r"^T-[A-Z0-9]+-\d{4}$"
CHANGE_ID_REGEX = r"^C-[A-Za-z0-9_-]+-\d{3}$"
MUTANT_ID_REGEX = r"^M-[A-Z0-9]+-\d{3}$"
GROUND_TRUTH_ID_REGEX = r"^GT-[A-Z0-9]+-\d{3}$"

_YYYYMMDD_RE = re.compile(r"^\d{8}$")
_DECIMAL_STR_RE = re.compile(r"^-?\d+(\.\d+)?$")


def _assert_no_floats(value: Any, path: str = "inputs") -> None:
    """Recursively reject float values so monetary/numeric values stay decimal strings."""
    if isinstance(value, float):
        raise ValueError(f"Float value not allowed at {path}; use a decimal string instead.")
    if isinstance(value, dict):
        for k, v in value.items():
            _assert_no_floats(v, f"{path}.{k}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _assert_no_floats(item, f"{path}[{idx}]")


class ContractModel(BaseModel):
    """Base Pydantic v2 model for CodeVouch contracts."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# ---------------------------------------------------------------------------
# C1: Sandbox Runner HTTP API
# ---------------------------------------------------------------------------
class SandboxKind(str, Enum):
    COMPILE = "compile"
    RUN = "run"
    MUTATE = "mutate"


class SandboxStatus(str, Enum):
    OK = "ok"
    COMPILE_ERROR = "compile_error"
    RUNTIME_ERROR = "runtime_error"
    TIMEOUT = "timeout"
    OOM = "oom"


class SandboxRunRequest(ContractModel):
    job_id: str
    kind: SandboxKind
    workdir_files: dict[str, str] = Field(default_factory=dict)
    entrypoint: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    timeout_s: int = Field(default=SANDBOX_TIMEOUT_RUN_S, ge=1, le=SANDBOX_TIMEOUT_MUTATE_S)
    collect: list[str] = Field(default_factory=lambda: ["stdout", "stderr"])


class SandboxRunResponse(ContractModel):
    job_id: str
    status: SandboxStatus
    exit_code: int
    duration_ms: int = Field(..., ge=0)
    outputs: dict[str, str] = Field(default_factory=dict)
    truncated: bool = False


# ---------------------------------------------------------------------------
# C2: Canonical Fixture
# ---------------------------------------------------------------------------
class FixtureSplit(str, Enum):
    REPAIR = "repair"
    HELDOUT = "heldout"


class FixtureOrigin(str, Enum):
    GEMINI = "gemini"
    BOUNDARY = "boundary"
    MANUAL = "manual"


class CanonicalFixture(ContractModel):
    case_id: str
    module: str
    split: FixtureSplit
    as_of_date: str
    origin: FixtureOrigin
    inputs: dict[str, Any]

    @field_validator("as_of_date")
    @classmethod
    def validate_as_of_date(cls, v: str) -> str:
        if not _YYYYMMDD_RE.match(v):
            raise ValueError("as_of_date must be an 8-digit YYYYMMDD string.")
        try:
            datetime.strptime(v, "%Y%m%d")
        except ValueError as exc:
            raise ValueError(f"as_of_date is not a valid calendar date: {v}") from exc
        return v

    @field_validator("inputs")
    @classmethod
    def validate_inputs_no_floats(cls, v: dict[str, Any]) -> dict[str, Any]:
        _assert_no_floats(v, "inputs")
        return v


# ---------------------------------------------------------------------------
# C3 & C4: Parity Result, Diff Schema, Line Numbers & Trace Convention
# ---------------------------------------------------------------------------
class OutputChannel(str, Enum):
    INTEREST_RPT = "INTEREST.RPT"
    STDOUT = "stdout"
    LINKAGE = "linkage"


class ParityVerdict(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    LEGACY_ERROR = "legacy_error"
    CANDIDATE_ERROR = "candidate_error"
    SKIPPED = "skipped"


class DiffKind(str, Enum):
    ROUNDING = "rounding"
    TRUNCATION = "truncation"
    SIGN = "sign"
    DATE = "date"
    WHITESPACE = "whitespace"
    OTHER = "other"


class SourceLocation(ContractModel):
    file: str
    line: int = Field(..., ge=1)


class SourceLineRange(ContractModel):
    file: str
    start: int = Field(..., ge=1)
    end: int = Field(..., ge=1)

    @model_validator(mode="after")
    def validate_range(self) -> SourceLineRange:
        if self.end < self.start:
            raise ValueError("end line must be >= start line")
        return self


class FieldDiff(ContractModel):
    record: int = Field(..., ge=1)
    field: str
    pic: str
    legacy: str
    candidate: str
    kind: DiffKind
    legacy_source: SourceLocation | None = None
    candidate_source: SourceLocation | None = None
    candidate_lines: SourceLineRange | None = None
    candidate_change_id: str | None = None
    candidate_change_ids: list[str] = Field(default_factory=list)
    candidate_mapping_basis: str | None = None


class ParityResult(ContractModel):
    case_id: str
    channel: OutputChannel
    verdict: ParityVerdict
    diffs: list[FieldDiff] = Field(default_factory=list)


class TraceEvent(ContractModel):
    seq: int = Field(..., ge=0)
    program: str
    paragraph: str
    file: str
    line: int = Field(..., ge=1)


# ---------------------------------------------------------------------------
# C6: Ground-Truth Schema
# ---------------------------------------------------------------------------
class RuleCategory(str, Enum):
    ROUNDING = "rounding"
    DAYCOUNT = "daycount"
    VALIDATION = "validation"
    TIERING = "tiering"
    STATUS = "status"
    IO = "io"


class GroundTruthRule(ContractModel):
    rule_id: str = Field(..., pattern=GROUND_TRUTH_ID_REGEX)
    module: str
    statement: str
    lines: list[SourceLineRange] = Field(..., min_length=1)
    category: RuleCategory
    labeled_by: list[str] = Field(..., min_length=1)
    agreed: bool
    notes: str = ""


# ---------------------------------------------------------------------------
# C8: Audit Hash Event
# ---------------------------------------------------------------------------
class AuditEvent(ContractModel):
    seq: int | None = Field(default=None, ge=0)
    run_id: str | None = None
    event_type: str
    timestamp: datetime
    prev_hash: str
    event_hash: str
    payload: dict[str, Any] = Field(default_factory=dict)


class AuditTrailResponse(ContractModel):
    """Response schema for GET /api/runs/{run_id}/audit."""

    run_id: str
    verified: bool
    event_count: int
    head_hash: str
    tamper_detail: str | None = None
    events: list[AuditEvent]


# ---------------------------------------------------------------------------
# C9: Shared Enums & Error Envelope
# ---------------------------------------------------------------------------
class ChangeReviewState(str, Enum):
    PROPOSED = "proposed"
    CHECKED = "checked"
    ACCEPTED = "accepted"
    EDITED = "edited"
    RECHECKED = "rechecked"
    REJECTED = "rejected"


class ReviewAction(str, Enum):
    ACCEPT = "accept"
    EDIT = "edit"
    REJECT = "reject"


class ErrorDetail(ContractModel):
    code: str
    message: str
    retryable: bool = False
    attempt: int = Field(default=1, ge=1)


class ErrorEnvelope(ContractModel):
    error: ErrorDetail


# ---------------------------------------------------------------------------
# C12: Fault Injection
# ---------------------------------------------------------------------------
class FaultMode(str, Enum):
    RATE_LIMIT_429X3 = "429x3"
    UNAVAILABLE_503X1 = "503x1"
    TIMEOUT = "timeout"
    BAD_JSON = "bad_json"
    PROMPT_INJECTION = "prompt_injection"


# ---------------------------------------------------------------------------
# Core API DTOs for /openapi.json
# ---------------------------------------------------------------------------
class AppEnv(str, Enum):
    DEV = "dev"
    DEMO = "demo"


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class HealthResponse(ContractModel):
    status: str
    app_env: AppEnv
    version: str = "0.1.0"
    services: dict[str, str] = Field(default_factory=dict)


class KeyCheckResponse(ContractModel):
    valid: bool


class CreateRunRequest(ContractModel):
    module: str
    baseline: Literal["B0", "B1", "B2"] = "B2"
    fault_mode: FaultMode | None = None


class ExtractedRule(ContractModel):
    rule_id: str = Field(..., pattern=RULE_ID_REGEX)
    module: str
    statement: str
    category: RuleCategory
    lines: list[SourceLineRange] = Field(
        ...,
        min_length=1,
        validation_alias=AliasChoices("lines", "source_lines"),
    )
    risk_flags: list[str] = Field(default_factory=list)
    comment_claims: list[str] = Field(default_factory=list)
    verified_symbols: list[str] = Field(default_factory=list)
    static_verified: bool = False

    @property
    def source_lines(self) -> list[SourceLineRange]:
        return self.lines


class ChangeUnit(ContractModel):
    change_id: str = Field(..., pattern=CHANGE_ID_REGEX)
    run_id: str
    module: str
    title: str | None = None
    sequence: int = Field(default=1, ge=1)
    java_lines: SourceLineRange | None = None
    mapping_basis: str = "unmapped"
    cobol_paragraphs: list[str] = Field(default_factory=list)
    unresolved_paragraphs: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)
    legacy_lines: list[SourceLineRange] = Field(default_factory=list)
    java_package: str = ""
    java_class: str = ""
    java_code: str
    state: ChangeReviewState = ChangeReviewState.PROPOSED
    parity_results: list[ParityResult] = Field(default_factory=list)
    evidence_valid: bool = False
    review_reason: str | None = None
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ChangeListResponse(ContractModel):
    run_id: str
    changes: list[ChangeUnit] = Field(default_factory=list)


class ChangeReviewRequest(ContractModel):
    action: ReviewAction
    edited_code: str | None = None
    reason: str | None = None


ReviewChangeRequest = ChangeReviewRequest


class ChangeReviewResponse(ContractModel):
    change: ChangeUnit
    reverify_triggered: bool
    audit_head_hash: str | None = None
    audit_event_count: int = Field(default=0, ge=0)
    changes: list[ChangeUnit] = Field(default_factory=list)
    java_code: str | None = None
    unlinked_rule_ids: list[str] = Field(default_factory=list)
    human_accepted: bool = False
    accepted_change_count: int = Field(default=0, ge=0)
    total_change_count: int = Field(default=0, ge=0)


class TokenLedgerEntry(ContractModel):
    run_id: str
    stage: str
    model: str
    prompt_tokens: int = Field(..., ge=0)
    completion_tokens: int = Field(..., ge=0)
    total_tokens: int = Field(..., ge=0)
    estimated_cost_usd: str
    latency_ms: int = Field(..., ge=0)
    # The model the provider says answered. Google can redirect a retired model id to another model.
    served_model: str | None = None
    attempts: int | None = Field(default=None, ge=0)

    @field_validator("estimated_cost_usd")
    @classmethod
    def validate_decimal_string(cls, v: str) -> str:
        if not _DECIMAL_STR_RE.match(v):
            raise ValueError("estimated_cost_usd must be a decimal string.")
        return v


class RunResponse(ContractModel):
    run_id: UUID
    module: str
    status: RunStatus
    baseline: Literal["B0", "B1", "B2"] = "B2"
    created_at: datetime
    updated_at: datetime | None = None
    rules: list[ExtractedRule] = Field(default_factory=list)
    changes: list[ChangeUnit] = Field(default_factory=list)
    parity_results: list[ParityResult] = Field(default_factory=list)
    token_ledger: list[TokenLedgerEntry] = Field(default_factory=list)
    repair_attempts: int = Field(default=0, ge=0)
    audit_head_hash: str | None = None
    audit_event_count: int = Field(default=0, ge=0)
    java_code: str | None = None
    unlinked_rule_ids: list[str] = Field(default_factory=list)
    human_accepted: bool = False
    accepted_change_count: int = Field(default=0, ge=0)
    total_change_count: int = Field(default=0, ge=0)


class RunExecuteRequest(ContractModel):
    fixtures: list[CanonicalFixture] = Field(default_factory=list)
    enable_repair: bool = False
    compare_legacy: bool = True
    generate_stage2_inputs: bool = Field(default_factory=lambda: False)


class RunExecuteResponse(ContractModel):
    run: RunResponse
    rules: list[ExtractedRule] = Field(default_factory=list)
    changes: list[ChangeUnit] = Field(default_factory=list)
