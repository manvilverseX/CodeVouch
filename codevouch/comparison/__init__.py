"""Deterministic comparison engine and versioned policies."""

from codevouch.comparison.engine import compare_case, parse_date, parse_decimal
from codevouch.comparison.policies import (
    DECIMAL_NORMALIZED,
    LEGACY_V1,
    NAMED_POLICIES,
    STRICT_V2,
    resolve_policy,
)

__all__ = [
    "DECIMAL_NORMALIZED",
    "LEGACY_V1",
    "NAMED_POLICIES",
    "STRICT_V2",
    "compare_case",
    "parse_date",
    "parse_decimal",
    "resolve_policy",
]
