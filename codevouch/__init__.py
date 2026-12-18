"""CodeVouch: behavioural verification framework for legacy software modernisation."""

from codevouch.comparison.policies import (
    DECIMAL_NORMALIZED,
    LEGACY_V1,
    NAMED_POLICIES,
    STRICT_V2,
    resolve_policy,
)
from codevouch.config import load_config
from codevouch.exceptions import (
    CodeVouchError,
    ConfigurationError,
    ExecutionError,
    ExitCode,
    ProviderError,
    TimeoutExecutionError,
    UnsupportedProgramError,
)
from codevouch.models import (
    CaseResult,
    CodeVouchConfig,
    ComparisonPolicy,
    ComparisonStatus,
    FieldDifference,
    NumericPolicy,
    PercentSymbolPolicy,
    ProviderResponse,
    ProviderUsage,
    SourceReference,
    VerificationResult,
    VerificationSummary,
    WhitespacePolicy,
)
from codevouch.reporting.renderers import render_report
from codevouch.verification.engine import (
    ENGINE_VERSION,
    compare_outputs,
    verify,
    verify_from_config,
)

__version__ = ENGINE_VERSION

__all__ = [
    "CaseResult",
    "CodeVouchConfig",
    "CodeVouchError",
    "ComparisonPolicy",
    "ComparisonStatus",
    "ConfigurationError",
    "DECIMAL_NORMALIZED",
    "ENGINE_VERSION",
    "ExecutionError",
    "ExitCode",
    "FieldDifference",
    "LEGACY_V1",
    "NAMED_POLICIES",
    "NumericPolicy",
    "PercentSymbolPolicy",
    "ProviderError",
    "ProviderResponse",
    "ProviderUsage",
    "STRICT_V2",
    "SourceReference",
    "TimeoutExecutionError",
    "UnsupportedProgramError",
    "VerificationResult",
    "VerificationSummary",
    "WhitespacePolicy",
    "__version__",
    "compare_outputs",
    "load_config",
    "render_report",
    "resolve_policy",
    "verify",
    "verify_from_config",
]
