"""Stage 2: Rule-validated COBOL characterization tests against unmodified VALENGN.cbl and INTCALC.cbl."""

from __future__ import annotations

import base64
import binascii
import json
import re
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping, Sequence

from pydantic import Field

from backend.core.contracts import (
    TEST_ID_REGEX,
    CanonicalFixture,
    ContractModel,
    DiffKind,
    ExtractedRule,
    FieldDiff,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLocation,
    TokenLedgerEntry,
    TraceEvent,
)
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.fixture_split import (
    SplitGuardError,
    enforce_repair_split_guard,
    load_split_manifest,
)
from backend.sandboxes.gnucobol.intcalc_driver import (
    build_intcalc_run_request,
    load_intcalc_case,
)
from backend.sandboxes.gnucobol.valengn_driver import (
    DEFAULT_SAMPLES_DIR,
    build_valengn_run_request,
    load_valengn_case,
)
from backend.sandboxes.rounding_oracle import verify_intcalc_rounding
from backend.sandboxes.semantic_diff import (
    VALENGN_LINKAGE_PICS,
    compare_interest_rpt,
    compare_linkage,
    compare_stdout,
)
from backend.sandboxes.trace_mapper import (
    annotate_parity_diffs_with_trace,
    normalize_trace_to_jsonl,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURES_DIR = REPO_ROOT / "fixtures"

_DRIVER_FIELD_RE = re.compile(r"^(RESULT|ERROR_CODE|ERROR_MESSAGE|AS_OF_DATE)=(.*)$")
_PARAGRAPH_HEADER_RE = re.compile(r"^\s{7}([A-Z0-9][A-Z0-9-]*)\.\s*$", re.IGNORECASE)
_PROCEDURE_DIV_RE = re.compile(r"\bPROCEDURE\s+DIVISION\b", re.IGNORECASE)
_TRACE_KV_LINE_RE = re.compile(r"\bLine\s*[:=]?\s*(\d+)", re.IGNORECASE)
_TRACE_KV_PROG_RE = re.compile(r"\bProgram(?:-Id)?\s*[:=]?\s*([A-Z0-9_-]+)", re.IGNORECASE)
_TRACE_KV_PARA_RE = re.compile(r"\b(?:Section(?:/Paragraph)?|Paragraph)\s*[:=]?\s*([A-Z0-9_-]+)", re.IGNORECASE)
_TRACE_KV_SRC_RE = re.compile(r"\bSource\s*[:=]?\s*['\"]?([^'\"\t\r\n]+)['\"]?", re.IGNORECASE)
_TRACE_COLON_RE = re.compile(
    r"^(?P<file>[^:\r\n]+):(?P<line>\d+):\s*(?:(?P<program>[A-Z0-9_-]+)\s*[: ]\s*)?(?P<paragraph>[A-Z0-9_-]+)?",
    re.IGNORECASE,
)


class Stage2Error(Exception):
    """Structured Stage 2 error."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class RulePrediction(ContractModel):
    """Rule-derived expected outputs for a canonical C2 fixture prior to COBOL execution."""

    test_id: str = Field(..., pattern=TEST_ID_REGEX)
    case_id: str
    rule_ids: list[str] = Field(default_factory=list)
    expected_linkage: dict[str, str] = Field(default_factory=dict)
    expected_stdout: str = ""
    expected_interest_rpt: str = ""
    rationale: str = ""


class RuleMismatchFlag(ContractModel):
    """Individual mismatch flag linking a Stage 1 rule prediction to a COBOL discrepancy."""

    test_id: str = Field(..., pattern=TEST_ID_REGEX)
    case_id: str
    rule_ids: list[str] = Field(default_factory=list)
    channel: OutputChannel
    record: int = Field(..., ge=1)
    field: str
    pic: str
    predicted: str
    actual: str
    kind: DiffKind
    legacy_source: SourceLocation | None = None
    message: str


class CobolTraceCoverage(ContractModel):
    """COBOL statement and paragraph coverage derived from GnuCOBOL -ftrace (never branch coverage)."""

    module: str
    source_file: str
    total_paragraphs: int = Field(..., ge=0)
    covered_paragraphs: list[str] = Field(default_factory=list)
    uncovered_paragraphs: list[str] = Field(default_factory=list)
    paragraph_coverage: float = Field(..., ge=0.0, le=1.0)
    total_statement_lines: int = Field(..., ge=0)
    covered_statement_lines: list[int] = Field(default_factory=list)
    statement_coverage: float = Field(..., ge=0.0, le=1.0)
    trace_event_count: int = Field(..., ge=0)


class CaseValidationResult(ContractModel):
    """Per-fixture Stage 2 validation outcome against unmodified COBOL in sandbox-cobol."""

    test_id: str = Field(..., pattern=TEST_ID_REGEX)
    case_id: str
    function_code: str
    rule_ids: list[str] = Field(default_factory=list)
    passed: bool
    actual_linkage: dict[str, str] = Field(default_factory=dict)
    actual_stdout: str = ""
    actual_interest_rpt: str = ""
    parity_results: list[ParityResult] = Field(default_factory=list)
    mismatch_flags: list[RuleMismatchFlag] = Field(default_factory=list)
    trace_events: list[TraceEvent] = Field(default_factory=list)


class RuleValidationBreakdown(ContractModel):
    """Pass/fail summary for an individual Stage 1 ExtractedRule."""

    rule_id: str
    tested_cases: int = Field(..., ge=0)
    passed_cases: int = Field(..., ge=0)
    failed_cases: int = Field(..., ge=0)
    pass_rate: float = Field(..., ge=0.0, le=1.0)


class Stage2Outcome(ContractModel):
    """Complete Stage 2 rule validation report for VALENGN.cbl or INTCALC.cbl."""

    module: str
    total_cases: int = Field(..., ge=0)
    passed_cases: int = Field(..., ge=0)
    failed_cases: int = Field(..., ge=0)
    rule_validation_pass_rate: float = Field(..., ge=0.0, le=1.0)
    mismatch_count: int = Field(..., ge=0)
    mismatch_flags: list[RuleMismatchFlag] = Field(default_factory=list)
    case_results: list[CaseValidationResult] = Field(default_factory=list)
    rule_breakdown: list[RuleValidationBreakdown] = Field(default_factory=list)
    coverage: CobolTraceCoverage
    trace_events: list[TraceEvent] = Field(default_factory=list)
    ledger_entry: TokenLedgerEntry | None = None
    split_verified: bool = False
    rounding_observed_rule: str | None = None
    rounding_comment_contradiction: bool | None = None


def mint_test_id(module: str, seq: int) -> str:
    """Mint a C5-compliant test ID (T-<MODULE>-NNNN)."""
    clean = re.sub(r"[^A-Z0-9]", "", module.strip().upper()) or "MOD"
    return f"T-{clean}-{seq:04d}"


def load_module_cases(
    module: str = "VALENGN",
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
) -> list[CanonicalFixture]:
    """Load canonical C2 case.json fixtures for a module in deterministic case_id order."""
    module_upper = module.strip().upper()
    mod_dir = fixtures_dir / module_upper
    if not mod_dir.is_dir():
        raise FileNotFoundError(f"Fixture directory not found: {mod_dir}")

    fixtures: list[CanonicalFixture] = []
    for case_path in sorted(mod_dir.glob("*/case.json")):
        if module_upper == "VALENGN":
            fixtures.append(load_valengn_case(case_path))
        elif module_upper == "INTCALC":
            fixtures.append(load_intcalc_case(case_path, samples_dir=samples_dir))
        else:
            data = json.loads(case_path.read_text(encoding="utf-8"))
            fx = CanonicalFixture.model_validate(data)
            if fx.module.upper() != module_upper:
                raise ValueError(f"Expected {module_upper} fixture at {case_path}, got {fx.module!r}")
            fixtures.append(fx)

    if not fixtures:
        raise FileNotFoundError(f"No canonical case.json fixtures found under {mod_dir}")
    return fixtures


def _decode_sandbox_output(outputs: Mapping[str, str], key: str) -> tuple[str, str | None]:
    """Strictly base64-decode a sandbox output stream, returning (text, error_tag)."""
    raw = outputs.get(key)
    if not raw:
        return "", None
    try:
        raw_ascii = raw.encode("ascii")
        decoded = base64.b64decode(raw_ascii, validate=True)
    except (binascii.Error, ValueError, UnicodeEncodeError):
        return "", f"malformed_base64:{key}"
    return decoded.decode("utf-8", errors="replace"), None


def _b64_decode(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        return base64.b64decode(raw.encode("ascii"), validate=True).decode("utf-8", errors="replace")
    except Exception:
        return raw


def parse_valengn_driver_stdout(raw_stdout: str) -> tuple[dict[str, str], str, str]:
    """Split VALENGN_DRIVER output into (linkage_dict, subprogram_stdout, as_of_date)."""
    linkage: dict[str, str] = {
        "LS-RESULT-CODE": "",
        "LS-ERROR-CODE": "",
        "LS-ERROR-MESSAGE": "",
    }
    as_of_date = ""
    subprogram_lines: list[str] = []

    normalized = raw_stdout.replace("\r\n", "\n").replace("\r", "\n")
    for line in normalized.split("\n"):
        match = _DRIVER_FIELD_RE.match(line)
        if match:
            key, val = match.group(1), match.group(2)
            if key == "RESULT":
                linkage["LS-RESULT-CODE"] = val
            elif key == "ERROR_CODE":
                linkage["LS-ERROR-CODE"] = val
            elif key == "ERROR_MESSAGE":
                linkage["LS-ERROR-MESSAGE"] = val
            elif key == "AS_OF_DATE":
                as_of_date = val.strip()
        elif line != "":
            subprogram_lines.append(line)

    subprogram_stdout = "\n".join(subprogram_lines)
    return linkage, subprogram_stdout, as_of_date


def _is_cobol_comment(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if len(line) >= 7 and line[6] in ("*", "/"):
        return True
    return stripped.startswith("*>") or stripped.startswith("*")


def index_cobol_structure(cbl_path: Path) -> tuple[dict[str, int], set[int]]:
    """Extract paragraph start lines and executable statement lines from a COBOL source."""
    lines = cbl_path.read_text(encoding="utf-8").splitlines()
    paragraphs: dict[str, int] = {}
    statement_lines: set[int] = set()
    in_procedure = False

    for line_no, raw in enumerate(lines, start=1):
        if _is_cobol_comment(raw):
            continue
        if not in_procedure:
            if _PROCEDURE_DIV_RE.search(raw):
                in_procedure = True
            continue

        code_area = raw[:72].rstrip()
        para_match = _PARAGRAPH_HEADER_RE.match(code_area)
        if para_match:
            paragraphs[para_match.group(1).upper()] = line_no
            continue

        stripped = code_area.strip()
        if not stripped or stripped == ".":
            continue
        if stripped.upper().startswith(("USING ", "LS-")):
            continue
        statement_lines.add(line_no)

    return paragraphs, statement_lines


def _normalize_trace_filename(raw_file: str, default_file: str) -> str:
    cleaned = raw_file.strip().strip("'\"")
    if not cleaned:
        return default_file
    return PurePosixPath(cleaned.replace("\\", "/")).name or default_file


def parse_gnucobol_trace(
    trace_text: str,
    *,
    default_program: str = "VALENGN",
    default_file: str = "VALENGN.cbl",
    paragraph_lines: Mapping[str, int] | None = None,
) -> list[TraceEvent]:
    """Normalize raw GnuCOBOL -ftrace output into C4 TraceEvent records."""
    events: list[TraceEvent] = []
    para_map = {k.upper(): v for k, v in (paragraph_lines or {}).items()}
    known_paras = sorted(para_map.keys(), key=len, reverse=True)

    for raw_line in trace_text.splitlines():
        line_str = raw_line.strip()
        if not line_str:
            continue

        if line_str.startswith("{"):
            try:
                obj = json.loads(line_str)
                if isinstance(obj, dict):
                    events.append(
                        TraceEvent(
                            seq=int(obj.get("seq", len(events))),
                            program=str(obj.get("program", default_program)).upper(),
                            paragraph=str(obj.get("paragraph", "UNKNOWN")).upper(),
                            file=_normalize_trace_filename(str(obj.get("file", default_file)), default_file),
                            line=max(1, int(obj.get("line", 1))),
                        )
                    )
                    continue
            except (json.JSONDecodeError, ValueError, TypeError):
                pass

        program = default_program
        paragraph = ""
        file_name = default_file
        line_num: int | None = None

        colon_match = _TRACE_COLON_RE.match(line_str)
        if colon_match:
            file_name = _normalize_trace_filename(colon_match.group("file"), default_file)
            line_num = int(colon_match.group("line"))
            if colon_match.group("program"):
                program = colon_match.group("program").upper()
            if colon_match.group("paragraph"):
                paragraph = colon_match.group("paragraph").upper()
        else:
            prog_match = _TRACE_KV_PROG_RE.search(line_str)
            if prog_match:
                program = prog_match.group(1).upper()

            para_match = _TRACE_KV_PARA_RE.search(line_str)
            if para_match:
                paragraph = para_match.group(1).upper()

            src_match = _TRACE_KV_SRC_RE.search(line_str)
            if src_match:
                file_name = _normalize_trace_filename(src_match.group(1), default_file)

            num_match = _TRACE_KV_LINE_RE.search(line_str)
            if num_match:
                line_num = int(num_match.group(1))

            if not paragraph:
                upper_line = line_str.upper()
                for candidate_para in known_paras:
                    if candidate_para in upper_line:
                        paragraph = candidate_para
                        break

        if not paragraph:
            paragraph = "UNKNOWN"
        if line_num is None or line_num < 1:
            line_num = para_map.get(paragraph, 1)

        events.append(
            TraceEvent(
                seq=len(events),
                program=program,
                paragraph=paragraph,
                file=file_name,
                line=line_num,
            )
        )

    return events


def compute_cobol_trace_coverage(
    *,
    module: str = "VALENGN",
    trace_events: Sequence[TraceEvent],
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
) -> CobolTraceCoverage:
    """Compute statement & paragraph coverage from GnuCOBOL -ftrace events (never branch coverage)."""
    module_upper = module.strip().upper()
    source_file = f"{module_upper}.cbl"
    cbl_path = samples_dir / source_file
    if not cbl_path.is_file():
        raise FileNotFoundError(f"COBOL source not found: {cbl_path}")

    paragraph_lines, statement_lines = index_cobol_structure(cbl_path)
    sorted_para_starts = sorted((ln, name) for name, ln in paragraph_lines.items())

    covered_para_set: set[str] = set()
    covered_stmt_set: set[int] = set()

    for ev in trace_events:
        ev_file = _normalize_trace_filename(ev.file, "")
        if ev.program.upper() != module_upper and ev_file.upper() != source_file.upper():
            continue

        para_upper = ev.paragraph.upper()
        if para_upper in paragraph_lines:
            covered_para_set.add(para_upper)
        elif ev.line >= 1:
            # Map traced line back to its enclosing paragraph if trace omitted paragraph name.
            enclosing: str | None = None
            for start_ln, p_name in sorted_para_starts:
                if start_ln <= ev.line:
                    enclosing = p_name
                else:
                    break
            if enclosing:
                covered_para_set.add(enclosing)

        if ev.line in statement_lines:
            covered_stmt_set.add(ev.line)

    total_paras = len(paragraph_lines)
    total_stmts = len(statement_lines)
    covered_paras = sorted(covered_para_set, key=lambda name: paragraph_lines[name])
    uncovered_paras = sorted(
        (name for name in paragraph_lines if name not in covered_para_set),
        key=lambda name: paragraph_lines[name],
    )
    covered_stmts = sorted(covered_stmt_set)

    para_cov = round(len(covered_paras) / total_paras, 4) if total_paras else 0.0
    stmt_cov = round(len(covered_stmts) / total_stmts, 4) if total_stmts else 0.0

    return CobolTraceCoverage(
        module=module_upper,
        source_file=source_file,
        total_paragraphs=total_paras,
        covered_paragraphs=covered_paras,
        uncovered_paragraphs=uncovered_paras,
        paragraph_coverage=para_cov,
        total_statement_lines=total_stmts,
        covered_statement_lines=covered_stmts,
        statement_coverage=stmt_cov,
        trace_event_count=len(trace_events),
    )


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def predict_expectations_from_rules(
    *,
    module: str,
    rules: Sequence[ExtractedRule],
    fixtures: Sequence[CanonicalFixture],
    gemini_client: GeminiClient,
    run_id: str = "stage2",
) -> tuple[list[RulePrediction], TokenLedgerEntry]:
    """Ask Gemini to predict expected linkage & stdout outputs strictly from Stage 1 rules."""
    module_upper = module.strip().upper()
    rules_json = json.dumps([r.model_dump(mode="json") for r in rules], indent=2)
    cases_json = json.dumps([fx.model_dump(mode="json") for fx in fixtures], indent=2)

    if module_upper == "INTCALC":
        prompt = (
            f"You are predicting expected COBOL INTEREST.RPT outputs for {module_upper} strictly from Stage 1 extracted rules.\n"
            "For each fixture case_id, predict:\n"
            "- rule_ids: matching Stage 1 rule IDs\n"
            "- expected_interest_rpt: expected INTEREST.RPT text\n"
            "Return ONLY valid JSON of the form:\n"
            '{"predictions": [{"case_id": "...", "rule_ids": ["R-..."], "expected_interest_rpt": "...", "rationale": "..."}]}\n\n'
            f"Stage 1 Extracted Rules:\n{rules_json}\n\n"
            f"Canonical Fixtures (C2):\n{cases_json}"
        )
    else:
        prompt = (
            f"You are predicting expected COBOL subprogram outputs for {module_upper} strictly from Stage 1 extracted rules.\n"
            "For each fixture case_id, predict:\n"
            "- rule_ids: matching Stage 1 rule IDs\n"
            "- expected_linkage: {\"LS-RESULT-CODE\": \"Y|N\", \"LS-ERROR-CODE\": \"4-char code or empty\", \"LS-ERROR-MESSAGE\": \"message or empty\"}\n"
            "- expected_stdout: expected stdout line(s) for FULL function_code, or empty string otherwise\n"
            "Return ONLY valid JSON of the form:\n"
            '{"predictions": [{"case_id": "...", "rule_ids": ["R-..."], "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""}, "expected_stdout": "", "rationale": "..."}]}\n\n'
            f"Stage 1 Extracted Rules:\n{rules_json}\n\n"
            f"Canonical Fixtures (C2):\n{cases_json}"
        )

    call_result = gemini_client.generate(
        run_id=run_id,
        feature="stage2",
        prompt=prompt,
    )

    try:
        parsed = json.loads(_strip_json_fences(call_result.text))
    except json.JSONDecodeError as exc:
        raise Stage2Error("STAGE2_BAD_JSON", f"Stage 2 Gemini predictions were invalid JSON: {exc}") from exc

    raw_preds = parsed.get("predictions", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_preds, list):
        raise Stage2Error("STAGE2_INVALID_SCHEMA", "Stage 2 'predictions' field must be a list.")

    by_case: dict[str, dict[str, Any]] = {
        str(item.get("case_id", "")): item
        for item in raw_preds
        if isinstance(item, dict) and item.get("case_id")
    }

    predictions: list[RulePrediction] = []
    for idx, fx in enumerate(fixtures, start=1):
        item = by_case.get(fx.case_id, {})
        raw_linkage = item.get("expected_linkage") or {}
        expected_linkage = {
            "LS-RESULT-CODE": str(raw_linkage.get("LS-RESULT-CODE", "")),
            "LS-ERROR-CODE": str(raw_linkage.get("LS-ERROR-CODE", "")),
            "LS-ERROR-MESSAGE": str(raw_linkage.get("LS-ERROR-MESSAGE", "")),
        }
        rule_ids = [str(r) for r in item.get("rule_ids", [])] or [r.rule_id for r in rules]
        predictions.append(
            RulePrediction(
                test_id=mint_test_id(module_upper, idx),
                case_id=fx.case_id,
                rule_ids=rule_ids,
                expected_linkage=expected_linkage,
                expected_stdout=str(item.get("expected_stdout", "")),
                expected_interest_rpt=str(item.get("expected_interest_rpt", "")),
                rationale=str(item.get("rationale", "")),
            )
        )

    return predictions, call_result.ledger_entry


def _flag_diffs(
    *,
    test_id: str,
    case_id: str,
    rule_ids: list[str],
    parity: ParityResult,
) -> list[RuleMismatchFlag]:
    flags: list[RuleMismatchFlag] = []
    for diff in parity.diffs:
        flags.append(
            RuleMismatchFlag(
                test_id=test_id,
                case_id=case_id,
                rule_ids=rule_ids,
                channel=parity.channel,
                record=diff.record,
                field=diff.field,
                pic=diff.pic,
                predicted=diff.candidate,
                actual=diff.legacy,
                kind=diff.kind,
                legacy_source=diff.legacy_source,
                message=(
                    f"[{test_id}/{case_id}] {parity.channel.value} field '{diff.field}' mismatch "
                    f"({diff.kind.value}): predicted={diff.candidate!r}, actual={diff.legacy!r}"
                ),
            )
        )
    return flags


def _default_source_location_for_rule(
    rule_ids: Sequence[str],
    rules_by_id: Mapping[str, ExtractedRule],
) -> SourceLocation | None:
    for rid in rule_ids:
        rule = rules_by_id.get(rid)
        if rule and rule.lines:
            first = rule.lines[0]
            return SourceLocation(file=first.file, line=first.start)
    return None


_MODULE_REQUEST_BUILDERS: dict[str, Callable[..., SandboxRunRequest]] = {
    "VALENGN": build_valengn_run_request,
    "INTCALC": build_intcalc_run_request,
}


def _run_module_in_sandbox(
    *,
    module: str,
    fixture: CanonicalFixture,
    sandbox_client: SandboxClient,
    samples_dir: Path,
    run_id: str,
) -> SandboxRunResponse:
    if fixture.module.strip().upper() != module:
        raise Stage2Error(
            "INVALID_FIXTURE",
            f"Fixture {fixture.case_id!r} belongs to module {fixture.module!r}, expected {module!r}.",
        )
    builder = _MODULE_REQUEST_BUILDERS.get(module)
    if builder is None:
        raise Stage2Error("UNSUPPORTED_MODULE", f"Stage 2 supports {sorted(_MODULE_REQUEST_BUILDERS)}, got {module!r}")
    try:
        req = builder(
            fixture.model_dump(mode="json"),
            samples_dir=samples_dir,
            job_id=f"{run_id}-{fixture.case_id}",
        )
    except (ValueError, TypeError, FileNotFoundError) as exc:
        raise Stage2Error("INVALID_FIXTURE", f"{module} fixture {fixture.case_id!r} failed validation: {exc}") from exc
    return sandbox_client.run_cobol(req)


def _compare_case_channels(
    *,
    module: str,
    fixture: CanonicalFixture,
    pred: RulePrediction,
    raw_stdout: str,
    raw_interest_rpt: str,
    default_loc: SourceLocation | None,
    trace_records: Sequence[Any],
    samples_dir: Path,
) -> tuple[dict[str, str], str, str, list[ParityResult]]:
    if module == "VALENGN":
        function_code = str(fixture.inputs.get("function_code", "")).strip().upper()
        actual_linkage, actual_stdout, _as_of = parse_valengn_driver_stdout(raw_stdout)
        if not actual_linkage.get("LS-RESULT-CODE"):
            return (
                actual_linkage,
                actual_stdout,
                "",
                [
                    ParityResult(
                        case_id=fixture.case_id,
                        channel=OutputChannel.LINKAGE,
                        verdict=ParityVerdict.LEGACY_ERROR,
                        diffs=[
                            FieldDiff(
                                record=1,
                                field="VALENGN_DRIVER",
                                pic="X",
                                legacy="missing_result_marker",
                                candidate="RESULT=<val>",
                                kind=DiffKind.OTHER,
                                legacy_source=default_loc,
                            )
                        ],
                    )
                ],
            )
        expected_linkage = {
            "LS-RESULT-CODE": str(pred.expected_linkage.get("LS-RESULT-CODE", "")),
            "LS-ERROR-CODE": str(pred.expected_linkage.get("LS-ERROR-CODE", "")),
            "LS-ERROR-MESSAGE": str(pred.expected_linkage.get("LS-ERROR-MESSAGE", "")),
        }
        linkage_sources = (
            {k: default_loc for k in VALENGN_LINKAGE_PICS if default_loc is not None}
            if default_loc is not None
            else None
        )
        linkage_parity = compare_linkage(
            case_id=fixture.case_id,
            legacy=actual_linkage,
            candidate=expected_linkage,
            fields=("LS-RESULT-CODE", "LS-ERROR-CODE", "LS-ERROR-MESSAGE"),
            pic_map=VALENGN_LINKAGE_PICS,
            whitespace_mode="trailing",
            legacy_sources=linkage_sources,
        )
        parity_results: list[ParityResult] = [linkage_parity]
        if function_code == "FULL" or actual_stdout or pred.expected_stdout:
            stdout_parity = compare_stdout(
                case_id=fixture.case_id,
                legacy_text=actual_stdout,
                candidate_text=pred.expected_stdout,
                whitespace_mode="trailing",
                legacy_source=SourceLocation(file="VALENGN.cbl", line=445)
                if function_code == "FULL"
                else default_loc,
            )
            parity_results.append(stdout_parity)
        return actual_linkage, actual_stdout, "", parity_results

    if module == "INTCALC":
        if not raw_interest_rpt.strip():
            return (
                {},
                raw_stdout,
                raw_interest_rpt,
                [
                    ParityResult(
                        case_id=fixture.case_id,
                        channel=OutputChannel.INTEREST_RPT,
                        verdict=ParityVerdict.LEGACY_ERROR,
                        diffs=[
                            FieldDiff(
                                record=1,
                                field="INTEREST.RPT",
                                pic="X",
                                legacy="missing_or_empty",
                                candidate="INTEREST.RPT",
                                kind=DiffKind.OTHER,
                                legacy_source=default_loc,
                            )
                        ],
                    )
                ],
            )
        rpt_parity = compare_interest_rpt(
            case_id=fixture.case_id,
            legacy=raw_interest_rpt,
            candidate=pred.expected_interest_rpt,
            whitespace_mode="trailing",
            legacy_sources={"INT-AMT": default_loc} if default_loc is not None else None,
        )
        if rpt_parity.diffs and trace_records:
            rpt_parity = annotate_parity_diffs_with_trace(
                rpt_parity,
                trace_records=trace_records,
                module=module,
                samples_dir=samples_dir,
            )
        return {}, raw_stdout, raw_interest_rpt, [rpt_parity]

    raise Stage2Error("UNSUPPORTED_MODULE", f"Unsupported Stage 2 module: {module!r}")


def validate_rules_against_cobol(
    *,
    module: str = "VALENGN",
    rules: Sequence[ExtractedRule],
    fixtures: Sequence[CanonicalFixture] | None = None,
    predictions: Sequence[RulePrediction] | Mapping[str, RulePrediction] | None = None,
    sandbox_client: SandboxClient,
    gemini_client: GeminiClient | None = None,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    run_id: str = "stage2",
    enforce_repair_only: bool = False,
    split_path: Path | None = None,
    verify_rounding: bool = False,
) -> Stage2Outcome:
    """Execute unmodified VALENGN.cbl or INTCALC.cbl in sandbox-cobol and validate Stage 1 rules."""
    module_upper = module.strip().upper()
    if module_upper not in _MODULE_REQUEST_BUILDERS:
        raise Stage2Error(
            "UNSUPPORTED_MODULE",
            f"Stage 2 supports {sorted(_MODULE_REQUEST_BUILDERS)}, got {module_upper!r}",
        )

    active_fixtures = (
        list(fixtures)
        if fixtures is not None
        else load_module_cases(module_upper, fixtures_dir, samples_dir=samples_dir)
    )
    if not active_fixtures:
        raise Stage2Error("NO_FIXTURES", "At least one canonical C2 fixture is required for Stage 2.")

    resolved_split_path = split_path or (fixtures_dir / module_upper / "split.json")
    split_verified = False
    if enforce_repair_only:
        try:
            active_fixtures = enforce_repair_split_guard(
                active_fixtures,
                split_path=resolved_split_path,
                fixtures_dir=fixtures_dir,
            )
            split_verified = True
        except SplitGuardError as exc:
            raise Stage2Error("C15_HELDOUT_VIOLATION", str(exc)) from exc
    elif resolved_split_path.is_file():
        try:
            load_split_manifest(resolved_split_path)
            split_verified = True
        except SplitGuardError as exc:
            raise Stage2Error("C15_HELDOUT_VIOLATION", str(exc)) from exc

    ledger_entry: TokenLedgerEntry | None = None
    if predictions is None:
        if gemini_client is None:
            raise Stage2Error(
                "MISSING_PREDICTIONS",
                "Either explicit RulePrediction items or a GeminiClient must be provided.",
            )
        pred_list, ledger_entry = predict_expectations_from_rules(
            module=module_upper,
            rules=rules,
            fixtures=active_fixtures,
            gemini_client=gemini_client,
            run_id=run_id,
        )
        pred_by_case = {p.case_id: p for p in pred_list}
    elif isinstance(predictions, Mapping):
        pred_by_case = dict(predictions)
    else:
        pred_by_case = {p.case_id: p for p in predictions}

    cbl_filename = f"{module_upper}.cbl"
    cbl_path = samples_dir / cbl_filename
    paragraph_lines, _ = index_cobol_structure(cbl_path)
    rules_by_id = {r.rule_id: r for r in rules}

    case_results: list[CaseValidationResult] = []
    all_mismatch_flags: list[RuleMismatchFlag] = []
    all_trace_events: list[TraceEvent] = []
    passed_count = 0

    rule_counts: dict[str, dict[str, int]] = {
        r.rule_id: {"tested": 0, "passed": 0, "failed": 0}
        for r in rules
    }

    for idx, fx in enumerate(active_fixtures, start=1):
        pred = pred_by_case.get(fx.case_id)
        if pred is None:
            raise Stage2Error("MISSING_PREDICTION_FOR_CASE", f"No rule prediction found for case {fx.case_id}")

        test_id = pred.test_id or mint_test_id(module_upper, idx)
        function_code = (
            str(fx.inputs.get("function_code", "")).strip().upper()
            if module_upper == "VALENGN"
            else "INTCALC"
        )
        rule_ids = list(pred.rule_ids)
        default_loc = _default_source_location_for_rule(rule_ids, rules_by_id)

        resp = _run_module_in_sandbox(
            module=module_upper,
            fixture=fx,
            sandbox_client=sandbox_client,
            samples_dir=samples_dir,
            run_id=run_id,
        )

        raw_stdout, stdout_err = _decode_sandbox_output(resp.outputs, "stdout")
        raw_stderr, _ = _decode_sandbox_output(resp.outputs, "stderr")
        raw_interest_rpt, rpt_err = _decode_sandbox_output(resp.outputs, "INTEREST.RPT")
        raw_trace, _ = _decode_sandbox_output(resp.outputs, "trace")

        case_trace = parse_gnucobol_trace(
            raw_trace,
            default_program=module_upper,
            default_file=cbl_filename,
            paragraph_lines=paragraph_lines,
        )
        trace_bundle = normalize_trace_to_jsonl(
            raw_trace,
            module=module_upper,
            run_id=run_id,
            case_id=fx.case_id,
            samples_dir=samples_dir,
        )
        for ev in case_trace:
            all_trace_events.append(
                TraceEvent(
                    seq=len(all_trace_events),
                    program=ev.program,
                    paragraph=ev.paragraph,
                    file=ev.file,
                    line=ev.line,
                )
            )

        decode_error = rpt_err or stdout_err
        if resp.status != SandboxStatus.OK or resp.exit_code != 0 or decode_error is not None:
            err_detail = decode_error or raw_stderr.strip() or resp.status.value
            err_field = "sandbox_output" if decode_error is not None and resp.status == SandboxStatus.OK and resp.exit_code == 0 else "sandbox_cobol"
            err_expected = "valid_base64" if decode_error is not None and resp.status == SandboxStatus.OK and resp.exit_code == 0 else "exit_0"
            err_channel = OutputChannel.INTEREST_RPT if module_upper == "INTCALC" else OutputChannel.LINKAGE
            legacy_err_parity = ParityResult(
                case_id=fx.case_id,
                channel=err_channel,
                verdict=ParityVerdict.LEGACY_ERROR,
                diffs=[
                    FieldDiff(
                        record=1,
                        field=err_field,
                        pic="X",
                        legacy=err_detail[:300],
                        candidate=err_expected,
                        kind=DiffKind.OTHER,
                        legacy_source=default_loc,
                    )
                ],
            )
            flags = _flag_diffs(
                test_id=test_id,
                case_id=fx.case_id,
                rule_ids=rule_ids,
                parity=legacy_err_parity,
            )
            all_mismatch_flags.extend(flags)
            case_results.append(
                CaseValidationResult(
                    test_id=test_id,
                    case_id=fx.case_id,
                    function_code=function_code,
                    rule_ids=rule_ids,
                    passed=False,
                    parity_results=[legacy_err_parity],
                    mismatch_flags=flags,
                    trace_events=case_trace,
                )
            )
            for rid in rule_ids:
                bucket = rule_counts.setdefault(rid, {"tested": 0, "passed": 0, "failed": 0})
                bucket["tested"] += 1
                bucket["failed"] += 1
            continue

        actual_linkage, actual_stdout, actual_rpt, parity_results = _compare_case_channels(
            module=module_upper,
            fixture=fx,
            pred=pred,
            raw_stdout=raw_stdout,
            raw_interest_rpt=raw_interest_rpt,
            default_loc=default_loc,
            trace_records=trace_bundle.records,
            samples_dir=samples_dir,
        )

        case_flags: list[RuleMismatchFlag] = []
        for parity in parity_results:
            case_flags.extend(
                _flag_diffs(
                    test_id=test_id,
                    case_id=fx.case_id,
                    rule_ids=rule_ids,
                    parity=parity,
                )
            )

        case_passed = all(pr.verdict == ParityVerdict.MATCH for pr in parity_results) and not case_flags
        if case_passed:
            passed_count += 1

        all_mismatch_flags.extend(case_flags)
        case_results.append(
            CaseValidationResult(
                test_id=test_id,
                case_id=fx.case_id,
                function_code=function_code,
                rule_ids=rule_ids,
                passed=case_passed,
                actual_linkage=actual_linkage,
                actual_stdout=actual_stdout,
                actual_interest_rpt=actual_rpt,
                parity_results=parity_results,
                mismatch_flags=case_flags,
                trace_events=case_trace,
            )
        )

        for rid in rule_ids:
            bucket = rule_counts.setdefault(rid, {"tested": 0, "passed": 0, "failed": 0})
            bucket["tested"] += 1
            if case_passed:
                bucket["passed"] += 1
            else:
                bucket["failed"] += 1

    rounding_observed_rule: str | None = None
    rounding_comment_contradiction: bool | None = None
    if verify_rounding and module_upper == "INTCALC":
        try:
            rounding_report = verify_intcalc_rounding(sandbox_client, samples_dir=samples_dir)
        except (RuntimeError, ValueError, OSError) as exc:
            raise Stage2Error("ROUNDING_VERIFICATION_FAILED", str(exc)) from exc
        rounding_observed_rule = rounding_report.observed_rule
        rounding_comment_contradiction = rounding_report.comment_contradiction_confirmed

    total_cases = len(active_fixtures)
    failed_cases = total_cases - passed_count
    pass_rate = round(passed_count / total_cases, 4) if total_cases else 0.0

    coverage = compute_cobol_trace_coverage(
        module=module_upper,
        trace_events=all_trace_events,
        samples_dir=samples_dir,
    )

    rule_breakdown = [
        RuleValidationBreakdown(
            rule_id=rid,
            tested_cases=counts["tested"],
            passed_cases=counts["passed"],
            failed_cases=counts["failed"],
            pass_rate=round(counts["passed"] / counts["tested"], 4) if counts["tested"] else 0.0,
        )
        for rid, counts in rule_counts.items()
    ]

    return Stage2Outcome(
        module=module_upper,
        total_cases=total_cases,
        passed_cases=passed_count,
        failed_cases=failed_cases,
        rule_validation_pass_rate=pass_rate,
        mismatch_count=len(all_mismatch_flags),
        mismatch_flags=all_mismatch_flags,
        case_results=case_results,
        rule_breakdown=rule_breakdown,
        coverage=coverage,
        trace_events=all_trace_events,
        ledger_entry=ledger_entry,
        split_verified=split_verified,
        rounding_observed_rule=rounding_observed_rule,
        rounding_comment_contradiction=rounding_comment_contradiction,
    )
