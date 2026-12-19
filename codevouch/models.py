"""Strongly typed data models for the reusable CodeVouch verification framework."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from codevouch.exceptions import ExitCode


class ComparisonStatus(str, Enum):
    """Explicit classification of comparison and execution outcomes."""

    MATCH = "MATCH"
    VALUE_MISMATCH = "VALUE_MISMATCH"
    MISSING_FIELD = "MISSING_FIELD"
    EXTRA_FIELD = "EXTRA_FIELD"
    FORMAT_MISMATCH = "FORMAT_MISMATCH"
    COMPILATION_ERROR = "COMPILATION_ERROR"
    EXECUTION_ERROR = "EXECUTION_ERROR"
    TIMEOUT = "TIMEOUT"
    UNSUPPORTED = "UNSUPPORTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class WhitespacePolicy(str, Enum):
    PRESERVE = "preserve"
    TRAILING = "trailing"
    STRIP = "strip"


class NumericPolicy(str, Enum):
    EXACT = "exact"
    DECIMAL = "decimal"
    DECIMAL_NORMALIZED = "decimal-normalized"


class PercentSymbolPolicy(str, Enum):
    STRICT = "strict"
    IGNORE = "ignore"


class ComparisonPolicy(BaseModel):
    """Declarative, versioned comparison policy. Never silently discards differences."""

    model_config = ConfigDict(extra="forbid")

    name: str = "strict-v2"
    version: str = "2.0"
    numeric_mode: NumericPolicy = NumericPolicy.EXACT
    whitespace: WhitespacePolicy = WhitespacePolicy.PRESERVE
    percent_symbol: PercentSymbolPolicy = PercentSymbolPolicy.STRICT
    negative_zero_equal: bool = False
    leading_zeros: Literal["preserve", "ignore"] = "preserve"
    trailing_zeros: Literal["preserve", "ignore"] = "preserve"
    case_sensitive: bool = True
    record_width: int | None = Field(default=None, ge=1, le=65536)


class SourceReference(BaseModel):
    """Optional 1-based source reference clearly marking verified vs heuristic basis."""

    model_config = ConfigDict(extra="forbid")

    file: str
    line: int | None = Field(default=None, ge=1)
    end_line: int | None = Field(default=None, ge=1)
    basis: Literal["verified", "heuristic", "unmapped"] = "unmapped"


class FieldDifference(BaseModel):
    """Structured record- and field-level discrepancy between expected and actual output."""

    model_config = ConfigDict(extra="forbid")

    record: int = Field(default=1, ge=1)
    field: str
    status: ComparisonStatus
    expected: str = ""
    actual: str = ""
    note: str = ""
    original_source: SourceReference | None = None
    translated_source: SourceReference | None = None


class CaseResult(BaseModel):
    """Outcome for a single evaluated test case."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    status: ComparisonStatus
    expected: Any = None
    actual: Any = None
    differences: list[FieldDifference] = Field(default_factory=list)
    duration_ms: int = Field(default=0, ge=0)
    error_message: str | None = None


class VerificationSummary(BaseModel):
    """Aggregate metrics across all evaluated cases (never claims mathematical equivalence)."""

    model_config = ConfigDict(extra="forbid")

    total_cases: int = Field(default=0, ge=0)
    matched: int = Field(default=0, ge=0)
    value_mismatches: int = Field(default=0, ge=0)
    missing_fields: int = Field(default=0, ge=0)
    extra_fields: int = Field(default=0, ge=0)
    format_mismatches: int = Field(default=0, ge=0)
    compilation_errors: int = Field(default=0, ge=0)
    execution_errors: int = Field(default=0, ge=0)
    timeouts: int = Field(default=0, ge=0)
    unsupported: int = Field(default=0, ge=0)
    inconclusive: int = Field(default=0, ge=0)
    agreement_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    verdict: Literal["PASS", "FAIL", "ERROR", "UNSUPPORTED", "INCONCLUSIVE"] = "INCONCLUSIVE"
    exit_code: int = int(ExitCode.SUCCESS)

    @property
    def label(self) -> str:
        """Human-readable summary line."""
        return (
            f"{self.verdict}: {self.matched}/{self.total_cases} evaluated test cases agreed "
            f"({self.agreement_pct:.2f}%)"
        )


class ProgramConfig(BaseModel):
    """Declarative specification for one side (original or translated) of a verification pair."""

    model_config = ConfigDict(extra="forbid")

    language: str
    source: str
    copybooks: list[str] = Field(default_factory=list)
    entrypoint: str | None = None
    recorded_output: str | None = None


class ReportConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: Literal["text", "json", "markdown", "html"] = "json"
    output: str | None = None


class CodeVouchConfig(BaseModel):
    """Declarative v1 configuration schema (`codevouch.yaml`). Permits no shell commands."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    name: str | None = None
    mode: Literal["offline", "sandbox", "local"] = "offline"
    original: ProgramConfig
    translated: ProgramConfig
    fixtures: str | None = None
    expected_outputs: str | None = None
    actual_outputs: str | None = None
    comparison: ComparisonPolicy = Field(default_factory=ComparisonPolicy)
    timeout_s: int = Field(default=15, ge=1, le=300)
    compile_timeout_s: int = Field(default=60, ge=1, le=300)
    report: ReportConfig = Field(default_factory=ReportConfig)


class VerificationResult(BaseModel):
    """Complete structured verification result emitted by Python API and CLI."""

    model_config = ConfigDict(extra="forbid")

    project: str = "CodeVouch"
    name: str = "verification"
    engine_version: str = "0.2.0"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    mode: Literal["offline", "local", "sandbox"] = "offline"
    original_language: str = "cobol"
    translated_language: str = "java"
    policy: ComparisonPolicy = Field(default_factory=ComparisonPolicy)
    source_hashes: dict[str, str] = Field(default_factory=dict)
    input_hashes: dict[str, str] = Field(default_factory=dict)
    cases: list[CaseResult] = Field(default_factory=list)
    summary: VerificationSummary = Field(default_factory=VerificationSummary)
    limitations: list[str] = Field(
        default_factory=lambda: [
            "Behavioural agreement applies only to the evaluated test cases and does not establish mathematical equivalence across all inputs.",
        ]
    )
    environment: dict[str, str] = Field(default_factory=dict)

    @property
    def passed(self) -> bool:
        """True only when at least one case ran and every case matched."""
        return self.summary.verdict == "PASS"

    @property
    def exit_code(self) -> ExitCode:
        return ExitCode(self.summary.exit_code)


class ProviderUsage(BaseModel):
    """Token usage and timing returned by an AI provider adapter."""

    model_config = ConfigDict(extra="forbid")

    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    duration_ms: int = Field(default=0, ge=0)
    estimated_cost_usd: str | None = None


class ProviderResponse(BaseModel):
    """Normalized AI provider response keeping requested and resolved models distinct."""

    model_config = ConfigDict(extra="forbid")

    provider: str
    requested_model: str
    resolved_model: str | None = None
    text: str
    usage: ProviderUsage = Field(default_factory=ProviderUsage)
    is_mock: bool = False
    raw_metadata: dict[str, Any] = Field(default_factory=dict)
