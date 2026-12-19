"""Deterministic, LLM-free behavioural comparison engine for CodeVouch."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Mapping, Sequence

from codevouch.comparison.policies import resolve_policy
from codevouch.models import (
    CaseResult,
    ComparisonPolicy,
    ComparisonStatus,
    FieldDifference,
    NumericPolicy,
    PercentSymbolPolicy,
    WhitespacePolicy,
)

_NUMBER_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
_EDITED_NUMBER_RE = re.compile(r"^[+\-$]*[\d,]+(?:\.\d+)?-?%?$")
_DATE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^\d{8}$"), "%Y%m%d"),
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "%Y-%m-%d"),
    (re.compile(r"^\d{2}/\d{2}/\d{4}$"), "%m/%d/%Y"),
)
_RATE_PERCENT_RE = re.compile(r"(?<=\d)%")


def parse_decimal(value: str, *, allow_edited: bool = True) -> Decimal | None:
    """Parse plain or COBOL-edited numeric text into exact Decimal (never float)."""
    cleaned = value.strip()
    if not cleaned:
        return None
    if allow_edited:
        if not _EDITED_NUMBER_RE.match(cleaned):
            return None
        trailing_neg = cleaned.endswith("-") and len(cleaned) > 1
        if trailing_neg:
            cleaned = cleaned[:-1].strip()
        if cleaned.endswith("%"):
            cleaned = cleaned[:-1].strip()
        cleaned = cleaned.replace("$", "").replace(",", "")
        if trailing_neg and not cleaned.startswith("-"):
            cleaned = f"-{cleaned}"
    if not _NUMBER_RE.match(cleaned):
        return None
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    return dec if dec.is_finite() else None


def parse_date(value: str) -> datetime | None:
    """Parse supported canonical date strings."""
    cleaned = value.strip()
    for pat, fmt in _DATE_PATTERNS:
        if pat.match(cleaned):
            try:
                return datetime.strptime(cleaned, fmt)
            except ValueError:
                return None
    return None


def _apply_whitespace(text: str, mode: WhitespacePolicy) -> str:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    if mode == WhitespacePolicy.PRESERVE:
        return norm
    if mode == WhitespacePolicy.TRAILING:
        return "\n".join(line.rstrip() for line in norm.split("\n")).rstrip("\n")
    return "\n".join(line.strip() for line in norm.split("\n")).strip()


def _apply_field_whitespace(text: str, mode: WhitespacePolicy) -> str:
    if mode == WhitespacePolicy.PRESERVE:
        return text
    if mode == WhitespacePolicy.TRAILING:
        return text.rstrip()
    return text.strip()


def _normalize_text_for_policy(text: str, policy: ComparisonPolicy) -> str:
    out = _apply_field_whitespace(text, policy.whitespace)
    if policy.percent_symbol == PercentSymbolPolicy.IGNORE:
        out = _RATE_PERCENT_RE.sub("", out)
    if not policy.case_sensitive:
        out = out.casefold()
    return out


def _as_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _compare_typed_scalar(
    expected: Any,
    actual: Any,
    *,
    field: str,
    record: int,
    policy: ComparisonPolicy,
) -> FieldDifference | None:
    """Enforce null/type distinction in exact mode before string-based comparison."""
    if policy.numeric_mode == NumericPolicy.EXACT:
        if (expected is None) != (actual is None):
            return FieldDifference(
                record=record,
                field=field,
                status=ComparisonStatus.VALUE_MISMATCH,
                expected="null" if expected is None else _as_str(expected),
                actual="null" if actual is None else _as_str(actual),
                note="Null vs non-null mismatch under strict comparison.",
            )
        if expected is None and actual is None:
            return None
        if isinstance(expected, bool) != isinstance(actual, bool):
            return FieldDifference(
                record=record,
                field=field,
                status=ComparisonStatus.FORMAT_MISMATCH,
                expected=_as_str(expected),
                actual=_as_str(actual),
                note="Boolean vs non-boolean JSON type mismatch under strict comparison.",
            )
        exp_container = isinstance(expected, (Mapping, list))
        act_container = isinstance(actual, (Mapping, list))
        if exp_container != act_container:
            return FieldDifference(
                record=record,
                field=field,
                status=ComparisonStatus.FORMAT_MISMATCH,
                expected=_as_str(expected),
                actual=_as_str(actual),
                note="JSON array/object vs scalar type mismatch under strict comparison.",
            )
        exp_num = isinstance(expected, (int, float, Decimal)) and not isinstance(expected, bool)
        act_num = isinstance(actual, (int, float, Decimal)) and not isinstance(actual, bool)
        if exp_num != act_num:
            return FieldDifference(
                record=record,
                field=field,
                status=ComparisonStatus.FORMAT_MISMATCH,
                expected=_as_str(expected),
                actual=_as_str(actual),
                note="Numeric vs string JSON type mismatch under strict comparison.",
            )
    return _compare_scalar(_as_str(expected), _as_str(actual), field=field, record=record, policy=policy)


def _compare_scalar(
    expected_raw: str,
    actual_raw: str,
    *,
    field: str,
    record: int,
    policy: ComparisonPolicy,
) -> FieldDifference | None:
    exp_ws = _apply_field_whitespace(expected_raw, policy.whitespace)
    act_ws = _apply_field_whitespace(actual_raw, policy.whitespace)

    exp_cmp = exp_ws if policy.case_sensitive else exp_ws.casefold()
    act_cmp = act_ws if policy.case_sensitive else act_ws.casefold()

    # Exact textual match under chosen whitespace & case policy.
    if exp_cmp == act_cmp:
        return None

    # Enforce strict percent-symbol policy BEFORE any numeric parsing strips '%'.
    if policy.percent_symbol == PercentSymbolPolicy.STRICT and (("%" in exp_cmp) != ("%" in act_cmp)):
        return FieldDifference(
            record=record,
            field=field,
            status=ComparisonStatus.FORMAT_MISMATCH,
            expected=expected_raw,
            actual=actual_raw,
            note="Percent symbol (%) differs and strict percent policy is active.",
        )

    # Handle ignore percent-symbol compatibility mode (legacy-v1).
    exp_no_pct = _RATE_PERCENT_RE.sub("", exp_cmp)
    act_no_pct = _RATE_PERCENT_RE.sub("", act_cmp)
    if exp_no_pct == act_no_pct and (exp_cmp != exp_no_pct or act_cmp != act_no_pct):
        if policy.percent_symbol == PercentSymbolPolicy.IGNORE:
            return None
        return FieldDifference(
            record=record,
            field=field,
            status=ComparisonStatus.FORMAT_MISMATCH,
            expected=expected_raw,
            actual=actual_raw,
            note="Percent symbol (%) differs and strict percent policy is active.",
        )

    # Whitespace-only difference under preserve policy.
    if exp_ws != act_ws and exp_ws.strip() == act_ws.strip():
        return FieldDifference(
            record=record,
            field=field,
            status=ComparisonStatus.FORMAT_MISMATCH,
            expected=expected_raw,
            actual=actual_raw,
            note="Whitespace difference detected.",
        )

    # Numeric inspection using exact Decimal (never binary float).
    allow_edited = policy.numeric_mode == NumericPolicy.DECIMAL_NORMALIZED
    exp_dec = parse_decimal(exp_no_pct if policy.percent_symbol == PercentSymbolPolicy.IGNORE else exp_ws, allow_edited=allow_edited)
    act_dec = parse_decimal(act_no_pct if policy.percent_symbol == PercentSymbolPolicy.IGNORE else act_ws, allow_edited=allow_edited)

    if exp_dec is not None and act_dec is not None:
        # Handle -0 vs +0 explicitly.
        if exp_dec == 0 and act_dec == 0:
            exp_neg_zero = exp_dec.is_signed()
            act_neg_zero = act_dec.is_signed()
            if exp_neg_zero != act_neg_zero and not policy.negative_zero_equal:
                return FieldDifference(
                    record=record,
                    field=field,
                    status=ComparisonStatus.FORMAT_MISMATCH,
                    expected=expected_raw,
                    actual=actual_raw,
                    note="Signed zero representation differs (-0 vs 0).",
                )

        if exp_dec == act_dec:
            # Numerically equal values may still differ in leading/trailing zeros or sign format.
            if policy.numeric_mode == NumericPolicy.EXACT:
                return FieldDifference(
                    record=record,
                    field=field,
                    status=ComparisonStatus.FORMAT_MISMATCH,
                    expected=expected_raw,
                    actual=actual_raw,
                    note="Numerically equal Decimal values differ in formatting/scale/leading zeros.",
                )
            exp_sig = exp_ws.strip().lstrip("+-").replace("$", "").replace(",", "").rstrip("-%")
            act_sig = act_ws.strip().lstrip("+-").replace("$", "").replace(",", "").rstrip("-%")
            if policy.leading_zeros == "preserve":
                exp_int = exp_sig.split(".", 1)[0]
                act_int = act_sig.split(".", 1)[0]
                if exp_int != act_int and exp_int.lstrip("0") == act_int.lstrip("0"):
                    return FieldDifference(
                        record=record,
                        field=field,
                        status=ComparisonStatus.FORMAT_MISMATCH,
                        expected=expected_raw,
                        actual=actual_raw,
                        note="Leading zero width differs.",
                    )
            if policy.trailing_zeros == "preserve":
                exp_frac = exp_sig.split(".", 1)[1] if "." in exp_sig else ""
                act_frac = act_sig.split(".", 1)[1] if "." in act_sig else ""
                if exp_frac != act_frac:
                    return FieldDifference(
                        record=record,
                        field=field,
                        status=ComparisonStatus.FORMAT_MISMATCH,
                        expected=expected_raw,
                        actual=actual_raw,
                        note="Trailing decimal scale differs.",
                    )
            if not (exp_dec == 0 and act_dec == 0 and policy.negative_zero_equal):
                if exp_ws.strip().startswith("-") != act_ws.strip().startswith("-") or exp_ws.strip().endswith("-") != act_ws.strip().endswith("-"):
                    return FieldDifference(
                        record=record,
                        field=field,
                        status=ComparisonStatus.FORMAT_MISMATCH,
                        expected=expected_raw,
                        actual=actual_raw,
                        note="Negative sign placement differs (leading vs trailing).",
                    )
            return None

        # Numerically unequal — detect sign inversion explicitly.
        note = "Numeric value mismatch (exact Decimal comparison)."
        if exp_dec == -act_dec and exp_dec != 0:
            note = "Sign mismatch: magnitudes agree but signs are opposite."
        elif abs(exp_dec - act_dec) == Decimal("0.01"):
            note = "Off-by-0.01 discrepancy (possible rounding-mode difference, e.g. HALF_UP vs HALF_EVEN)."
        return FieldDifference(
            record=record,
            field=field,
            status=ComparisonStatus.VALUE_MISMATCH,
            expected=expected_raw,
            actual=actual_raw,
            note=note,
        )

    # Check if both are dates in different formats vs different calendar dates.
    exp_date = parse_date(exp_ws)
    act_date = parse_date(act_ws)
    if exp_date is not None and act_date is not None:
        if exp_date == act_date:
            return FieldDifference(
                record=record,
                field=field,
                status=ComparisonStatus.FORMAT_MISMATCH,
                expected=expected_raw,
                actual=actual_raw,
                note="Same calendar date represented in different formats.",
            )
        return FieldDifference(
            record=record,
            field=field,
            status=ComparisonStatus.VALUE_MISMATCH,
            expected=expected_raw,
            actual=actual_raw,
            note="Calendar date mismatch.",
        )

    return FieldDifference(
        record=record,
        field=field,
        status=ComparisonStatus.VALUE_MISMATCH,
        expected=expected_raw,
        actual=actual_raw,
        note="Text/value mismatch.",
    )


def _compare_mapping(
    expected: Mapping[str, Any],
    actual: Mapping[str, Any],
    *,
    record: int,
    policy: ComparisonPolicy,
    prefix: str = "",
) -> list[FieldDifference]:
    diffs: list[FieldDifference] = []
    keys = list(expected.keys()) + [k for k in actual.keys() if k not in expected]
    for key in keys:
        field_name = f"{prefix}.{key}" if prefix else str(key)
        in_exp = key in expected
        in_act = key in actual
        if in_exp and not in_act:
            diffs.append(
                FieldDifference(
                    record=record,
                    field=field_name,
                    status=ComparisonStatus.MISSING_FIELD,
                    expected=_as_str(expected[key]),
                    actual="",
                    note="Field present in expected output but missing in actual output.",
                )
            )
            continue
        if in_act and not in_exp:
            diffs.append(
                FieldDifference(
                    record=record,
                    field=field_name,
                    status=ComparisonStatus.EXTRA_FIELD,
                    expected="",
                    actual=_as_str(actual[key]),
                    note="Unexpected field present in actual output.",
                )
            )
            continue
        ev = expected[key]
        av = actual[key]
        if isinstance(ev, Mapping) and isinstance(av, Mapping):
            diffs.extend(_compare_mapping(ev, av, record=record, policy=policy, prefix=field_name))
        elif isinstance(ev, list) and isinstance(av, list):
            diffs.extend(_compare_sequence(ev, av, policy=policy, prefix=field_name))
        else:
            diff = _compare_typed_scalar(ev, av, field=field_name, record=record, policy=policy)
            if diff is not None:
                diffs.append(diff)
    return diffs


def _compare_sequence(
    expected: Sequence[Any],
    actual: Sequence[Any],
    *,
    policy: ComparisonPolicy,
    prefix: str = "",
) -> list[FieldDifference]:
    diffs: list[FieldDifference] = []
    max_len = max(len(expected), len(actual))
    for idx in range(max_len):
        rec_num = idx + 1
        label = f"{prefix}[{idx}]" if prefix else f"record[{idx}]"
        if idx >= len(expected):
            diffs.append(
                FieldDifference(
                    record=rec_num,
                    field=label,
                    status=ComparisonStatus.EXTRA_FIELD,
                    expected="",
                    actual=_as_str(actual[idx]),
                    note="Extra record in actual output.",
                )
            )
            continue
        if idx >= len(actual):
            diffs.append(
                FieldDifference(
                    record=rec_num,
                    field=label,
                    status=ComparisonStatus.MISSING_FIELD,
                    expected=_as_str(expected[idx]),
                    actual="",
                    note="Missing record in actual output.",
                )
            )
            continue
        ev = expected[idx]
        av = actual[idx]
        if isinstance(ev, Mapping) and isinstance(av, Mapping):
            diffs.extend(_compare_mapping(ev, av, record=rec_num, policy=policy, prefix=prefix))
        else:
            diff = _compare_typed_scalar(ev, av, field=label, record=rec_num, policy=policy)
            if diff is not None:
                diffs.append(diff)
    return diffs


def _split_record_lines(text: str) -> list[str]:
    """Split text into record lines, ignoring a single terminating newline without hiding extra blank lines."""
    if text == "":
        return []
    if text.endswith("\n"):
        return text[:-1].split("\n")
    return text.split("\n")


def _compare_text(
    expected: str,
    actual: str,
    *,
    policy: ComparisonPolicy,
) -> list[FieldDifference]:
    exp_norm = _apply_whitespace(expected, policy.whitespace)
    act_norm = _apply_whitespace(actual, policy.whitespace)
    exp_lines = _split_record_lines(exp_norm)
    act_lines = _split_record_lines(act_norm)

    diffs: list[FieldDifference] = []
    if policy.whitespace == WhitespacePolicy.PRESERVE and (exp_norm.endswith("\n") != act_norm.endswith("\n")):
        diffs.append(
            FieldDifference(
                record=max(len(exp_lines), len(act_lines), 1),
                field="terminal_newline",
                status=ComparisonStatus.FORMAT_MISMATCH,
                expected="\\n" if exp_norm.endswith("\n") else "(none)",
                actual="\\n" if act_norm.endswith("\n") else "(none)",
                note="Terminal newline presence differs under preserve whitespace policy.",
            )
        )
    if policy.record_width is not None:
        for idx, line in enumerate(act_lines, start=1):
            if len(line) != policy.record_width:
                diffs.append(
                    FieldDifference(
                        record=idx,
                        field=f"line_{idx}.width",
                        status=ComparisonStatus.FORMAT_MISMATCH,
                        expected=str(policy.record_width),
                        actual=str(len(line)),
                        note=f"Actual record width {len(line)} != required {policy.record_width}.",
                    )
                )

    for idx in range(max(len(exp_lines), len(act_lines))):
        rec_num = idx + 1
        if idx >= len(exp_lines):
            diffs.append(
                FieldDifference(
                    record=rec_num,
                    field=f"line_{rec_num}",
                    status=ComparisonStatus.EXTRA_FIELD,
                    expected="",
                    actual=act_lines[idx],
                    note="Extra output line in actual output.",
                )
            )
            continue
        if idx >= len(act_lines):
            diffs.append(
                FieldDifference(
                    record=rec_num,
                    field=f"line_{rec_num}",
                    status=ComparisonStatus.MISSING_FIELD,
                    expected=exp_lines[idx],
                    actual="",
                    note="Missing output line in actual output.",
                )
            )
            continue
        diff = _compare_scalar(exp_lines[idx], act_lines[idx], field=f"line_{rec_num}", record=rec_num, policy=policy)
        if diff is not None:
            diffs.append(diff)
    return diffs


def _aggregate_case_status(diffs: Sequence[FieldDifference]) -> ComparisonStatus:
    if not diffs:
        return ComparisonStatus.MATCH
    statuses = {d.status for d in diffs}
    for priority in (
        ComparisonStatus.VALUE_MISMATCH,
        ComparisonStatus.MISSING_FIELD,
        ComparisonStatus.EXTRA_FIELD,
        ComparisonStatus.FORMAT_MISMATCH,
    ):
        if priority in statuses:
            return priority
    return diffs[0].status


def compare_case(
    case_id: str,
    expected: Any,
    actual: Any,
    *,
    policy: str | ComparisonPolicy | None = None,
    duration_ms: int = 0,
) -> CaseResult:
    """Compare one expected vs actual output under an explicit ComparisonPolicy."""
    pol = resolve_policy(policy)

    if expected is None and actual is None:
        return CaseResult(
            case_id=case_id,
            status=ComparisonStatus.INCONCLUSIVE,
            expected=expected,
            actual=actual,
            error_message="Both expected and actual outputs are missing.",
            duration_ms=duration_ms,
        )

    if isinstance(expected, Mapping) and isinstance(actual, Mapping):
        diffs = _compare_mapping(expected, actual, record=1, policy=pol)
    elif isinstance(expected, list) and isinstance(actual, list):
        diffs = _compare_sequence(expected, actual, policy=pol)
    elif isinstance(expected, str) and isinstance(actual, str):
        diffs = _compare_text(expected, actual, policy=pol)
    else:
        diff = _compare_typed_scalar(expected, actual, field="value", record=1, policy=pol)
        diffs = [diff] if diff is not None else []

    status = _aggregate_case_status(diffs)
    return CaseResult(
        case_id=case_id,
        status=status,
        expected=expected,
        actual=actual,
        differences=diffs,
        duration_ms=duration_ms,
    )
