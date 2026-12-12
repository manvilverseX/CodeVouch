"""Thin Python driver helper for running unmodified VALENGN.cbl via C1 sandbox payloads."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from backend.core.contracts import (
    SANDBOX_TIMEOUT_COMPILE_S,
    SANDBOX_TIMEOUT_RUN_S,
    CanonicalFixture,
    SandboxKind,
    SandboxRunRequest,
)
from backend.sandboxes.clock_pinning import validate_as_of_date

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
SAMPLES_REL_INCLUDE = "samples/cobol-banking-masterclass"
DRIVER_FILENAME = "VALENGN_DRIVER.cbl"
INPUT_FILENAME = "valengn_input.txt"

VALENGN_DRIVER_COBOL = """\
       IDENTIFICATION DIVISION.
       PROGRAM-ID.    VALENGNDRV.
       AUTHOR.        CODEVOUCH.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CASE-INPUT-FILE ASSIGN TO "valengn_input.txt"
               ORGANIZATION IS LINE SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  CASE-INPUT-FILE.
       01  CASE-INPUT-RECORD             PIC X(84).

       WORKING-STORAGE SECTION.
       01  WS-FUNCTION-CODE              PIC X(4)  VALUE SPACES.
       01  WS-INPUT-DATA                 PIC X(80) VALUE SPACES.
       01  WS-RESULT-CODE                PIC X(1)  VALUE SPACE.
       01  WS-ERROR-CODE                 PIC X(4)  VALUE SPACES.
       01  WS-ERROR-MESSAGE              PIC X(80) VALUE SPACES.
       01  WS-CURRENT-DATE               PIC X(21) VALUE SPACES.

       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT CASE-INPUT-FILE
           READ CASE-INPUT-FILE
               AT END MOVE SPACES TO CASE-INPUT-RECORD
           END-READ
           CLOSE CASE-INPUT-FILE

           MOVE CASE-INPUT-RECORD(1:4)  TO WS-FUNCTION-CODE
           MOVE CASE-INPUT-RECORD(5:80) TO WS-INPUT-DATA

           CALL "VALENGN" USING
               WS-FUNCTION-CODE
               WS-INPUT-DATA
               WS-RESULT-CODE
               WS-ERROR-CODE
               WS-ERROR-MESSAGE

           MOVE FUNCTION CURRENT-DATE TO WS-CURRENT-DATE

           DISPLAY "RESULT=" WS-RESULT-CODE
           DISPLAY "ERROR_CODE=" WS-ERROR-CODE
           DISPLAY "ERROR_MESSAGE=" WS-ERROR-MESSAGE
           DISPLAY "AS_OF_DATE=" WS-CURRENT-DATE(1:8)
           STOP RUN.
"""


def _b64_bytes(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64_text(text: str) -> str:
    return _b64_bytes(text.encode("utf-8"))


def load_valengn_case(case_source: Path | dict[str, Any]) -> CanonicalFixture:
    """Load and validate a C2 CanonicalFixture for VALENGN."""
    if isinstance(case_source, Path):
        data = json.loads(case_source.read_text(encoding="utf-8"))
    else:
        data = case_source
    fixture = CanonicalFixture.model_validate(data)
    if fixture.module.upper() != "VALENGN":
        raise ValueError(f"Expected VALENGN fixture, got module={fixture.module!r}")
    validate_as_of_date(fixture.as_of_date)
    return fixture


def format_valengn_input_line(fixture: CanonicalFixture) -> str:
    """Format fixed-width 84-char record (PIC X(4) function_code + PIC X(80) input_data)."""
    raw_fn = fixture.inputs.get("function_code")
    if raw_fn is None:
        raise ValueError("VALENGN fixture inputs must include a non-empty 'function_code'.")
    raw_fn_str = str(raw_fn)
    if "\n" in raw_fn_str or "\r" in raw_fn_str:
        raise ValueError("VALENGN function_code must not contain newlines.")
    function_code = raw_fn_str.strip().upper()
    if not function_code:
        raise ValueError("VALENGN fixture inputs must include a non-empty 'function_code'.")
    raw_data = fixture.inputs.get("input_data", "")
    input_data = "" if raw_data is None else str(raw_data)
    if "\n" in input_data or "\r" in input_data:
        raise ValueError("VALENGN input_data must not contain newlines.")
    return f"{function_code:<4.4s}{input_data:<80.80s}"


def build_valengn_workdir_files(
    fixture: CanonicalFixture,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    valengn_source: str | None = None,
) -> dict[str, str]:
    """Assemble base64 workdir_files with VALENGN.cbl and ERRCODES.cpy.

    `valengn_source` replaces pinned VALENGN.cbl only in temporary mutation test sandboxes.
    """
    valengn_path = samples_dir / "VALENGN.cbl"
    errcodes_path = samples_dir / "ERRCODES.cpy"
    if not valengn_path.is_file():
        raise FileNotFoundError(f"Missing VALENGN.cbl at {valengn_path}")
    if not errcodes_path.is_file():
        raise FileNotFoundError(f"Missing ERRCODES.cpy at {errcodes_path}")

    cbl_text = (
        valengn_source.replace("\r\n", "\n")
        if valengn_source is not None
        else valengn_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    )
    return {
        DRIVER_FILENAME: _b64_text(VALENGN_DRIVER_COBOL),
        f"{SAMPLES_REL_INCLUDE}/VALENGN.cbl": _b64_text(cbl_text),
        f"{SAMPLES_REL_INCLUDE}/ERRCODES.cpy": _b64_bytes(errcodes_path.read_bytes()),
        INPUT_FILENAME: _b64_text(format_valengn_input_line(fixture) + "\n"),
        "case.json": _b64_text(fixture.model_dump_json(indent=2)),
    }


def build_valengn_compile_request(
    case_source: Path | dict[str, Any],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    job_id: str | None = None,
) -> SandboxRunRequest:
    """Build a C1 compile SandboxRunRequest using explicit -I include paths (no Makefile)."""
    fixture = load_valengn_case(case_source)
    return SandboxRunRequest(
        job_id=job_id or f"valengn-compile-{fixture.case_id}-{fixture.as_of_date}",
        kind=SandboxKind.COMPILE,
        workdir_files=build_valengn_workdir_files(fixture, samples_dir=samples_dir),
        entrypoint=DRIVER_FILENAME,
        args=["-I", SAMPLES_REL_INCLUDE, f"{SAMPLES_REL_INCLUDE}/VALENGN.cbl"],
        env={"AS_OF_DATE": fixture.as_of_date},
        timeout_s=SANDBOX_TIMEOUT_COMPILE_S,
        collect=["stdout", "stderr", "VALENGN_DRIVER"],
    )


def build_valengn_run_request(
    case_source: Path | dict[str, Any],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    job_id: str | None = None,
    valengn_source: str | None = None,
) -> SandboxRunRequest:
    """Build a deterministic C1 run SandboxRunRequest with AS_OF_DATE clock pinning."""
    fixture = load_valengn_case(case_source)
    return SandboxRunRequest(
        job_id=job_id or f"valengn-run-{fixture.case_id}-{fixture.as_of_date}",
        kind=SandboxKind.RUN,
        workdir_files=build_valengn_workdir_files(
            fixture,
            samples_dir=samples_dir,
            valengn_source=valengn_source,
        ),
        entrypoint=DRIVER_FILENAME,
        args=[],
        env={"AS_OF_DATE": fixture.as_of_date},
        timeout_s=SANDBOX_TIMEOUT_RUN_S,
        collect=["stdout", "stderr", "trace"],
    )
