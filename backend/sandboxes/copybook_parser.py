"""COBOL copybook parser supporting PIC, signs (S), implied decimals (V), COMP-3, and record layouts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Literal

from backend.core.contracts import SourceLocation

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"

SUPPORTED_COPYBOOKS = (
    "ACCTREC.cpy",
    "TXNREC.cpy",
    "DATEUTIL.cpy",
    "ERRCODES.cpy",
)

UsageKind = Literal["DISPLAY", "COMP-3", "COMP"]
PicCategory = Literal["alphanumeric", "numeric"]

_PIC_TOKEN_RE = re.compile(r"([A-Za-z9])(?:\((\d+)\))?")
_LEVEL_RE = re.compile(r"^(\d{1,2})\s+([A-Z0-9_-]+)(.*)$", re.IGNORECASE)
_PIC_CLAUSE_RE = re.compile(r"\bPIC(?:TURE)?\s+(?:IS\s+)?([^\s.]+)", re.IGNORECASE)
_REDEFINES_RE = re.compile(r"\bREDEFINES\s+([A-Z0-9_-]+)", re.IGNORECASE)
_OCCURS_RE = re.compile(r"\bOCCURS\s+(\d+)(?:\s+TO\s+(\d+))?\s+TIMES\b", re.IGNORECASE)
_VALUE_CLAUSE_RE = re.compile(r"\bVALUES?\s+(?:ARE\s+|IS\s+)?(.+)$", re.IGNORECASE)
_QUOTED_LIT_RE = re.compile(r'"([^"]*)"|\'([^\']*)\'')


class CopybookParseError(ValueError):
    """Raised when a COBOL copybook declaration or PIC clause is invalid."""


@dataclass(frozen=True)
class PicSpec:
    """Parsed COBOL PICTURE clause with storage and scaling metadata."""

    raw: str
    category: PicCategory
    signed: bool
    integer_digits: int
    decimal_digits: int
    total_digits: int
    usage: UsageKind
    byte_length: int


@dataclass(frozen=True)
class ConditionValue:
    """COBOL 88-level condition name and allowed literal values."""

    name: str
    values: tuple[str, ...]
    source: SourceLocation


@dataclass
class CopybookField:
    """Parsed COBOL data item (group or elementary) with byte offset and PIC metadata."""

    level: int
    name: str
    pic: PicSpec | None
    usage: UsageKind
    occurs: int
    redefines: str | None
    value: str | None
    offset: int
    byte_length: int
    source: SourceLocation
    conditions: list[ConditionValue] = field(default_factory=list)
    children: list[CopybookField] = field(default_factory=list)

    @property
    def is_group(self) -> bool:
        return self.pic is None

    @property
    def unit_byte_length(self) -> int:
        if self.occurs <= 1:
            return self.byte_length
        return self.byte_length // self.occurs


@dataclass(frozen=True)
class ParsedCopybook:
    """Parsed copybook containing 01-level records and flat name index."""

    file: str
    records: list[CopybookField]
    fields_by_name: dict[str, CopybookField]
    total_bytes: int

    def get_field(self, name: str) -> CopybookField | None:
        return self.fields_by_name.get(name.strip().upper())


def _normalize_usage(raw_usage: str | None) -> UsageKind:
    if not raw_usage:
        return "DISPLAY"
    upper = raw_usage.strip().upper()
    if upper in ("COMP-3", "COMPUTATIONAL-3", "PACKED-DECIMAL"):
        return "COMP-3"
    if upper in ("COMP", "COMPUTATIONAL", "COMP-4", "COMPUTATIONAL-4", "COMP-5", "BINARY"):
        return "COMP"
    if upper == "DISPLAY":
        return "DISPLAY"
    raise CopybookParseError(f"Unsupported COBOL USAGE: {raw_usage!r}")


def _compute_byte_length(
    *,
    category: PicCategory,
    total_digits: int,
    usage: UsageKind,
) -> int:
    if category == "alphanumeric":
        return total_digits
    if usage == "COMP-3":
        # Packed decimal: 2 digits per byte + 1 sign nibble -> ceil((digits + 1) / 2).
        return (total_digits + 2) // 2
    if usage == "COMP":
        if total_digits <= 4:
            return 2
        if total_digits <= 9:
            return 4
        return 8
    return total_digits


def parse_pic(pic_str: str, usage: str = "DISPLAY") -> PicSpec:
    """Parse a COBOL PIC string such as S9(13)V99, S9(3)V9(6), 9(8), or X(16)."""
    raw = pic_str.strip().upper()
    if not raw:
        raise CopybookParseError("Empty PIC clause.")

    normalized_usage = _normalize_usage(usage)
    tokens = _PIC_TOKEN_RE.findall(raw)
    if not tokens:
        raise CopybookParseError(f"Invalid PIC clause: {pic_str!r}")

    rebuilt = "".join(
        f"{ch}({cnt})" if cnt else ch
        for ch, cnt in tokens
    )
    if rebuilt != raw:
        raise CopybookParseError(f"Unsupported tokens in PIC clause: {pic_str!r}")

    signed = False
    seen_v = False
    is_alpha = False
    is_numeric = False
    integer_digits = 0
    decimal_digits = 0
    alpha_len = 0

    for idx, (symbol, count_str) in enumerate(tokens):
        count = int(count_str) if count_str else 1
        if count <= 0:
            raise CopybookParseError(f"PIC repeat count must be positive in {pic_str!r}")

        if symbol == "S":
            if idx != 0 or count != 1:
                raise CopybookParseError(f"Invalid sign 'S' placement in PIC {pic_str!r}")
            signed = True
        elif symbol == "V":
            if seen_v or is_alpha:
                raise CopybookParseError(f"Invalid implied decimal 'V' in PIC {pic_str!r}")
            seen_v = True
            is_numeric = True
        elif symbol == "9":
            if is_alpha:
                raise CopybookParseError(f"Mixed alphanumeric/numeric PIC not supported: {pic_str!r}")
            is_numeric = True
            if seen_v:
                decimal_digits += count
            else:
                integer_digits += count
        elif symbol in ("X", "A"):
            if is_numeric or signed or seen_v:
                raise CopybookParseError(f"Mixed alphanumeric/numeric PIC not supported: {pic_str!r}")
            is_alpha = True
            alpha_len += count
        else:
            raise CopybookParseError(f"Unsupported PIC symbol {symbol!r} in {pic_str!r}")

    if is_alpha:
        if normalized_usage != "DISPLAY":
            raise CopybookParseError(f"Alphanumeric PIC {pic_str!r} cannot use {normalized_usage}")
        return PicSpec(
            raw=raw,
            category="alphanumeric",
            signed=False,
            integer_digits=0,
            decimal_digits=0,
            total_digits=alpha_len,
            usage=normalized_usage,
            byte_length=alpha_len,
        )

    total_digits = integer_digits + decimal_digits
    if total_digits <= 0:
        raise CopybookParseError(f"Numeric PIC must declare at least one digit: {pic_str!r}")

    byte_length = _compute_byte_length(
        category="numeric",
        total_digits=total_digits,
        usage=normalized_usage,
    )
    return PicSpec(
        raw=raw,
        category="numeric",
        signed=signed,
        integer_digits=integer_digits,
        decimal_digits=decimal_digits,
        total_digits=total_digits,
        usage=normalized_usage,
        byte_length=byte_length,
    )


def _strip_cobol_line_area(raw_line: str) -> tuple[str, bool]:
    """Return (code_slice, is_comment) for standard fixed-format COBOL copybook lines."""
    if not raw_line.strip():
        return "", True
    stripped = raw_line.lstrip()
    if stripped.startswith("*>"):
        return "", True
    if len(raw_line) >= 7 and raw_line[6] in ("*", "/"):
        return "", True
    if stripped.startswith("*"):
        return "", True
    # Strip sequence area (cols 1-6) if spaces/digits and optional cols 73-80.
    content = raw_line[6:72] if len(raw_line) > 6 else raw_line
    if len(raw_line) >= 7 and raw_line[6] == "-":
        # Continuation line: skip column 7 indicator.
        content = raw_line[7:72]
    elif len(raw_line) >= 7:
        content = raw_line[7:72] if raw_line[6] == " " else raw_line[6:72]
    return content.rstrip(), False


def _find_terminating_period(text: str) -> int | None:
    """Return index of sentence-ending '.' outside quotes and decimal literals, or None."""
    in_quote: str | None = None
    for idx, ch in enumerate(text):
        if in_quote is not None:
            if ch == in_quote:
                in_quote = None
            continue
        if ch in ('"', "'"):
            in_quote = ch
            continue
        if ch == ".":
            prev_is_digit = idx > 0 and text[idx - 1].isdigit()
            next_is_digit = idx + 1 < len(text) and text[idx + 1].isdigit()
            if prev_is_digit and next_is_digit:
                continue
            if idx + 1 == len(text) or text[idx + 1].isspace():
                return idx
    return None


def _tokenize_statements(text: str) -> list[tuple[int, str]]:
    """Collect logical COBOL data-division statements with their 1-based starting line."""
    statements: list[tuple[int, str]] = []
    buffer: list[str] = []
    start_line: int | None = None

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        code, is_comment = _strip_cobol_line_area(raw_line)
        if is_comment or not code.strip():
            continue

        if start_line is None:
            start_line = line_no
        buffer.append(code.strip())
        combined = " ".join(buffer)

        while True:
            period_idx = _find_terminating_period(combined)
            if period_idx is None:
                break
            stmt = combined[:period_idx].strip()
            if stmt:
                statements.append((start_line, stmt))
            remainder = combined[period_idx + 1 :].strip()
            if remainder:
                combined = remainder
                buffer = [remainder]
                start_line = line_no
            else:
                buffer = []
                start_line = None
                break

    if buffer:
        leftover = " ".join(buffer).strip()
        if leftover and start_line is not None:
            statements.append((start_line, leftover))

    return statements


def _extract_value_literals(clause: str) -> list[str]:
    """Extract string or unquoted literal values from a COBOL VALUE clause."""
    values: list[str] = []
    pos = 0
    for match in _QUOTED_LIT_RE.finditer(clause):
        prefix = clause[pos : match.start()].strip()
        if prefix:
            for tok in prefix.split():
                if tok.upper() not in ("ALL", "THROUGH", "THRU"):
                    values.append(tok)
        lit = match.group(1) if match.group(1) is not None else match.group(2)
        values.append(lit)
        pos = match.end()

    tail = clause[pos:].strip()
    if tail:
        for tok in tail.split():
            if tok.upper() not in ("ALL", "THROUGH", "THRU"):
                values.append(tok)
    return values


def _extract_usage(rest: str) -> UsageKind:
    match = re.search(
        r"\b(?:USAGE\s+(?:IS\s+)?)?(COMP-3|COMPUTATIONAL-3|PACKED-DECIMAL|COMP-4|COMPUTATIONAL-4|COMP-5|COMPUTATIONAL|COMP|BINARY|DISPLAY)\b",
        rest,
        re.IGNORECASE,
    )
    if not match:
        return "DISPLAY"
    return _normalize_usage(match.group(1))


def _compute_layout(records: list[CopybookField], fields_by_name: dict[str, CopybookField]) -> int:
    """Compute byte offsets and lengths recursively, accounting for REDEFINES and OCCURS."""

    def layout_node(node: CopybookField, current_offset: int) -> int:
        if node.redefines:
            target = fields_by_name.get(node.redefines)
            if target is None:
                raise CopybookParseError(
                    f"Field {node.name} REDEFINES unknown field {node.redefines}"
                )
            start_offset = target.offset
        else:
            start_offset = current_offset

        node.offset = start_offset

        if node.children:
            cursor = start_offset
            max_end = start_offset
            for child in node.children:
                child_end = layout_node(child, cursor)
                if not child.redefines:
                    cursor = child_end
                if child_end > max_end:
                    max_end = child_end
            unit_len = max_end - start_offset
            node.byte_length = unit_len * node.occurs
        elif node.pic is not None:
            node.byte_length = node.pic.byte_length * node.occurs
        else:
            node.byte_length = 0

        if node.redefines:
            return current_offset
        return start_offset + node.byte_length

    total_max = 0
    for rec in records:
        end_pos = layout_node(rec, 0)
        if end_pos > total_max:
            total_max = end_pos
    return total_max


def parse_copybook(source: Path | str, filename: str | None = None) -> ParsedCopybook:
    """Parse a COBOL copybook file or source string into structured records and fields."""
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8")
        file_label = filename or source.name
    else:
        text = source
        file_label = filename or "<copybook>"

    statements = _tokenize_statements(text)
    records: list[CopybookField] = []
    fields_by_name: dict[str, CopybookField] = {}
    stack: list[CopybookField] = []
    last_data_item: CopybookField | None = None

    for line_no, stmt in statements:
        match = _LEVEL_RE.match(stmt)
        if not match:
            continue

        level = int(match.group(1))
        name = match.group(2).upper()
        rest = match.group(3).strip()
        loc = SourceLocation(file=file_label, line=line_no)

        if level == 88:
            if last_data_item is None:
                raise CopybookParseError(f"{file_label}:{line_no}: 88-level {name} has no parent field")
            val_match = _VALUE_CLAUSE_RE.search(rest)
            vals = tuple(_extract_value_literals(val_match.group(1))) if val_match else ()
            last_data_item.conditions.append(
                ConditionValue(name=name, values=vals, source=loc)
            )
            continue

        redefines_match = _REDEFINES_RE.search(rest)
        redefines = redefines_match.group(1).upper() if redefines_match else None

        occurs = 1
        occurs_match = _OCCURS_RE.search(rest)
        if occurs_match:
            occurs = int(occurs_match.group(2) or occurs_match.group(1))

        usage = _extract_usage(rest)
        pic_match = _PIC_CLAUSE_RE.search(rest)
        pic = parse_pic(pic_match.group(1), usage=usage) if pic_match else None

        value_str: str | None = None
        val_match = _VALUE_CLAUSE_RE.search(rest)
        if val_match:
            # Strip trailing OCCURS/USAGE clauses if VALUE appeared before them.
            raw_val_clause = re.split(
                r"\b(?:OCCURS|USAGE|COMP-3|COMP|BINARY|DISPLAY)\b",
                val_match.group(1),
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip()
            lits = _extract_value_literals(raw_val_clause)
            value_str = lits[0] if lits else raw_val_clause

        node = CopybookField(
            level=level,
            name=name,
            pic=pic,
            usage=usage,
            occurs=occurs,
            redefines=redefines,
            value=value_str,
            offset=0,
            byte_length=0,
            source=loc,
        )

        while stack and stack[-1].level >= level:
            stack.pop()

        if not stack:
            records.append(node)
        else:
            stack[-1].children.append(node)

        stack.append(node)
        if name != "FILLER":
            fields_by_name[name] = node
        last_data_item = node

    total_bytes = _compute_layout(records, fields_by_name)
    return ParsedCopybook(
        file=file_label,
        records=records,
        fields_by_name=fields_by_name,
        total_bytes=total_bytes,
    )


def parse_copybook_file(path: Path) -> ParsedCopybook:
    """Read and parse a COBOL .cpy copybook file."""
    return parse_copybook(path, filename=path.name)


def load_standard_copybooks(samples_dir: Path | None = None) -> dict[str, ParsedCopybook]:
    """Load the four supported Phase 2 copybooks read-only from samples/."""
    base_dir = samples_dir or DEFAULT_SAMPLES_DIR
    loaded: dict[str, ParsedCopybook] = {}
    for name in SUPPORTED_COPYBOOKS:
        path = base_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing supported copybook: {path}")
        loaded[name] = parse_copybook_file(path)
    return loaded


def _coerce_decimal_exact(value: Decimal | str | int) -> Decimal:
    """Convert numeric input to Decimal while rejecting binary floats."""
    if isinstance(value, float):
        raise TypeError("Binary float values are forbidden for COBOL financial/numeric fields; use Decimal or str.")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"Non-finite Decimal value: {value}")
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Empty decimal string.")
        try:
            d = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal string: {value!r}") from exc
        if not d.is_finite():
            raise ValueError(f"Non-finite decimal string: {value!r}")
        return d
    raise TypeError(f"Unsupported value type {type(value).__name__}; expected Decimal, str, or int.")


def decode_comp3(raw: bytes, pic: PicSpec) -> Decimal:
    """Decode big-endian IBM/GnuCOBOL COMP-3 packed decimal bytes into an exact Decimal."""
    if pic.category != "numeric" or pic.usage != "COMP-3":
        raise ValueError(f"Expected numeric COMP-3 PIC, got {pic.raw} ({pic.usage})")
    if len(raw) != pic.byte_length:
        raise ValueError(
            f"COMP-3 byte length mismatch for PIC {pic.raw}: expected {pic.byte_length}, got {len(raw)}"
        )

    nibbles: list[int] = []
    for byte in raw:
        nibbles.append((byte >> 4) & 0x0F)
        nibbles.append(byte & 0x0F)

    sign_nibble = nibbles[-1]
    digit_nibbles = nibbles[:-1]

    for d in digit_nibbles:
        if d > 9:
            raise ValueError(f"Invalid BCD digit nibble 0x{d:X} in COMP-3 bytes {raw.hex()}")

    if sign_nibble in (0xC, 0xF, 0xA, 0xE):
        negative = False
    elif sign_nibble in (0xD, 0xB):
        negative = True
    else:
        raise ValueError(f"Invalid COMP-3 sign nibble 0x{sign_nibble:X} in {raw.hex()}")

    if negative and not pic.signed:
        raise ValueError(f"Negative sign nibble 0x{sign_nibble:X} for unsigned PIC {pic.raw}")

    digits_str = "".join(str(d) for d in digit_nibbles[-pic.total_digits :])
    if pic.decimal_digits > 0:
        int_part = digits_str[: pic.integer_digits] or "0"
        dec_part = digits_str[pic.integer_digits :]
        dec_str = f"{int_part}.{dec_part}"
    else:
        dec_str = digits_str

    result = Decimal(dec_str)
    if negative and result != Decimal(0):
        result = -result
    elif negative and result == Decimal(0):
        result = Decimal(0).quantize(result)
    return result


def encode_comp3(value: Decimal | str | int, pic: PicSpec) -> bytes:
    """Encode Decimal/str/int into COMP-3 packed decimal bytes (never accepts float)."""
    if pic.category != "numeric" or pic.usage != "COMP-3":
        raise ValueError(f"Expected numeric COMP-3 PIC, got {pic.raw} ({pic.usage})")

    dec = _coerce_decimal_exact(value)
    if dec < 0 and not pic.signed:
        raise ValueError(f"Negative value {dec} cannot be encoded into unsigned PIC {pic.raw}")

    quant = Decimal(10) ** (-pic.decimal_digits) if pic.decimal_digits > 0 else Decimal(1)
    scaled_dec = dec.quantize(quant, rounding=ROUND_HALF_UP)
    negative = scaled_dec < 0
    abs_dec = abs(scaled_dec)

    digits_only = f"{abs_dec:.{pic.decimal_digits}f}".replace(".", "")
    if len(digits_only) > pic.total_digits:
        raise ValueError(
            f"Value {value} exceeds capacity of PIC {pic.raw} ({pic.total_digits} digits)"
        )

    padded_digits = digits_only.zfill(pic.byte_length * 2 - 1)
    sign_nibble = 0xD if negative else (0xC if pic.signed else 0xF)
    all_nibbles = [int(ch) for ch in padded_digits] + [sign_nibble]

    out = bytearray()
    for idx in range(0, len(all_nibbles), 2):
        out.append((all_nibbles[idx] << 4) | all_nibbles[idx + 1])
    return bytes(out)


_OVERPUNCH_POS = {
    "{": "0",
    "A": "1",
    "B": "2",
    "C": "3",
    "D": "4",
    "E": "5",
    "F": "6",
    "G": "7",
    "H": "8",
    "I": "9",
}
_OVERPUNCH_NEG = {
    "}": "0",
    "J": "1",
    "K": "2",
    "L": "3",
    "M": "4",
    "N": "5",
    "O": "6",
    "P": "7",
    "Q": "8",
    "R": "9",
}


def decode_display_numeric(raw: bytes, pic: PicSpec) -> Decimal:
    """Decode DISPLAY numeric ASCII bytes (with optional trailing overpunch sign and implied V)."""
    if pic.category != "numeric" or pic.usage != "DISPLAY":
        raise ValueError(f"Expected DISPLAY numeric PIC, got {pic.raw} ({pic.usage})")
    text = raw.decode("ascii")
    if len(text) != pic.total_digits:
        raise ValueError(
            f"DISPLAY numeric length mismatch for PIC {pic.raw}: expected {pic.total_digits}, got {len(text)}"
        )

    negative = False
    last_ch = text[-1]
    if last_ch in _OVERPUNCH_POS:
        digits = text[:-1] + _OVERPUNCH_POS[last_ch]
    elif last_ch in _OVERPUNCH_NEG:
        if not pic.signed:
            raise ValueError(f"Negative overpunch sign in unsigned PIC {pic.raw}")
        digits = text[:-1] + _OVERPUNCH_NEG[last_ch]
        negative = True
    else:
        digits = text

    if not digits.isdigit():
        raise ValueError(f"Invalid DISPLAY numeric bytes {raw!r} for PIC {pic.raw}")

    if pic.decimal_digits > 0:
        int_part = digits[: pic.integer_digits] or "0"
        dec_part = digits[pic.integer_digits :]
        dec = Decimal(f"{int_part}.{dec_part}")
    else:
        dec = Decimal(digits)
    return -dec if (negative and dec != 0) else dec


def encode_display_numeric(value: Decimal | str | int, pic: PicSpec) -> bytes:
    """Encode Decimal/str/int into DISPLAY numeric bytes (trailing overpunch when negative)."""
    if pic.category != "numeric" or pic.usage != "DISPLAY":
        raise ValueError(f"Expected DISPLAY numeric PIC, got {pic.raw} ({pic.usage})")
    dec = _coerce_decimal_exact(value)
    if dec < 0 and not pic.signed:
        raise ValueError(f"Negative value {dec} cannot be encoded into unsigned PIC {pic.raw}")

    quant = Decimal(10) ** (-pic.decimal_digits) if pic.decimal_digits > 0 else Decimal(1)
    scaled = dec.quantize(quant, rounding=ROUND_HALF_UP)
    negative = scaled < 0
    digits = f"{abs(scaled):.{pic.decimal_digits}f}".replace(".", "")
    if len(digits) > pic.total_digits:
        raise ValueError(f"Value {value} exceeds capacity of PIC {pic.raw}")
    digits = digits.zfill(pic.total_digits)

    if negative:
        rev_neg = {v: k for k, v in _OVERPUNCH_NEG.items()}
        digits = digits[:-1] + rev_neg[digits[-1]]
    return digits.encode("ascii")


def decode_field_value(raw: bytes, field: CopybookField) -> str:
    """Decode raw field bytes to an exact string (decimal string for numeric/COMP-3)."""
    if field.pic is None:
        return raw.decode("ascii", errors="replace")

    pic = field.pic
    if pic.category == "alphanumeric":
        return raw.decode("ascii", errors="replace").rstrip(" ")

    if pic.usage == "COMP-3":
        dec = decode_comp3(raw, pic)
        return f"{dec:.{pic.decimal_digits}f}" if pic.decimal_digits > 0 else str(dec)

    if pic.usage == "COMP":
        val = int.from_bytes(raw, byteorder="big", signed=pic.signed)
        return str(val)

    dec = decode_display_numeric(raw, pic)
    return f"{dec:.{pic.decimal_digits}f}" if pic.decimal_digits > 0 else str(dec)


def decode_record(raw: bytes, record: CopybookField) -> dict[str, Any]:
    """Decode all non-redefining leaf fields of a 01-level COBOL record into decimal/text strings."""
    if len(raw) < record.byte_length:
        raise ValueError(
            f"Record buffer too short for {record.name}: expected >= {record.byte_length}, got {len(raw)}"
        )

    out: dict[str, Any] = {}

    def walk(node: CopybookField) -> None:
        if node.redefines:
            return
        if node.children:
            for child in node.children:
                walk(child)
            return
        if node.name == "FILLER" or node.pic is None:
            return
        if node.occurs == 1:
            chunk = raw[node.offset : node.offset + node.byte_length]
            out[node.name] = decode_field_value(chunk, node)
        else:
            unit = node.unit_byte_length
            items: list[str] = []
            for idx in range(node.occurs):
                start = node.offset + idx * unit
                items.append(decode_field_value(raw[start : start + unit], node))
            out[node.name] = items

    walk(record)
    return out
