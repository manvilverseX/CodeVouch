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


def test_strict_v2_distinguishes_null_empty_string_and_numeric_vs_string() -> None:
    null_vs_empty = compare_case("T-1", {"x": None}, {"x": ""}, policy="strict-v2")
    assert null_vs_empty.status == ComparisonStatus.VALUE_MISMATCH
    assert "Null" in null_vs_empty.differences[0].note

    num_vs_str = compare_case("T-2", {"x": 10}, {"x": "10"}, policy="strict-v2")
    assert num_vs_str.status == ComparisonStatus.FORMAT_MISMATCH
    assert "type mismatch" in num_vs_str.differences[0].note.lower()

    bool_vs_str = compare_case("T-3", {"x": True}, {"x": "true"}, policy="strict-v2")
    assert bool_vs_str.status == ComparisonStatus.FORMAT_MISMATCH

    # Legacy compatibility preserves string-coerced matching.
    assert compare_case("T-4", {"x": 10}, {"x": "10"}, policy="legacy-v1").status == ComparisonStatus.MATCH


def test_decimal_normalized_rejects_percent_symbol_when_scale_also_differs() -> None:
    res = compare_case("P-1", {"rate": "5.0%"}, {"rate": "5.00"}, policy="decimal-normalized")
    assert res.status == ComparisonStatus.FORMAT_MISMATCH
    assert "%" in res.differences[0].note

    # Historical legacy-v1 still ignores '%' after numeric rates.
    legacy = compare_case("P-1", {"rate": "5.0%"}, {"rate": "5.00"}, policy="legacy-v1")
    assert legacy.status == ComparisonStatus.MATCH


def test_fixed_width_record_with_single_trailing_newline_passes() -> None:
    pol = ComparisonPolicy(
        name="fixed-nl",
        version="2.0",
        numeric_mode=NumericPolicy.EXACT,
        whitespace=WhitespacePolicy.PRESERVE,
        percent_symbol=PercentSymbolPolicy.STRICT,
        record_width=20,
    )
    ok = compare_case("NL-1", "ACCT1     0042ACTIVE\n", "ACCT1     0042ACTIVE\n", policy=pol)
    assert ok.status == ComparisonStatus.MATCH
    assert ok.differences == []

    # Double trailing newline represents a real extra blank record line and is still caught.
    bad = compare_case("NL-2", "ACCT1     0042ACTIVE\n\n", "ACCT1     0042ACTIVE\n\n", policy=pol)
    assert bad.status == ComparisonStatus.FORMAT_MISMATCH
    assert any(d.field == "line_2.width" for d in bad.differences)

    # Terminal newline presence difference must fail under preserve whitespace policy.
    nl_diff = compare_case("NL-3", "ACCT1     0042ACTIVE\n", "ACCT1     0042ACTIVE", policy=pol)
    assert nl_diff.status == ComparisonStatus.FORMAT_MISMATCH
    assert any(d.field == "terminal_newline" for d in nl_diff.differences)

    # legacy-v1 trims trailing whitespace/newlines and remains unchanged.
    assert compare_case("NL-4", "ACCT1\n", "ACCT1", policy="legacy-v1").status == ComparisonStatus.MATCH


def test_strict_v2_rejects_json_array_or_object_matching_string_repr() -> None:
    arr_res = compare_case("C-1", {"v": ["1", "2"]}, {"v": "['1', '2']"}, policy="strict-v2")
    assert arr_res.status == ComparisonStatus.FORMAT_MISMATCH
    assert "array/object" in arr_res.differences[0].note.lower()

    obj_res = compare_case("C-2", {"v": {"a": 1}}, {"v": "{'a': 1}"}, policy="strict-v2")
    assert obj_res.status == ComparisonStatus.FORMAT_MISMATCH
    assert "array/object" in obj_res.differences[0].note.lower()

    top_res = compare_case("C-3", ["1", "2"], "['1', '2']", policy="strict-v2")
    assert top_res.status == ComparisonStatus.FORMAT_MISMATCH

    # legacy-v1 compatibility unchanged.
    assert compare_case("C-4", {"v": ["1", "2"]}, {"v": "['1', '2']"}, policy="legacy-v1").status == ComparisonStatus.MATCH
