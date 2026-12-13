"""C4 runtime trace normalizer (trace.jsonl) and exact COBOL file:line divergent-field mapper."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal, Mapping, Sequence

from backend.core.contracts import (
    FieldDiff,
    ParityResult,
    SourceLocation,
    TraceEvent,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"

_PROCEDURE_DIV_RE = re.compile(r"\bPROCEDURE\s+DIVISION\b", re.IGNORECASE)
_PARAGRAPH_HEADER_RE = re.compile(r"^\s{7}([A-Z0-9][A-Z0-9-]*)\.\s*$", re.IGNORECASE)
_TRACE_KV_LINE_RE = re.compile(r"\bLine\s*[:=]?\s*(\d+)", re.IGNORECASE)
_TRACE_KV_PROG_RE = re.compile(r"\bProgram(?:-Id)?\s*[:=]?\s*([A-Z0-9_-]+)", re.IGNORECASE)
_TRACE_KV_PARA_RE = re.compile(r"\b(?:Section(?:/Paragraph)?|Paragraph)\s*[:=]?\s*([A-Z0-9_-]+)", re.IGNORECASE)
_TRACE_KV_SRC_RE = re.compile(r"\bSource\s*[:=]?\s*['\"]?([^'\"\t\r\n]+)['\"]?", re.IGNORECASE)
_TRACE_COLON_RE = re.compile(
    r"^(?P<file>[^:\r\n]+):(?P<line>\d+):\s*(?:(?P<program>[A-Z0-9_-]+)\s*[: ]\s*)?(?P<paragraph>[A-Z0-9_-]+)?",
    re.IGNORECASE,
)
_COBOL_IDENT_RE = re.compile(r"\b[A-Z][A-Z0-9-]*\b")

# Map C3 report/channel field aliases to COBOL working-storage/report variables.
REPORT_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "INT-AMT": ("WS-RD-INT", "WS-INTEREST-AMOUNT"),
    "NEW-BAL": ("WS-RD-NEWBAL",),
    "BAL": ("WS-RD-BAL", "WS-PRINCIPAL", "ACCT-CURRENT-BAL"),
    "RATE": ("WS-RD-RATE", "WS-ANNUAL-RATE"),
    "CONV": ("WS-RD-CONV", "WS-DC-CONVENTION"),
    "DAYS": ("WS-RD-DAYS", "WS-DAYS-IN-PERIOD"),
    "TOTAL-INT-ACCRUED": ("WS-RT-TOTAL", "WS-TOTAL-INT-ACCRUED"),
    "ACCOUNTS-PROCESSED": ("WS-RT-COUNT", "WS-ACCTS-PROCESSED"),
    "RESULT": ("LS-RESULT-CODE",),
    "LS-RESULT-CODE": ("LS-RESULT-CODE",),
    "ERROR_CODE": ("LS-ERROR-CODE",),
    "LS-ERROR-CODE": ("LS-ERROR-CODE",),
    "ERROR_MESSAGE": ("LS-ERROR-MESSAGE",),
    "LS-ERROR-MESSAGE": ("LS-ERROR-MESSAGE",),
    "LS-INPUT-DATA": ("LS-INPUT-DATA",),
    "DISPLAY": ("DISPLAY", "LS-INPUT-DATA"),
    "STDOUT": ("DISPLAY", "LS-INPUT-DATA"),
}


@dataclass(frozen=True)
class NormalizedTraceRecord:
    """One normalized trace.jsonl line preserving raw evidence without inventing line numbers."""

    seq: int
    run_id: str
    case_id: str
    program: str
    paragraph: str | None
    file: str | None
    line: int | None
    statement: str | None
    raw: str
    metadata_complete: bool

    def to_json_line(self) -> str:
        payload = {
            "seq": self.seq,
            "run_id": self.run_id,
            "case_id": self.case_id,
            "program": self.program,
            "paragraph": self.paragraph,
            "file": self.file,
            "line": self.line,
            "statement": self.statement,
            "raw": self.raw,
            "metadata_complete": self.metadata_complete,
        }
        return json.dumps(payload, sort_keys=True)

    def to_trace_event(self) -> TraceEvent | None:
        if self.line is None or self.line < 1 or not self.file or not self.paragraph:
            return None
        return TraceEvent(
            seq=self.seq,
            program=self.program,
            paragraph=self.paragraph,
            file=self.file,
            line=self.line,
        )


@dataclass(frozen=True)
class NormalizedTraceBundle:
    """Output of trace normalization including JSONL lines, TraceEvents, and malformed stats."""

    records: tuple[NormalizedTraceRecord, ...]
    trace_events: tuple[TraceEvent, ...]
    jsonl_text: str
    malformed_count: int
    malformed_lines: tuple[str, ...]


@dataclass(frozen=True)
class CobolWriteSite:
    """Static write statement site inside a COBOL source file."""

    target: str
    file: str
    line: int
    end_line: int
    paragraph: str
    verb: str
    source_var: str | None
    statement_text: str


@dataclass(frozen=True)
class FieldAttributionResult:
    """C4 mapping result linking a divergent field to its last write SourceLocation."""

    field: str
    status: Literal["resolved", "unresolved"]
    evidence_kind: Literal["direct", "inferred", "none"]
    source: SourceLocation | None
    location_str: str | None
    write_chain: tuple[SourceLocation, ...]
    candidate_locations: tuple[SourceLocation, ...]
    supporting_records: tuple[NormalizedTraceRecord, ...]
    reason: str


def _normalize_filename(raw_file: str | None) -> str | None:
    if not raw_file:
        return None
    cleaned = raw_file.strip().strip("'\"")
    if not cleaned:
        return None
    name = PurePosixPath(cleaned.replace("\\", "/")).name
    return name or None


def _load_source_lines(module: str, samples_dir: Path) -> dict[str, list[str]]:
    module_upper = module.strip().upper()
    cbl_path = samples_dir / f"{module_upper}.cbl"
    sources: dict[str, list[str]] = {}
    if cbl_path.is_file():
        sources[cbl_path.name] = cbl_path.read_text(encoding="utf-8").splitlines()
    for cpy_path in sorted(samples_dir.glob("*.cpy")):
        sources[cpy_path.name] = cpy_path.read_text(encoding="utf-8").splitlines()
    return sources


def _lookup_statement(sources: Mapping[str, list[str]], file_name: str | None, line: int | None) -> str | None:
    if not file_name or line is None or line < 1:
        return None
    lines = sources.get(file_name)
    if not lines or line > len(lines):
        return None
    return lines[line - 1].strip()


def _parse_single_trace_line(raw_line: str) -> tuple[str | None, str | None, str | None, int | None] | None:
    """Return (program, paragraph, file, line) or None if malformed."""
    s = raw_line.strip()
    if not s:
        return None

    if s.startswith("{"):
        try:
            obj = json.loads(s)
            if isinstance(obj, dict) and ("program" in obj or "paragraph" in obj or "line" in obj):
                prog = str(obj["program"]).upper() if obj.get("program") else None
                para = str(obj["paragraph"]).upper() if obj.get("paragraph") else None
                fname = _normalize_filename(str(obj["file"])) if obj.get("file") else None
                raw_ln = obj.get("line")
                ln = int(raw_ln) if raw_ln is not None and int(raw_ln) >= 1 else None
                return prog, para, fname, ln
        except (json.JSONDecodeError, ValueError, TypeError):
            return None

    colon_match = _TRACE_COLON_RE.match(s)
    if colon_match:
        fname = _normalize_filename(colon_match.group("file"))
        ln = int(colon_match.group("line"))
        prog = colon_match.group("program").upper() if colon_match.group("program") else None
        para = colon_match.group("paragraph").upper() if colon_match.group("paragraph") else None
        return prog, para, fname, ln

    prog_match = _TRACE_KV_PROG_RE.search(s)
    para_match = _TRACE_KV_PARA_RE.search(s)
    src_match = _TRACE_KV_SRC_RE.search(s)
    num_match = _TRACE_KV_LINE_RE.search(s)

    if not (prog_match or para_match or src_match or num_match):
        return None

    prog = prog_match.group(1).upper() if prog_match else None
    para = para_match.group(1).upper() if para_match else None
    fname = _normalize_filename(src_match.group(1)) if src_match else None
    ln = int(num_match.group(1)) if num_match and int(num_match.group(1)) >= 1 else None
    return prog, para, fname, ln


def normalize_trace_to_jsonl(
    raw_trace: str,
    *,
    module: str = "INTCALC",
    run_id: str = "run-trace",
    case_id: str = "CASE-0000",
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    output_path: Path | None = None,
) -> NormalizedTraceBundle:
    """Normalize GnuCOBOL -ftrace/-ftraceall output into C4 trace.jsonl without fabricating line numbers."""
    sources = _load_source_lines(module, samples_dir)
    records: list[NormalizedTraceRecord] = []
    trace_events: list[TraceEvent] = []
    malformed_lines: list[str] = []
    sticky_file: str | None = None
    sticky_para: str | None = None
    sticky_prog: str | None = None

    for raw_line in raw_trace.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue

        # Handle GnuCOBOL 3.x standalone header lines ("Source: '...'" / "Program-Id: PROG").
        if stripped.lower().startswith("source:") and _TRACE_KV_LINE_RE.search(stripped) is None:
            src_only = _TRACE_KV_SRC_RE.search(stripped)
            if src_only:
                sticky_file = _normalize_filename(src_only.group(1))
                sticky_para = None
            continue
        if re.fullmatch(r"Program(?:-Id)?\s*[:=]\s*[A-Z0-9_-]+", stripped, re.IGNORECASE):
            prog_only = _TRACE_KV_PROG_RE.match(stripped)
            if prog_only:
                sticky_prog = prog_only.group(1).upper()
            continue

        parsed = _parse_single_trace_line(raw_line)
        if parsed is None:
            malformed_lines.append(raw_line)
            continue

        prog, para, fname, line_num = parsed
        if para is not None:
            sticky_para = para
        if fname is not None:
            sticky_file = fname
        elif line_num is not None and sticky_file is not None:
            fname = sticky_file
        if para is None and line_num is not None and sticky_para is not None:
            para = sticky_para

        prog_name = prog or sticky_prog or module.strip().upper()
        stmt = _lookup_statement(sources, fname, line_num)
        complete = bool(prog_name and para and fname and line_num is not None and line_num >= 1)

        rec = NormalizedTraceRecord(
            seq=len(records),
            run_id=run_id,
            case_id=case_id,
            program=prog_name,
            paragraph=para,
            file=fname,
            line=line_num,
            statement=stmt,
            raw=raw_line.rstrip("\r\n"),
            metadata_complete=complete,
        )
        records.append(rec)
        ev = rec.to_trace_event()
        if ev is not None:
            trace_events.append(ev)

    jsonl_text = "\n".join(rec.to_json_line() for rec in records) + ("\n" if records else "")
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(jsonl_text, encoding="utf-8")

    return NormalizedTraceBundle(
        records=tuple(records),
        trace_events=tuple(trace_events),
        jsonl_text=jsonl_text,
        malformed_count=len(malformed_lines),
        malformed_lines=tuple(malformed_lines),
    )


def parse_trace_jsonl(jsonl_text: str) -> list[NormalizedTraceRecord]:
    """Parse normalized trace.jsonl text back into NormalizedTraceRecord objects."""
    records: list[NormalizedTraceRecord] = []
    for line in jsonl_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        obj = json.loads(stripped)
        records.append(
            NormalizedTraceRecord(
                seq=int(obj["seq"]),
                run_id=str(obj.get("run_id", "")),
                case_id=str(obj.get("case_id", "")),
                program=str(obj.get("program", "")),
                paragraph=obj.get("paragraph"),
                file=obj.get("file"),
                line=int(obj["line"]) if obj.get("line") is not None else None,
                statement=obj.get("statement"),
                raw=str(obj.get("raw", "")),
                metadata_complete=bool(obj.get("metadata_complete", False)),
            )
        )
    return records


def _is_cobol_comment(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if len(line) >= 7 and line[6] in ("*", "/"):
        return True
    return stripped.startswith("*>") or stripped.startswith("*")


def _clean_ident(token: str) -> str:
    return re.sub(r"\(.*$", "", token.strip().upper().rstrip("."))


def _is_cobol_var(token: str) -> bool:
    cleaned = _clean_ident(token)
    if not cleaned or cleaned in ("ZEROS", "ZERO", "SPACES", "SPACE", "LOW-VALUES", "HIGH-VALUES", "ALL", "TRUE", "FALSE"):
        return False
    return bool(re.fullmatch(r"[A-Z][A-Z0-9-]*-[A-Z0-9-]+", cleaned))


def _record_write_site(
    writes: dict[str, list[CobolWriteSite]],
    *,
    target: str,
    file_name: str,
    start_line: int,
    end_line: int,
    paragraph: str,
    verb: str,
    source_var: str | None,
    statement_text: str,
) -> None:
    cleaned_target = _clean_ident(target)
    if cleaned_target != "DISPLAY" and not _is_cobol_var(cleaned_target):
        return
    writes.setdefault(cleaned_target, []).append(
        CobolWriteSite(
            target=cleaned_target,
            file=file_name,
            line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb=verb,
            source_var=source_var,
            statement_text=statement_text,
        )
    )


def _extract_writes_from_statement(
    stmt_text: str,
    *,
    file_name: str,
    start_line: int,
    end_line: int,
    paragraph: str,
    writes: dict[str, list[CobolWriteSite]],
) -> None:
    upper = re.sub(r"\s+", " ", stmt_text).strip().upper()
    if not upper:
        return

    comp_match = re.match(r"^COMPUTE\s+([A-Z0-9_-]+(?:\([^)]*\))?)\s*(?:ROUNDED\b[^=]*)?=", upper)
    if comp_match:
        _record_write_site(
            writes,
            target=comp_match.group(1),
            file_name=file_name,
            start_line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb="COMPUTE",
            source_var=None,
            statement_text=stmt_text,
        )
        return

    move_match = re.match(r"^MOVE\s+(.+?)\s+TO\s+(.+)$", upper)
    if move_match:
        src_raw = move_match.group(1).strip()
        src_var = _clean_ident(src_raw) if _is_cobol_var(src_raw) else None
        for tgt in move_match.group(2).split():
            _record_write_site(
                writes,
                target=tgt,
                file_name=file_name,
                start_line=start_line,
                end_line=end_line,
                paragraph=paragraph,
                verb="MOVE",
                source_var=src_var,
                statement_text=stmt_text,
            )
        return

    add_match = re.match(r"^ADD\s+.+?\s+(?:TO|GIVING)\s+(.+)$", upper)
    if add_match:
        for tgt in add_match.group(1).split():
            if tgt in ("GIVING", "ROUNDED"):
                continue
            _record_write_site(
                writes,
                target=tgt,
                file_name=file_name,
                start_line=start_line,
                end_line=end_line,
                paragraph=paragraph,
                verb="ADD",
                source_var=None,
                statement_text=stmt_text,
            )
        return

    sub_match = re.match(r"^SUBTRACT\s+.+?\s+(?:FROM|GIVING)\s+(.+)$", upper)
    if sub_match:
        for tgt in sub_match.group(1).split():
            _record_write_site(
                writes,
                target=tgt,
                file_name=file_name,
                start_line=start_line,
                end_line=end_line,
                paragraph=paragraph,
                verb="SUBTRACT",
                source_var=None,
                statement_text=stmt_text,
            )
        return

    giving_match = re.match(r"^(MULTIPLY|DIVIDE)\s+.+?\s+GIVING\s+([A-Z0-9_-]+)", upper)
    if giving_match:
        _record_write_site(
            writes,
            target=giving_match.group(2),
            file_name=file_name,
            start_line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb=giving_match.group(1),
            source_var=None,
            statement_text=stmt_text,
        )
        return

    write_match = re.match(r"^WRITE\s+([A-Z0-9_-]+)", upper)
    if write_match:
        _record_write_site(
            writes,
            target=write_match.group(1),
            file_name=file_name,
            start_line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb="WRITE",
            source_var=None,
            statement_text=stmt_text,
        )
        return

    string_match = re.match(r"^STRING\b.+\bINTO\s+([A-Z0-9_-]+)", upper)
    if string_match:
        _record_write_site(
            writes,
            target=string_match.group(1),
            file_name=file_name,
            start_line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb="STRING",
            source_var=None,
            statement_text=stmt_text,
        )
        return

    if re.match(r"^DISPLAY\b", upper):
        _record_write_site(
            writes,
            target="DISPLAY",
            file_name=file_name,
            start_line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb="DISPLAY",
            source_var=None,
            statement_text=stmt_text,
        )
        return

    set_match = re.match(r"^SET\s+([A-Z0-9_-]+)\s+TO\s+", upper)
    if set_match:
        _record_write_site(
            writes,
            target=set_match.group(1),
            file_name=file_name,
            start_line=start_line,
            end_line=end_line,
            paragraph=paragraph,
            verb="SET",
            source_var=None,
            statement_text=stmt_text,
        )


_VERB_START_RE = re.compile(
    r"^\s*(?:COMPUTE|MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|IF|ELSE|END-IF|EVALUATE|WHEN|END-EVALUATE|PERFORM|END-PERFORM|OPEN|CLOSE|READ|START|WRITE|DISPLAY|SET|STOP|GOBACK|EXIT|STRING)\b",
    re.IGNORECASE,
)


def index_cobol_writes(
    *,
    module: str = "INTCALC",
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
) -> dict[str, list[CobolWriteSite]]:
    """Index every COBOL variable write statement with exact 1-based start/end lines."""
    file_name = f"{module.strip().upper()}.cbl"
    cbl_path = samples_dir / file_name
    if not cbl_path.is_file():
        raise FileNotFoundError(f"COBOL source not found: {cbl_path}")

    lines = cbl_path.read_text(encoding="utf-8").splitlines()
    writes: dict[str, list[CobolWriteSite]] = {}
    in_procedure = False
    current_para = "MAIN"

    buf: list[str] = []
    buf_start: int | None = None
    buf_end: int | None = None

    def flush_stmt() -> None:
        nonlocal buf, buf_start, buf_end
        if buf and buf_start is not None and buf_end is not None:
            _extract_writes_from_statement(
                " ".join(buf),
                file_name=file_name,
                start_line=buf_start,
                end_line=buf_end,
                paragraph=current_para,
                writes=writes,
            )
        buf = []
        buf_start = None
        buf_end = None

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
            flush_stmt()
            current_para = para_match.group(1).upper()
            continue

        stripped = code_area.strip()
        if not stripped:
            continue
        if stripped == ".":
            flush_stmt()
            continue

        if _VERB_START_RE.match(stripped):
            flush_stmt()
            buf = [stripped.rstrip(".")]
            buf_start = line_no
            buf_end = line_no
        elif buf:
            buf.append(stripped.rstrip("."))
            buf_end = line_no

        if stripped.endswith("."):
            flush_stmt()

    flush_stmt()
    return writes


def _resolve_target_vars(field_name: str) -> tuple[str, ...]:
    upper = field_name.strip().upper()
    if upper in REPORT_FIELD_ALIASES:
        return REPORT_FIELD_ALIASES[upper]
    return (upper,)


def _find_last_write_for_var(
    var_name: str,
    *,
    writes: Mapping[str, list[CobolWriteSite]],
    trace_records: Sequence[NormalizedTraceRecord],
    max_trace_idx: int,
) -> tuple[CobolWriteSite | None, Literal["direct", "inferred", "none"], tuple[CobolWriteSite, ...], int, NormalizedTraceRecord | None]:
    sites = writes.get(var_name, [])
    if not sites or not trace_records:
        return None, "none", (), -1, None

    # 1. Direct line-level match in reverse execution order.
    for idx in range(min(max_trace_idx, len(trace_records) - 1), -1, -1):
        rec = trace_records[idx]
        if rec.line is None or not rec.file:
            continue
        for site in sites:
            if site.file.upper() == rec.file.upper() and site.line <= rec.line <= site.end_line:
                return site, "direct", (site,), idx, rec

    # 2. Inferred paragraph-level match ONLY when unambiguous within that executed paragraph.
    for idx in range(min(max_trace_idx, len(trace_records) - 1), -1, -1):
        rec = trace_records[idx]
        if not rec.paragraph:
            continue
        para_sites = [s for s in sites if s.paragraph == rec.paragraph.upper()]
        if len(para_sites) == 1:
            return para_sites[0], "inferred", (para_sites[0],), idx, rec
        if len(para_sites) > 1:
            return None, "inferred", tuple(para_sites), idx, rec

    return None, "none", (), -1, None


def map_divergent_field_to_source(
    *,
    field: str,
    trace_records: Sequence[NormalizedTraceRecord],
    module: str = "INTCALC",
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
    follow_copies: bool = True,
) -> FieldAttributionResult:
    """Map a divergent output field to the exact COBOL SourceLocation of its last write."""
    if not trace_records:
        return FieldAttributionResult(
            field=field,
            status="unresolved",
            evidence_kind="none",
            source=None,
            location_str=None,
            write_chain=(),
            candidate_locations=(),
            supporting_records=(),
            reason="No trace records available to establish last write.",
        )

    writes = index_cobol_writes(module=module, samples_dir=samples_dir)
    target_vars = _resolve_target_vars(field)

    chosen_site: CobolWriteSite | None = None
    evidence_kind: Literal["direct", "inferred", "none"] = "none"
    candidates: tuple[CobolWriteSite, ...] = ()
    last_idx = len(trace_records) - 1
    supporting: list[NormalizedTraceRecord] = []

    for var in target_vars:
        site, kind, cand_sites, hit_idx, hit_rec = _find_last_write_for_var(
            var,
            writes=writes,
            trace_records=trace_records,
            max_trace_idx=last_idx,
        )
        if site is not None:
            chosen_site = site
            evidence_kind = kind
            last_idx = hit_idx
            if hit_rec is not None:
                supporting.append(hit_rec)
            break
        if cand_sites:
            candidates = cand_sites
            evidence_kind = kind

    if chosen_site is None:
        cand_locs = tuple(SourceLocation(file=s.file, line=s.line) for s in candidates)
        reason = (
            f"Multiple conditional write sites for {field!r} in executed paragraph without line-level trace evidence."
            if cand_locs
            else f"No executed write to {field!r} found in runtime trace."
        )
        return FieldAttributionResult(
            field=field,
            status="unresolved",
            evidence_kind=evidence_kind,
            source=None,
            location_str=None,
            write_chain=(),
            candidate_locations=cand_locs,
            supporting_records=tuple(supporting),
            reason=reason,
        )

    chain_sites: list[CobolWriteSite] = [chosen_site]
    visited_vars = {chosen_site.target}
    cursor_site = chosen_site
    cursor_idx = last_idx

    while (
        follow_copies
        and cursor_site.verb == "MOVE"
        and cursor_site.source_var
        and cursor_site.source_var not in visited_vars
    ):
        visited_vars.add(cursor_site.source_var)
        up_site, up_kind, _up_cands, up_idx, up_rec = _find_last_write_for_var(
            cursor_site.source_var,
            writes=writes,
            trace_records=trace_records,
            max_trace_idx=cursor_idx,
        )
        if up_site is None:
            break
        chain_sites.append(up_site)
        if up_rec is not None:
            supporting.append(up_rec)
        if up_kind == "inferred":
            evidence_kind = "inferred"
        cursor_site = up_site
        cursor_idx = up_idx

    # Order write_chain chronologically: origin computation -> downstream MOVE copies.
    write_chain_locs = tuple(
        SourceLocation(file=s.file, line=s.line) for s in reversed(chain_sites)
    )
    origin_loc = write_chain_locs[0]
    return FieldAttributionResult(
        field=field,
        status="resolved",
        evidence_kind=evidence_kind,
        source=origin_loc,
        location_str=f"{origin_loc.file}:{origin_loc.line}",
        write_chain=write_chain_locs,
        candidate_locations=(origin_loc,),
        supporting_records=tuple(reversed(supporting)),
        reason=f"Last {evidence_kind} write attribution via {chain_sites[-1].verb} ({origin_loc.file}:{origin_loc.line}).",
    )


def annotate_parity_diffs_with_trace(
    parity: ParityResult,
    *,
    trace_records: Sequence[NormalizedTraceRecord],
    module: str = "INTCALC",
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
) -> ParityResult:
    """Attach trace-mapped legacy SourceLocation to each FieldDiff in a C3 ParityResult."""
    updated_diffs: list[FieldDiff] = []
    for diff in parity.diffs:
        attr = map_divergent_field_to_source(
            field=diff.field,
            trace_records=trace_records,
            module=module,
            samples_dir=samples_dir,
        )
        updated_diffs.append(
            diff.model_copy(
                update={
                    "legacy_source": attr.source if attr.status == "resolved" else diff.legacy_source
                }
            )
        )
    return parity.model_copy(update={"diffs": updated_diffs})
