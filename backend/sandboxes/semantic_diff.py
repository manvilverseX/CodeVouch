"""Copybook-aware C3 semantic field diff across linkage, stdout, and INTEREST.RPT channels."""

from __future__ import annotations

import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal, Mapping, Sequence

from backend.core.contracts import (
    DiffKind,
    FieldDiff,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    SourceLocation,
)
from backend.sandboxes.copybook_parser import ParsedCopybook

WhitespaceMode = Literal["strict", "trailing", "strip"]

VALENGN_LINKAGE_PICS: dict[str, str] = {
    "LS-FUNCTION-CODE": "X(4)",
    "LS-INPUT-DATA": "X(80)",
    "LS-RESULT-CODE": "X(1)",
    "LS-ERROR-CODE": "X(4)",
    "LS-ERROR-MESSAGE": "X(80)",
}

INTEREST_RPT_FIELD_PICS: dict[str, str] = {
    "ACCT-NUMBER": "X(16)",
    "ACCT-TYPE": "X(4)",
    "BAL": "S9(13)V99",
    "RATE": "S9(3)V9(6)",
    "CONV": "X(7)",
    "DAYS": "S9(5)",
    "INT-AMT": "S9(13)V99",
    "NEW-BAL": "S9(13)V99",
    "TOTAL-INT-ACCRUED": "S9(15)V99",
    "ACCOUNTS-PROCESSED": "9(7)",
}

_DATE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^\d{8}$"), "%Y%m%d"),
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "%Y-%m-%d"),
    (re.compile(r"^\d{2}/\d{2}/\d{4}$"), "%m/%d/%Y"),
)

_INTCALC_DETAIL_RE = re.compile(
    r"^\s*"
    r"(?P<acct>[A-Z0-9_-]{4,16})\s+"
    r"(?P<acct_type>[A-Z]{2,4})\s+"
    r"(?P<bal>[+\-$]*[\d,]+\.\d{2}-?)\s+"
    r"(?P<rate>\d+\.\d+)%?\s+"  # GnuCOBOL INTCALC prints the rate without '%'
    r"(?P<conv>ACT/360|ACT/365|30/360)\s+"
    r"(?P<days>-?[\d,]+-?)\s+"  # COBOL never prints a sign here, but a translation may
    r"(?P<int_amt>[+\-$]*[\d,]+\.\d{2}-?)\s+"
    r"(?P<new_bal>[+\-$]*[\d,]+\.\d{2}-?)\s*$"
)

_INTCALC_TOTAL_RE = re.compile(
    r"^\s*TOTAL\s+INTEREST\s+ACCRUED:\s*"
    r"(?P<total>[+\-$]*[\d,]+\.\d{2}-?)\s+"
    r"ACCOUNTS\s+PROCESSED:\s*(?P<count>[\d,]+)\s*$"
)

# COBOL blanks the '%' FILLER (MOVE SPACES TO WS-RPT-DETAIL), so a '%' after the rate is not a difference.
_RATE_PERCENT_RE = re.compile(r"(?<=\d)%(?=\s)")

_DRIVER_LINE_RE = re.compile(r"^(RESULT|ERROR_CODE|ERROR_MESSAGE|AS_OF_DATE)=(.*)$")
_PIC_DEC_SCALE_RE = re.compile(r"V9(?:\((\d+)\)|([9]+))?", re.IGNORECASE)


def _pic_decimal_scale(pic: str) -> int | None:
    match = _PIC_DEC_SCALE_RE.search(pic)
    if not match:
        if "9" in pic.upper() and "V" not in pic.upper() and "X" not in pic.upper():
            return 0
        return None
    if match.group(1):
        return int(match.group(1))
    if match.group(2):
        return 1 + len(match.group(2))
    return 1


def _parse_date_token(value: str) -> datetime | None:
    cleaned = value.strip()
    for pattern, fmt in _DATE_PATTERNS:
        if pattern.match(cleaned):
            try:
                return datetime.strptime(cleaned, fmt)
            except ValueError:
                return None
    return None


def parse_decimal_token(value: str) -> Decimal | None:
    """Parse plain or COBOL-edited currency/percentage tokens into Decimal (never float)."""
    cleaned = value.strip()
    if not cleaned:
        return None

    trailing_neg = cleaned.endswith("-") and len(cleaned) > 1
    if trailing_neg:
        cleaned = cleaned[:-1].strip()

    if cleaned.endswith("%"):
        cleaned = cleaned[:-1].strip()

    cleaned = cleaned.replace("$", "").replace(",", "")
    if trailing_neg and not cleaned.startswith("-"):
        cleaned = f"-{cleaned}"

    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", cleaned):
        return None
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    return dec if dec.is_finite() else None


def _normalize_whitespace(text: str, mode: WhitespaceMode) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if mode == "strict":
        return normalized
    if mode == "trailing":
        return "\n".join(line.rstrip() for line in normalized.split("\n")).rstrip("\n")
    return normalized.strip()


def _normalize_field_value(text: str, mode: WhitespaceMode) -> str:
    if mode == "strict":
        return text
    if mode == "trailing":
        return text.rstrip()
    return text.strip()


def _is_explicit_alphanumeric_pic(pic: str) -> bool:
    upper = pic.strip().upper()
    if not upper or upper == "X":
        return False
    return upper.startswith(("X", "A")) and "9" not in upper


def classify_diff(
    legacy_val: str,
    candidate_val: str,
    *,
    pic: str = "X",
    field_name: str = "",
) -> DiffKind:
    """Classify a field mismatch into C3 DiffKind using exact Decimal and date semantics."""
    if legacy_val != candidate_val and legacy_val.strip() == candidate_val.strip():
        return DiffKind.WHITESPACE

    leg_clean = legacy_val.strip()
    cand_clean = candidate_val.strip()

    # Check date formats before generic numeric parsing so YYYYMMDD classifies as DATE.
    if _parse_date_token(leg_clean) is not None and _parse_date_token(cand_clean) is not None:
        return DiffKind.DATE
    if "DATE" in field_name.upper() and re.fullmatch(r"[\d/-]{6,10}", leg_clean) and re.fullmatch(r"[\d/-]{6,10}", cand_clean):
        return DiffKind.DATE

    if _is_explicit_alphanumeric_pic(pic):
        return DiffKind.OTHER

    d_leg = parse_decimal_token(leg_clean)
    d_cand = parse_decimal_token(cand_clean)
    if d_leg is not None and d_cand is not None:
        if (d_leg < 0) != (d_cand < 0):
            return DiffKind.SIGN

        diff = abs(d_leg - d_cand)
        if diff == 0:
            return DiffKind.OTHER

        pic_scale = _pic_decimal_scale(pic)
        exp_leg = -d_leg.as_tuple().exponent if isinstance(d_leg.as_tuple().exponent, int) and d_leg.as_tuple().exponent < 0 else 0
        exp_cand = -d_cand.as_tuple().exponent if isinstance(d_cand.as_tuple().exponent, int) and d_cand.as_tuple().exponent < 0 else 0
        scale = pic_scale if pic_scale is not None else max(exp_leg, exp_cand)
        ulp = Decimal(10) ** (-scale) if scale > 0 else Decimal(1)

        if diff <= ulp:
            return DiffKind.ROUNDING
        return DiffKind.TRUNCATION

    return DiffKind.OTHER


def _resolve_pic(
    field_name: str,
    *,
    pic_map: Mapping[str, str] | None = None,
    copybook: ParsedCopybook | None = None,
    default_pic: str = "X",
) -> str:
    upper = field_name.strip().upper()
    if pic_map:
        for k, v in pic_map.items():
            if k.strip().upper() == upper:
                return v
    if copybook is not None:
        cb_field = copybook.get_field(upper)
        if cb_field is not None and cb_field.pic is not None:
            return cb_field.pic.raw
    if upper in VALENGN_LINKAGE_PICS:
        return VALENGN_LINKAGE_PICS[upper]
    if upper in INTEREST_RPT_FIELD_PICS:
        return INTEREST_RPT_FIELD_PICS[upper]
    return default_pic


def _parse_linkage_payload(payload: Mapping[str, Any] | str) -> dict[str, str]:
    """Parse linkage payload from dict, JSON string, or VALENGN_DRIVER stdout lines."""
    if isinstance(payload, Mapping):
        return {str(k): str(v) for k, v in payload.items()}

    stripped = payload.strip()
    if stripped.startswith("{"):
        try:
            loaded = json.loads(stripped)
            if isinstance(loaded, dict):
                return {str(k): str(v) for k, v in loaded.items()}
        except json.JSONDecodeError:
            pass

    parsed: dict[str, str] = {}
    driver_map = {
        "RESULT": "LS-RESULT-CODE",
        "ERROR_CODE": "LS-ERROR-CODE",
        "ERROR_MESSAGE": "LS-ERROR-MESSAGE",
    }
    for line in payload.splitlines():
        match = _DRIVER_LINE_RE.match(line)
        if match:
            raw_key, raw_val = match.group(1), match.group(2)
            mapped_key = driver_map.get(raw_key)
            if mapped_key:
                parsed[mapped_key] = raw_val
    return parsed


def compare_linkage(
    *,
    case_id: str,
    legacy: Mapping[str, Any] | str,
    candidate: Mapping[str, Any] | str,
    fields: Sequence[str] | None = None,
    pic_map: Mapping[str, str] | None = None,
    copybook: ParsedCopybook | None = None,
    whitespace_mode: WhitespaceMode = "trailing",
    legacy_sources: Mapping[str, SourceLocation] | None = None,
    candidate_sources: Mapping[str, SourceLocation] | None = None,
) -> ParityResult:
    """Compare COBOL and candidate Java linkage fields and return a C3 ParityResult."""
    leg_dict = _parse_linkage_payload(legacy)
    cand_dict = _parse_linkage_payload(candidate)

    ordered_fields = (
        list(fields)
        if fields is not None
        else sorted(set(leg_dict) | set(cand_dict))
    )

    diffs: list[FieldDiff] = []
    for field_name in ordered_fields:
        raw_leg = leg_dict.get(field_name, "")
        raw_cand = cand_dict.get(field_name, "")
        norm_leg = _normalize_field_value(raw_leg, whitespace_mode)
        norm_cand = _normalize_field_value(raw_cand, whitespace_mode)

        if norm_leg == norm_cand:
            continue

        pic = _resolve_pic(field_name, pic_map=pic_map, copybook=copybook, default_pic="X")
        diffs.append(
            FieldDiff(
                record=1,
                field=field_name,
                pic=pic,
                legacy=norm_leg if whitespace_mode != "strict" else raw_leg,
                candidate=norm_cand if whitespace_mode != "strict" else raw_cand,
                kind=classify_diff(
                    raw_leg if whitespace_mode == "strict" else norm_leg,
                    raw_cand if whitespace_mode == "strict" else norm_cand,
                    pic=pic,
                    field_name=field_name,
                ),
                legacy_source=legacy_sources.get(field_name) if legacy_sources else None,
                candidate_source=candidate_sources.get(field_name) if candidate_sources else None,
            )
        )

    verdict = ParityVerdict.MATCH if not diffs else ParityVerdict.MISMATCH
    return ParityResult(
        case_id=case_id,
        channel=OutputChannel.LINKAGE,
        verdict=verdict,
        diffs=diffs,
    )


def _compare_line_pair(
    *,
    record_num: int,
    leg_line: str,
    cand_line: str,
    pic_map: Mapping[str, str] | None,
    copybook: ParsedCopybook | None,
    whitespace_mode: WhitespaceMode,
    default_field: str,
    legacy_source: SourceLocation | None = None,
    candidate_source: SourceLocation | None = None,
) -> list[FieldDiff]:
    norm_leg = _normalize_field_value(leg_line, whitespace_mode)
    norm_cand = _normalize_field_value(cand_line, whitespace_mode)
    if norm_leg == norm_cand:
        return []

    if norm_leg.strip() == norm_cand.strip():
        return [
            FieldDiff(
                record=record_num,
                field=default_field,
                pic="X",
                legacy=leg_line if whitespace_mode == "strict" else norm_leg,
                candidate=cand_line if whitespace_mode == "strict" else norm_cand,
                kind=DiffKind.WHITESPACE,
                legacy_source=legacy_source,
                candidate_source=candidate_source,
            )
        ]

    # Token-level comparison when both lines share the same structure so numeric diffs classify cleanly.
    leg_tokens = norm_leg.split()
    cand_tokens = norm_cand.split()
    if leg_tokens and len(leg_tokens) == len(cand_tokens) and len(leg_tokens) > 1:
        token_diffs: list[FieldDiff] = []
        for idx, (lt, ct) in enumerate(zip(leg_tokens, cand_tokens), start=1):
            if lt != ct:
                field_label = f"{default_field}[{idx}]"
                pic = _resolve_pic(field_label, pic_map=pic_map, copybook=copybook, default_pic="X")
                token_diffs.append(
                    FieldDiff(
                        record=record_num,
                        field=field_label,
                        pic=pic,
                        legacy=lt,
                        candidate=ct,
                        kind=classify_diff(lt, ct, pic=pic, field_name=field_label),
                        legacy_source=legacy_source,
                        candidate_source=candidate_source,
                    )
                )
        if token_diffs:
            return token_diffs

    pic = _resolve_pic(default_field, pic_map=pic_map, copybook=copybook, default_pic="X")
    return [
        FieldDiff(
            record=record_num,
            field=default_field,
            pic=pic,
            legacy=leg_line if whitespace_mode == "strict" else norm_leg,
            candidate=cand_line if whitespace_mode == "strict" else norm_cand,
            kind=classify_diff(
                leg_line if whitespace_mode == "strict" else norm_leg,
                cand_line if whitespace_mode == "strict" else norm_cand,
                pic=pic,
                field_name=default_field,
            ),
            legacy_source=legacy_source,
            candidate_source=candidate_source,
        )
    ]


def compare_stdout(
    *,
    case_id: str,
    legacy_text: str,
    candidate_text: str,
    pic_map: Mapping[str, str] | None = None,
    copybook: ParsedCopybook | None = None,
    whitespace_mode: WhitespaceMode = "trailing",
    legacy_source: SourceLocation | None = None,
    candidate_source: SourceLocation | None = None,
) -> ParityResult:
    """Compare COBOL and candidate Java stdout line-by-line under C3."""
    leg_norm = _normalize_whitespace(legacy_text, whitespace_mode)
    cand_norm = _normalize_whitespace(candidate_text, whitespace_mode)
    if leg_norm == cand_norm:
        return ParityResult(
            case_id=case_id,
            channel=OutputChannel.STDOUT,
            verdict=ParityVerdict.MATCH,
            diffs=[],
        )

    leg_lines = leg_norm.split("\n") if leg_norm else []
    cand_lines = cand_norm.split("\n") if cand_norm else []
    diffs: list[FieldDiff] = []

    for idx in range(max(len(leg_lines), len(cand_lines))):
        l_line = leg_lines[idx] if idx < len(leg_lines) else ""
        c_line = cand_lines[idx] if idx < len(cand_lines) else ""
        diffs.extend(
            _compare_line_pair(
                record_num=idx + 1,
                leg_line=l_line,
                cand_line=c_line,
                pic_map=pic_map,
                copybook=copybook,
                whitespace_mode=whitespace_mode,
                default_field="stdout_line",
                legacy_source=legacy_source,
                candidate_source=candidate_source,
            )
        )

    verdict = ParityVerdict.MATCH if not diffs else ParityVerdict.MISMATCH
    return ParityResult(
        case_id=case_id,
        channel=OutputChannel.STDOUT,
        verdict=verdict,
        diffs=diffs,
    )


def _parse_interest_rpt_line(line: str) -> tuple[str, dict[str, str]] | None:
    """Parse an INTCALC INTEREST.RPT detail or total line into named fields."""
    detail_match = _INTCALC_DETAIL_RE.match(line)
    if detail_match:
        return "detail", {
            "ACCT-NUMBER": detail_match.group("acct"),
            "ACCT-TYPE": detail_match.group("acct_type"),
            "BAL": detail_match.group("bal"),
            "RATE": f"{detail_match.group('rate')}%",
            "CONV": detail_match.group("conv"),
            "DAYS": detail_match.group("days"),
            "INT-AMT": detail_match.group("int_amt"),
            "NEW-BAL": detail_match.group("new_bal"),
        }

    total_match = _INTCALC_TOTAL_RE.match(line)
    if total_match:
        return "total", {
            "TOTAL-INT-ACCRUED": total_match.group("total"),
            "ACCOUNTS-PROCESSED": total_match.group("count"),
        }
    return None


def _compare_structured_fields(
    *,
    record_num: int,
    leg_fields: Mapping[str, str],
    cand_fields: Mapping[str, str],
    pic_map: Mapping[str, str] | None,
    copybook: ParsedCopybook | None,
    whitespace_mode: WhitespaceMode,
    legacy_sources: Mapping[str, SourceLocation] | None,
    candidate_sources: Mapping[str, SourceLocation] | None,
) -> list[FieldDiff]:
    diffs: list[FieldDiff] = []
    seen = set(leg_fields) | set(cand_fields)
    ordered = [k for k in leg_fields if k in seen] + [k for k in cand_fields if k not in leg_fields]
    for field_name in ordered:
        raw_leg = str(leg_fields.get(field_name, ""))
        raw_cand = str(cand_fields.get(field_name, ""))
        norm_leg = _normalize_field_value(raw_leg, whitespace_mode)
        norm_cand = _normalize_field_value(raw_cand, whitespace_mode)
        if norm_leg == norm_cand:
            continue
        pic = _resolve_pic(field_name, pic_map=pic_map, copybook=copybook, default_pic="X")
        diffs.append(
            FieldDiff(
                record=record_num,
                field=field_name,
                pic=pic,
                legacy=raw_leg if whitespace_mode == "strict" else norm_leg,
                candidate=raw_cand if whitespace_mode == "strict" else norm_cand,
                kind=classify_diff(
                    raw_leg if whitespace_mode == "strict" else norm_leg,
                    raw_cand if whitespace_mode == "strict" else norm_cand,
                    pic=pic,
                    field_name=field_name,
                ),
                legacy_source=legacy_sources.get(field_name) if legacy_sources else None,
                candidate_source=candidate_sources.get(field_name) if candidate_sources else None,
            )
        )
    return diffs


def compare_interest_rpt(
    *,
    case_id: str,
    legacy: str | Sequence[Mapping[str, Any]],
    candidate: str | Sequence[Mapping[str, Any]],
    pic_map: Mapping[str, str] | None = None,
    copybook: ParsedCopybook | None = None,
    whitespace_mode: WhitespaceMode = "trailing",
    legacy_sources: Mapping[str, SourceLocation] | None = None,
    candidate_sources: Mapping[str, SourceLocation] | None = None,
) -> ParityResult:
    """Compare legacy COBOL vs Java INTEREST.RPT outputs with copybook & rounding awareness."""
    if not isinstance(legacy, str) or not isinstance(candidate, str):
        if isinstance(legacy, str) or isinstance(candidate, str):
            raise TypeError("Both legacy and candidate must be strings or structured record sequences.")
        return compare_records(
            case_id=case_id,
            channel=OutputChannel.INTEREST_RPT,
            legacy_records=legacy,
            candidate_records=candidate,
            pic_map=pic_map,
            copybook=copybook,
            whitespace_mode=whitespace_mode,
            legacy_sources=legacy_sources,
            candidate_sources=candidate_sources,
        )

    leg_norm = _normalize_whitespace(legacy, whitespace_mode)
    cand_norm = _normalize_whitespace(candidate, whitespace_mode)
    if leg_norm == cand_norm:
        return ParityResult(
            case_id=case_id,
            channel=OutputChannel.INTEREST_RPT,
            verdict=ParityVerdict.MATCH,
            diffs=[],
        )

    leg_lines = leg_norm.split("\n") if leg_norm else []
    cand_lines = cand_norm.split("\n") if cand_norm else []
    diffs: list[FieldDiff] = []

    detail_record_idx = 0
    for idx in range(max(len(leg_lines), len(cand_lines))):
        l_line = leg_lines[idx] if idx < len(leg_lines) else ""
        c_line = cand_lines[idx] if idx < len(cand_lines) else ""
        if _normalize_field_value(l_line, whitespace_mode) == _normalize_field_value(c_line, whitespace_mode):
            if _INTCALC_DETAIL_RE.match(l_line):
                detail_record_idx += 1
            continue

        parsed_leg = _parse_interest_rpt_line(l_line)
        parsed_cand = _parse_interest_rpt_line(c_line)
        if parsed_leg and parsed_cand and parsed_leg[0] == parsed_cand[0]:
            if parsed_leg[0] == "detail":
                detail_record_idx += 1
                rec_num = detail_record_idx
            else:
                rec_num = max(detail_record_idx, 1)
            diffs.extend(
                _compare_structured_fields(
                    record_num=rec_num,
                    leg_fields=parsed_leg[1],
                    cand_fields=parsed_cand[1],
                    pic_map=pic_map,
                    copybook=copybook,
                    whitespace_mode=whitespace_mode,
                    legacy_sources=legacy_sources,
                    candidate_sources=candidate_sources,
                )
            )
            continue

        diffs.extend(
            _compare_line_pair(
                record_num=idx + 1,
                leg_line=_RATE_PERCENT_RE.sub("", l_line),
                cand_line=_RATE_PERCENT_RE.sub("", c_line),
                pic_map=pic_map,
                copybook=copybook,
                whitespace_mode=whitespace_mode,
                default_field="INT-AMT",
                legacy_source=legacy_sources.get("INT-AMT") if legacy_sources else None,
                candidate_source=candidate_sources.get("INT-AMT") if candidate_sources else None,
            )
        )

    verdict = ParityVerdict.MATCH if not diffs else ParityVerdict.MISMATCH
    return ParityResult(
        case_id=case_id,
        channel=OutputChannel.INTEREST_RPT,
        verdict=verdict,
        diffs=diffs,
    )


def compare_records(
    *,
    case_id: str,
    channel: OutputChannel,
    legacy_records: Sequence[Mapping[str, Any]],
    candidate_records: Sequence[Mapping[str, Any]],
    pic_map: Mapping[str, str] | None = None,
    copybook: ParsedCopybook | None = None,
    whitespace_mode: WhitespaceMode = "trailing",
    legacy_sources: Mapping[str, SourceLocation] | None = None,
    candidate_sources: Mapping[str, SourceLocation] | None = None,
) -> ParityResult:
    """Compare structured record sequences field-by-field into a C3 ParityResult."""
    diffs: list[FieldDiff] = []
    for idx in range(max(len(legacy_records), len(candidate_records))):
        l_rec = {str(k): str(v) for k, v in legacy_records[idx].items()} if idx < len(legacy_records) else {}
        c_rec = {str(k): str(v) for k, v in candidate_records[idx].items()} if idx < len(candidate_records) else {}
        diffs.extend(
            _compare_structured_fields(
                record_num=idx + 1,
                leg_fields=l_rec,
                cand_fields=c_rec,
                pic_map=pic_map,
                copybook=copybook,
                whitespace_mode=whitespace_mode,
                legacy_sources=legacy_sources,
                candidate_sources=candidate_sources,
            )
        )

    verdict = ParityVerdict.MATCH if not diffs else ParityVerdict.MISMATCH
    return ParityResult(
        case_id=case_id,
        channel=channel,
        verdict=verdict,
        diffs=diffs,
    )


def compare_outputs(
    *,
    case_id: str,
    channel: OutputChannel,
    legacy: str | Mapping[str, Any] | Sequence[Mapping[str, Any]],
    candidate: str | Mapping[str, Any] | Sequence[Mapping[str, Any]],
    pic_map: Mapping[str, str] | None = None,
    copybook: ParsedCopybook | None = None,
    whitespace_mode: WhitespaceMode = "trailing",
    legacy_sources: Mapping[str, SourceLocation] | None = None,
    candidate_sources: Mapping[str, SourceLocation] | None = None,
) -> ParityResult:
    """Dispatch C3 semantic comparison for linkage, stdout, or INTEREST.RPT."""
    if channel == OutputChannel.LINKAGE:
        if isinstance(legacy, (list, tuple)) or isinstance(candidate, (list, tuple)):
            raise TypeError("Linkage comparison expects mapping or string payloads.")
        return compare_linkage(
            case_id=case_id,
            legacy=legacy,
            candidate=candidate,
            pic_map=pic_map,
            copybook=copybook,
            whitespace_mode=whitespace_mode,
            legacy_sources=legacy_sources,
            candidate_sources=candidate_sources,
        )

    if channel == OutputChannel.INTEREST_RPT:
        if isinstance(legacy, Mapping) and isinstance(candidate, Mapping):
            return compare_records(
                case_id=case_id,
                channel=channel,
                legacy_records=[legacy],
                candidate_records=[candidate],
                pic_map=pic_map,
                copybook=copybook,
                whitespace_mode=whitespace_mode,
                legacy_sources=legacy_sources,
                candidate_sources=candidate_sources,
            )
        if isinstance(legacy, (str, list, tuple)) and isinstance(candidate, (str, list, tuple)):
            return compare_interest_rpt(
                case_id=case_id,
                legacy=legacy,
                candidate=candidate,
                pic_map=pic_map,
                copybook=copybook,
                whitespace_mode=whitespace_mode,
                legacy_sources=legacy_sources,
                candidate_sources=candidate_sources,
            )
        raise TypeError("INTEREST.RPT comparison requires matching string or record sequence types.")

    if channel == OutputChannel.STDOUT:
        return compare_stdout(
            case_id=case_id,
            legacy_text=legacy if isinstance(legacy, str) else json.dumps(legacy, sort_keys=True),
            candidate_text=candidate if isinstance(candidate, str) else json.dumps(candidate, sort_keys=True),
            pic_map=pic_map,
            copybook=copybook,
            whitespace_mode=whitespace_mode,
            legacy_source=next(iter(legacy_sources.values()), None) if legacy_sources else None,
            candidate_source=next(iter(candidate_sources.values()), None) if candidate_sources else None,
        )

    raise ValueError(f"Unsupported C3 OutputChannel: {channel!r}")
