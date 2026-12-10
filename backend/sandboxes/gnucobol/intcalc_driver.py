"""Thin COBOL loader harness generating indexed ACCTMAST.DAT from C2 case.json for INTCALC.cbl."""

from __future__ import annotations

import base64
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping

from backend.core.contracts import (
    SANDBOX_TIMEOUT_COMPILE_S,
    SANDBOX_TIMEOUT_RUN_S,
    CanonicalFixture,
    SandboxKind,
    SandboxRunRequest,
)
from backend.sandboxes.clock_pinning import validate_as_of_date
from backend.sandboxes.copybook_parser import (
    ParsedCopybook,
    PicSpec,
    encode_comp3,
    encode_display_numeric,
    load_standard_copybooks,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
SAMPLES_REL_INCLUDE = "samples/cobol-banking-masterclass"
DRIVER_FILENAME = "INTCALC_LOADER.cbl"
INPUT_FILENAME = "intcalc_accounts.txt"

VALID_ACCT_TYPES = frozenset({"CH", "SV", "MM", "CD", "LN", "MG", "CC"})
VALID_ACCT_STATUSES = frozenset({"A", "C", "F", "D"})
REQUIRED_ACCOUNT_FIELDS = (
    "ACCT-NUMBER",
    "ACCT-TYPE",
    "ACCT-STATUS",
    "ACCT-CURRENT-BAL",
    "ACCT-INTEREST-RATE",
)

INTCALC_LOADER_COBOL = """\
       IDENTIFICATION DIVISION.
       PROGRAM-ID.    INTCALCLDR.
       AUTHOR.        CODEVOUCH.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CASE-ACCOUNTS-FILE ASSIGN TO "intcalc_accounts.txt"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT ACCOUNT-FILE ASSIGN TO "ACCTMAST.DAT"
               ORGANIZATION IS INDEXED
               ACCESS MODE IS DYNAMIC
               RECORD KEY IS ACCT-NUMBER
               FILE STATUS IS WS-ACCT-STATUS.

       DATA DIVISION.
       FILE SECTION.
       FD  CASE-ACCOUNTS-FILE.
       01  CASE-ACCT-REC.
           05  IN-ACCT-NUMBER             PIC X(16).
           05  IN-ACCT-TYPE               PIC X(2).
           05  IN-ACCT-STATUS             PIC X(1).
           05  IN-ACCT-CURRENT-BAL        PIC S9(13)V99
                                          SIGN IS LEADING SEPARATE.
           05  IN-ACCT-INTEREST-RATE      PIC S9(3)V9(6)
                                          SIGN IS LEADING SEPARATE.
           05  IN-ACCT-ACCRUED-INT        PIC S9(13)V99
                                          SIGN IS LEADING SEPARATE.
           05  IN-ACCT-OPEN-DATE          PIC 9(8).
           05  IN-ACCT-LAST-STMT-DATE     PIC 9(8).

       FD  ACCOUNT-FILE.
       COPY ACCTREC.

       WORKING-STORAGE SECTION.
       01  WS-ACCT-STATUS                 PIC X(2) VALUE SPACES.
       01  WS-EOF                         PIC X(1) VALUE "N".

       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT CASE-ACCOUNTS-FILE
           OPEN OUTPUT ACCOUNT-FILE
           IF WS-ACCT-STATUS NOT = "00"
               DISPLAY "LOADER: OPEN OUTPUT ACCTMAST.DAT FAILED STATUS="
                       WS-ACCT-STATUS
               MOVE 1 TO RETURN-CODE
               STOP RUN
           END-IF

           PERFORM UNTIL WS-EOF = "Y"
               READ CASE-ACCOUNTS-FILE
                   AT END
                       MOVE "Y" TO WS-EOF
                   NOT AT END
                       PERFORM 1000-WRITE-ACCOUNT
               END-READ
           END-PERFORM

           CLOSE CASE-ACCOUNTS-FILE
           CLOSE ACCOUNT-FILE
           CALL "INTCALC"
           STOP RUN.

       1000-WRITE-ACCOUNT.
           INITIALIZE ACCOUNT-MASTER-RECORD
           MOVE IN-ACCT-NUMBER        TO ACCT-NUMBER
           MOVE IN-ACCT-TYPE          TO ACCT-TYPE
           MOVE IN-ACCT-STATUS        TO ACCT-STATUS
           MOVE IN-ACCT-CURRENT-BAL   TO ACCT-CURRENT-BAL
           MOVE IN-ACCT-INTEREST-RATE TO ACCT-INTEREST-RATE
           MOVE IN-ACCT-ACCRUED-INT   TO ACCT-ACCRUED-INT
           MOVE IN-ACCT-OPEN-DATE     TO ACCT-OPEN-DATE
           MOVE IN-ACCT-LAST-STMT-DATE TO ACCT-LAST-STMT-DATE
           WRITE ACCOUNT-MASTER-RECORD
               INVALID KEY
                   DISPLAY "LOADER: INVALID OR DUPLICATE KEY "
                           IN-ACCT-NUMBER
                   MOVE 1 TO RETURN-CODE
                   STOP RUN
           END-WRITE.
"""


def _b64_bytes(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64_text(text: str) -> str:
    return _b64_bytes(text.encode("utf-8"))


def _get_acctrec(samples_dir: Path = DEFAULT_SAMPLES_DIR, acctrec: ParsedCopybook | None = None) -> ParsedCopybook:
    if acctrec is not None:
        return acctrec
    return load_standard_copybooks(samples_dir)["ACCTREC.cpy"]


def _validate_decimal_for_pic(raw_val: Any, field_name: str, pic: PicSpec) -> Decimal:
    if isinstance(raw_val, float):
        raise TypeError(f"{field_name}: binary float is forbidden; use a decimal string.")
    if isinstance(raw_val, bool):
        raise ValueError(f"{field_name}: boolean is not a valid decimal value.")
    text = str(raw_val).strip() if not isinstance(raw_val, Decimal) else str(raw_val)
    if not text:
        raise ValueError(f"{field_name}: decimal string cannot be empty.")
    try:
        dec = raw_val if isinstance(raw_val, Decimal) else Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"{field_name}: Invalid decimal value {raw_val!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name}: non-finite decimal value {raw_val!r}")
    if dec < 0 and not pic.signed:
        raise ValueError(f"{field_name}: negative value {dec} not allowed for unsigned PIC {pic.raw}")

    tup = dec.as_tuple()
    exp = tup.exponent if isinstance(tup.exponent, int) else 0
    actual_scale = -exp if exp < 0 else 0
    if actual_scale > pic.decimal_digits:
        raise ValueError(
            f"{field_name}: decimal precision {actual_scale} exceeds PIC {pic.raw} scale ({pic.decimal_digits})"
        )

    abs_int_digits = len(str(int(abs(dec)))) if abs(dec) >= 1 else 0
    if abs_int_digits > pic.integer_digits:
        raise ValueError(
            f"{field_name}: integer magnitude {dec} exceeds PIC {pic.raw} ({pic.integer_digits} integer digits)"
        )
    return dec


def _validate_date_field(raw_val: Any, field_name: str, *, allow_zero: bool = True) -> str:
    text = str(raw_val).strip()
    if allow_zero and text == "00000000":
        return text
    if len(text) != 8 or not text.isdigit():
        raise ValueError(f"{field_name}: date {raw_val!r} must be an 8-digit YYYYMMDD string.")
    try:
        datetime.strptime(text, "%Y%m%d")
    except ValueError as exc:
        raise ValueError(f"{field_name}: invalid calendar date {text!r}") from exc
    return text


def _format_leading_separate(dec: Decimal, pic: PicSpec) -> str:
    sign = "-" if dec < 0 else "+"
    abs_dec = abs(dec)
    digits = f"{abs_dec:.{pic.decimal_digits}f}".replace(".", "")
    if len(digits) > pic.total_digits:
        raise ValueError(f"Value {dec} exceeds {pic.total_digits} digits for PIC {pic.raw}")
    return sign + digits.zfill(pic.total_digits)


def validate_account_record(
    account: Mapping[str, Any],
    *,
    index: int,
    seen_keys: set[str],
    acctrec: ParsedCopybook,
) -> dict[str, Any]:
    """Validate one C2 account dict against ACCTREC.cpy PICs, widths, and unique RECORD KEY."""
    if not isinstance(account, Mapping):
        raise ValueError(f"Account[{index}] must be a mapping.")

    for req_field in REQUIRED_ACCOUNT_FIELDS:
        if req_field not in account or account[req_field] is None:
            raise ValueError(f"Account[{index}] missing required field '{req_field}'.")

    acct_num = str(account["ACCT-NUMBER"])
    if not acct_num.strip() or "\n" in acct_num or "\r" in acct_num:
        raise ValueError(f"Account[{index}] invalid ACCT-NUMBER key: {acct_num!r}")
    if len(acct_num) > 16:
        raise ValueError(f"Account[{index}] ACCT-NUMBER {acct_num!r} exceeds width 16.")
    acct_key = acct_num.ljust(16)
    if acct_key in seen_keys:
        raise ValueError(f"Account[{index}] Duplicate ACCT-NUMBER key: {acct_num!r}")
    seen_keys.add(acct_key)

    acct_type = str(account["ACCT-TYPE"]).strip().upper()
    if len(acct_type) != 2 or acct_type not in VALID_ACCT_TYPES:
        raise ValueError(
            f"Account[{index}] invalid ACCT-TYPE {account['ACCT-TYPE']!r}; expected one of {sorted(VALID_ACCT_TYPES)}"
        )

    acct_status = str(account["ACCT-STATUS"]).strip().upper()
    if len(acct_status) != 1 or acct_status not in VALID_ACCT_STATUSES:
        raise ValueError(
            f"Account[{index}] invalid ACCT-STATUS {account['ACCT-STATUS']!r}; expected one of {sorted(VALID_ACCT_STATUSES)}"
        )

    normalized: dict[str, Any] = {
        "ACCT-NUMBER": acct_key,
        "ACCT-TYPE": acct_type,
        "ACCT-STATUS": acct_status,
    }

    for field_name, field_def in acctrec.fields_by_name.items():
        if field_def.redefines or field_def.is_group or field_def.pic is None:
            continue
        if field_name in ("ACCT-NUMBER", "ACCT-TYPE", "ACCT-STATUS"):
            continue
        pic = field_def.pic
        if field_name in account and account[field_name] is not None:
            raw_val = account[field_name]
            if field_name.endswith("-DATE") or field_name in ("ACCT-CUST-DOB", "ACCT-NEXT-REVIEW"):
                normalized[field_name] = _validate_date_field(raw_val, field_name, allow_zero=True)
            elif pic.category == "numeric":
                normalized[field_name] = _validate_decimal_for_pic(raw_val, field_name, pic)
            else:
                text = str(raw_val)
                if "\n" in text or "\r" in text or len(text) > pic.total_digits:
                    raise ValueError(
                        f"Account[{index}] {field_name}={text!r} exceeds width {pic.total_digits}"
                    )
                normalized[field_name] = text.ljust(pic.total_digits)
        else:
            if field_name.endswith("-DATE") or field_name in ("ACCT-CUST-DOB", "ACCT-NEXT-REVIEW"):
                normalized[field_name] = "00000000"
            elif pic.category == "numeric":
                normalized[field_name] = Decimal(0)
            else:
                normalized[field_name] = " " * pic.total_digits

    return normalized


def load_intcalc_case(
    case_source: Path | dict[str, Any],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    acctrec: ParsedCopybook | None = None,
) -> CanonicalFixture:
    """Load and validate a C2 CanonicalFixture for INTCALC against ACCTREC.cpy."""
    if isinstance(case_source, Path):
        data = json.loads(case_source.read_text(encoding="utf-8"))
    else:
        data = case_source

    fixture = CanonicalFixture.model_validate(data)
    if fixture.module.upper() != "INTCALC":
        raise ValueError(f"Expected INTCALC fixture, got module={fixture.module!r}")
    validate_as_of_date(fixture.as_of_date)

    accounts = fixture.inputs.get("accounts")
    if not isinstance(accounts, list) or not accounts:
        raise ValueError("INTCALC fixture inputs must include a non-empty 'accounts' list.")

    parsed_acctrec = _get_acctrec(samples_dir=samples_dir, acctrec=acctrec)
    seen_keys: set[str] = set()
    for idx, acct in enumerate(accounts):
        validate_account_record(acct, index=idx, seen_keys=seen_keys, acctrec=parsed_acctrec)

    return fixture


def encode_acctrec_binary(
    account: Mapping[str, Any],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    acctrec: ParsedCopybook | None = None,
) -> bytes:
    """Encode one account mapping into exact ACCTREC.cpy fixed-length binary bytes (COMP-3 + DISPLAY + COMP)."""
    parsed_acctrec = _get_acctrec(samples_dir=samples_dir, acctrec=acctrec)
    record_def = parsed_acctrec.records[0]
    norm = validate_account_record(account, index=0, seen_keys=set(), acctrec=parsed_acctrec)
    buf = bytearray(b" " * record_def.byte_length)

    def write_leaf(node) -> None:
        if node.redefines:
            return
        if node.children:
            for child in node.children:
                write_leaf(child)
            return
        if node.pic is None:
            return
        pic = node.pic
        if node.name == "FILLER":
            chunk = b" " * pic.byte_length
        else:
            val = norm[node.name]
            if pic.category == "alphanumeric":
                chunk = str(val).ljust(pic.byte_length)[: pic.byte_length].encode("ascii")
            elif pic.usage == "COMP-3":
                chunk = encode_comp3(val, pic)
            elif pic.usage == "COMP":
                int_val = int(val)
                chunk = int_val.to_bytes(pic.byte_length, byteorder="big", signed=pic.signed)
            else:
                chunk = encode_display_numeric(val, pic)
        buf[node.offset : node.offset + node.byte_length] = chunk

    write_leaf(record_def)
    return bytes(buf)


def format_intcalc_loader_records(
    fixture: CanonicalFixture,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    acctrec: ParsedCopybook | None = None,
) -> str:
    """Format fixed-width LINE SEQUENTIAL records for INTCALC_LOADER.cbl (no floats, exact signs/decimals)."""
    parsed_acctrec = _get_acctrec(samples_dir=samples_dir, acctrec=acctrec)
    bal_pic = parsed_acctrec.get_field("ACCT-CURRENT-BAL").pic
    rate_pic = parsed_acctrec.get_field("ACCT-INTEREST-RATE").pic
    accrued_pic = parsed_acctrec.get_field("ACCT-ACCRUED-INT").pic
    assert bal_pic is not None and rate_pic is not None and accrued_pic is not None

    seen_keys: set[str] = set()
    rows: list[str] = []
    for idx, raw_acct in enumerate(fixture.inputs["accounts"]):
        norm = validate_account_record(raw_acct, index=idx, seen_keys=seen_keys, acctrec=parsed_acctrec)
        row = (
            f"{norm['ACCT-NUMBER']:<16.16s}"
            f"{norm['ACCT-TYPE']:<2.2s}"
            f"{norm['ACCT-STATUS']:<1.1s}"
            f"{_format_leading_separate(norm['ACCT-CURRENT-BAL'], bal_pic)}"
            f"{_format_leading_separate(norm['ACCT-INTEREST-RATE'], rate_pic)}"
            f"{_format_leading_separate(norm['ACCT-ACCRUED-INT'], accrued_pic)}"
            f"{norm['ACCT-OPEN-DATE']:<8.8s}"
            f"{norm['ACCT-LAST-STMT-DATE']:<8.8s}"
        )
        rows.append(row)
    return "\n".join(rows) + "\n"


def _read_lf(path: Path) -> str:
    """Read a pinned sample with LF endings (Windows checkouts are CRLF; samples are hashed as LF)."""
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def build_intcalc_workdir_files(
    fixture: CanonicalFixture,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    intcalc_source: str | None = None,
) -> dict[str, str]:
    """Assemble base64 workdir_files with INTCALC.cbl, ACCTREC.cpy, DATEUTIL.cpy, and loader.

    `intcalc_source` replaces the pinned INTCALC.cbl text, for mutation testing on a temporary
    copy only; the pinned sample on disk is never modified.
    """
    required_samples = ("INTCALC.cbl", "ACCTREC.cpy", "DATEUTIL.cpy")
    files: dict[str, str] = {}
    for name in required_samples:
        path = samples_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing pinned sample {name} at {path}")
        text = intcalc_source if (name == "INTCALC.cbl" and intcalc_source is not None) else _read_lf(path)
        files[f"{SAMPLES_REL_INCLUDE}/{name}"] = _b64_text(text.replace("\r\n", "\n"))

    acctrec = load_standard_copybooks(samples_dir)["ACCTREC.cpy"]
    files[DRIVER_FILENAME] = _b64_text(INTCALC_LOADER_COBOL)
    files[INPUT_FILENAME] = _b64_text(
        format_intcalc_loader_records(fixture, samples_dir=samples_dir, acctrec=acctrec)
    )
    files["case.json"] = _b64_text(fixture.model_dump_json(indent=2))
    return files


def build_intcalc_compile_request(
    case_source: Path | dict[str, Any],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    job_id: str | None = None,
) -> SandboxRunRequest:
    """Build a C1 compile SandboxRunRequest using explicit -I include paths (no Makefile)."""
    fixture = load_intcalc_case(case_source, samples_dir=samples_dir)
    return SandboxRunRequest(
        job_id=job_id or f"intcalc-compile-{fixture.case_id}-{fixture.as_of_date}",
        kind=SandboxKind.COMPILE,
        workdir_files=build_intcalc_workdir_files(fixture, samples_dir=samples_dir),
        entrypoint=DRIVER_FILENAME,
        args=["-I", SAMPLES_REL_INCLUDE, f"{SAMPLES_REL_INCLUDE}/INTCALC.cbl"],
        env={"AS_OF_DATE": fixture.as_of_date},
        timeout_s=SANDBOX_TIMEOUT_COMPILE_S,
        collect=["stdout", "stderr", "INTCALC_LOADER"],
    )


def build_intcalc_run_request(
    case_source: Path | dict[str, Any],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    job_id: str | None = None,
    intcalc_source: str | None = None,
) -> SandboxRunRequest:
    """Build a deterministic C1 run SandboxRunRequest for INTCALC with AS_OF_DATE clock pinning.

    This is the single INTCALC legacy oracle: Stage 3, held-out scoring, mutation testing and the
    R4 rounding check all build their COBOL runs here.
    """
    fixture = load_intcalc_case(case_source, samples_dir=samples_dir)
    return SandboxRunRequest(
        job_id=job_id or f"intcalc-run-{fixture.case_id}-{fixture.as_of_date}",
        kind=SandboxKind.RUN,
        workdir_files=build_intcalc_workdir_files(
            fixture, samples_dir=samples_dir, intcalc_source=intcalc_source
        ),
        entrypoint=DRIVER_FILENAME,
        args=[],
        env={"AS_OF_DATE": fixture.as_of_date},
        timeout_s=SANDBOX_TIMEOUT_RUN_S,
        collect=["stdout", "stderr", "INTEREST.RPT", "trace"],
    )
