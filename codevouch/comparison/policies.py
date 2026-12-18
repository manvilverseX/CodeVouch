"""Named, versioned behavioural comparison policies."""

from __future__ import annotations

from codevouch.exceptions import ConfigurationError
from codevouch.models import (
    ComparisonPolicy,
    NumericPolicy,
    PercentSymbolPolicy,
    WhitespacePolicy,
)

STRICT_V2 = ComparisonPolicy(
    name="strict-v2",
    version="2.0",
    numeric_mode=NumericPolicy.EXACT,
    whitespace=WhitespacePolicy.PRESERVE,
    percent_symbol=PercentSymbolPolicy.STRICT,
    negative_zero_equal=False,
    leading_zeros="preserve",
    trailing_zeros="preserve",
    case_sensitive=True,
)

LEGACY_V1 = ComparisonPolicy(
    name="legacy-v1",
    version="1.0",
    numeric_mode=NumericPolicy.DECIMAL_NORMALIZED,
    whitespace=WhitespacePolicy.TRAILING,
    percent_symbol=PercentSymbolPolicy.IGNORE,
    negative_zero_equal=True,
    leading_zeros="ignore",
    trailing_zeros="ignore",
    case_sensitive=True,
)

DECIMAL_NORMALIZED = ComparisonPolicy(
    name="decimal-normalized",
    version="2.0",
    numeric_mode=NumericPolicy.DECIMAL_NORMALIZED,
    whitespace=WhitespacePolicy.TRAILING,
    percent_symbol=PercentSymbolPolicy.STRICT,
    negative_zero_equal=True,
    leading_zeros="ignore",
    trailing_zeros="ignore",
    case_sensitive=True,
)

NAMED_POLICIES: dict[str, ComparisonPolicy] = {
    "strict-v2": STRICT_V2,
    "legacy-v1": LEGACY_V1,
    "decimal-normalized": DECIMAL_NORMALIZED,
}


def resolve_policy(policy: str | ComparisonPolicy | None = None) -> ComparisonPolicy:
    """Resolve a policy name or object, defaulting to explicit strict-v2."""
    if policy is None:
        return STRICT_V2.model_copy(deep=True)
    if isinstance(policy, ComparisonPolicy):
        return policy.model_copy(deep=True)
    key = policy.strip().lower()
    if key not in NAMED_POLICIES:
        valid = ", ".join(sorted(NAMED_POLICIES))
        raise ConfigurationError(
            f"Unknown comparison policy {policy!r}. Supported policies: {valid}.",
            code="UNKNOWN_POLICY",
        )
    return NAMED_POLICIES[key].model_copy(deep=True)
