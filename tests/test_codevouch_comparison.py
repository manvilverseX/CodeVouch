"""Unit tests for the deterministic codevouch comparison engine and policies."""

from __future__ import annotations

from decimal import Decimal

import pytest

from codevouch import (
    ComparisonPolicy,
    ComparisonStatus,
    ConfigurationError,
    NumericPolicy,
    PercentSymbolPolicy,
    WhitespacePolicy,
    resolve_policy,
)
from codevouch.comparison.engine import compare_case, parse_date, parse_decimal
from codevouch.comparison.legacy_adapter import compare_with_legacy_c3

pytestmark = pytest.mark.offline


def test_parse_decimal_handles_cobol_edited_tokens_and_rejects_non_numbers() -> None:
    assert parse_decimal("123.45") == Decimal("123.45")
    assert parse_decimal("$1,234.50-") == Decimal("-1234.50")
    assert parse_decimal("8.25%") == Decimal("8.25")
    assert parse_decimal("8.25%", allow_edited=False) is None
    assert parse_decimal("not-a-number") is None
    assert parse_decimal("") is None


def test_parse_date_supported_formats() -> None:
    d1 = parse_date("20260330")
    d2 = parse_date("2026-03-30")
    d3 = parse_date("03/30/2026")
    assert d1 is not None and d1 == d2 == d3
    assert parse_date("2026-02-31") is None


def test_strict_v2_flags_percent_symbol_while_legacy_v1_ignores_it() -> None:
    exp = {"rate": "5.00"}
    act = {"rate": "5.00%"}

    strict_res = compare_case("INV-1", exp, act, policy="strict-v2")
    assert strict_res.status == ComparisonStatus.FORMAT_MISMATCH
    assert "%" in strict_res.differences[0].note

    legacy_res = compare_case("INV-1", exp, act, policy="legacy-v1")
    assert legacy_res.status == ComparisonStatus.MATCH
    assert legacy_res.differences == []


def test_rounding_discrepancy_is_reported_with_note() -> None:
    res = compare_case("ROUND-001", {"interest": "0.01"}, {"interest": "0.00"}, policy="strict-v2")
    assert res.status == ComparisonStatus.VALUE_MISMATCH
    assert "0.01" in res.differences[0].note


def test_statement_date_future_sign_inversion_detected() -> None:
    exp = {"days": "00005", "interest": "5.00"}
    act = {"days": "-00005", "interest": "-5.00"}
    res = compare_case("INT-003-FUTURE-STMT", exp, act, policy="strict-v2")
    assert res.status == ComparisonStatus.VALUE_MISMATCH
    assert len(res.differences) == 2
    assert all("Sign mismatch" in d.note for d in res.differences)


def test_negative_zero_and_leading_trailing_zeros_under_strict_vs_normalized() -> None:
    strict_nz = compare_case("Z-1", {"v": "0.00"}, {"v": "-0.00"}, policy="strict-v2")
    assert strict_nz.status == ComparisonStatus.FORMAT_MISMATCH

    norm_nz = compare_case("Z-1", {"v": "0.00"}, {"v": "-0.00"}, policy="decimal-normalized")
    assert norm_nz.status == ComparisonStatus.MATCH

    strict_lz = compare_case("L-1", {"acct": "0042"}, {"acct": "42"}, policy="strict-v2")
    assert strict_lz.status == ComparisonStatus.FORMAT_MISMATCH

    strict_tz = compare_case("T-1", {"amt": "10.00"}, {"amt": "10.0"}, policy="strict-v2")
    assert strict_tz.status == ComparisonStatus.FORMAT_MISMATCH

    norm_tz = compare_case("T-1", {"amt": "10.00"}, {"amt": "10.0"}, policy="decimal-normalized")
    assert norm_tz.status == ComparisonStatus.MATCH


def test_missing_and_extra_fields_and_records() -> None:
    res = compare_case("F-1", {"a": "1", "b": "2"}, {"a": "1", "c": "3"}, policy="strict-v2")
    statuses = {d.field: d.status for d in res.differences}
    assert statuses["b"] == ComparisonStatus.MISSING_FIELD
    assert statuses["c"] == ComparisonStatus.EXTRA_FIELD

    seq = compare_case("S-1", [{"x": "1"}, {"x": "2"}], [{"x": "1"}], policy="strict-v2")
    assert seq.status == ComparisonStatus.MISSING_FIELD


def test_fixed_width_record_and_whitespace_modes() -> None:
    pol = ComparisonPolicy(
        name="fixed",
        version="2.0",
        numeric_mode=NumericPolicy.EXACT,
        whitespace=WhitespacePolicy.PRESERVE,
        percent_symbol=PercentSymbolPolicy.STRICT,
        record_width=20,
    )
    ok = compare_case("R-1", "ACCT1     0042ACTIVE", "ACCT1     0042ACTIVE", policy=pol)
    assert ok.status == ComparisonStatus.MATCH

    bad = compare_case("R-2", "ACCT1     0042ACTIVE", "ACCT142ACTIVE", policy=pol)
    assert bad.status == ComparisonStatus.VALUE_MISMATCH
    assert any(
        d.field == "line_1.width" and d.status == ComparisonStatus.FORMAT_MISMATCH
        for d in bad.differences
    )

    ws_only = compare_case("R-3", "ACCT1     ", "ACCT1", policy="strict-v2")
    assert ws_only.status == ComparisonStatus.FORMAT_MISMATCH

    tr = compare_case("W-1", "ABC   ", "ABC", policy="decimal-normalized")
    assert tr.status == ComparisonStatus.MATCH


def test_date_format_vs_value_mismatch() -> None:
    fmt = compare_case("D-1", {"dt": "20260330"}, {"dt": "2026-03-30"}, policy="strict-v2")
    assert fmt.status == ComparisonStatus.FORMAT_MISMATCH

    val = compare_case("D-2", {"dt": "20260330"}, {"dt": "20260331"}, policy="strict-v2")
    assert val.status == ComparisonStatus.VALUE_MISMATCH


def test_both_none_is_inconclusive() -> None:
    res = compare_case("N-1", None, None, policy="strict-v2")
    assert res.status == ComparisonStatus.INCONCLUSIVE


def test_unknown_policy_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        resolve_policy("nonexistent-policy")


def test_legacy_c3_adapter_delegates_cleanly() -> None:
    res = compare_with_legacy_c3(
        case_id="C3-1",
        channel="stdout",
        expected="RESULT=Y\nERROR_CODE=\n",
        actual="RESULT=Y\nERROR_CODE=\n",
    )
    assert res.status == ComparisonStatus.MATCH
