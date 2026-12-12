"""Stage 1: Business-rule extraction from executable COBOL statements with static verification."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.core.contracts import (
    ExtractedRule,
    FaultMode,
    RuleCategory,
    SourceLineRange,
    TokenLedgerEntry,
)
from backend.core.gemini_client import GeminiClient
from backend.core.prompt_guard import (
    UNTRUSTED_DATA_SYSTEM_RULE,
    InjectionFlag,
    wrap_untrusted_sources,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"

_COPY_RE = re.compile(r"\bCOPY\s+([A-Z0-9_-]+)\s*\.", re.IGNORECASE)
_COBOL_SYMBOL_RE = re.compile(r"\b(?:[A-Z]{2,}(?:-[A-Z0-9]+)+|\d{4}-[A-Z0-9-]+)\b")
_BOILERPLATE_STATEMENTS = frozenset(
    {
        "GOBACK",
        "GOBACK.",
        "STOP RUN",
        "STOP RUN.",
        "EXIT",
        "EXIT.",
        "EXIT PARAGRAPH",
        "EXIT PARAGRAPH.",
        "CONTINUE",
        "CONTINUE.",
    }
)
_COBOL_VERBS = frozenset(
    {
        "ACCEPT",
        "ADD",
        "CALL",
        "CLOSE",
        "COMPUTE",
        "DISPLAY",
        "DIVIDE",
        "ELSE",
        "END-EVALUATE",
        "END-IF",
        "END-PERFORM",
        "EVALUATE",
        "EXIT",
        "GOBACK",
        "IF",
        "INITIALIZE",
        "INSPECT",
        "MOVE",
        "MULTIPLY",
        "OPEN",
        "PERFORM",
        "READ",
        "ROUNDED",
        "SET",
        "START",
        "STOP",
        "STRING",
        "SUBTRACT",
        "TALLYING",
        "UNTIL",
        "VARYING",
        "WHEN",
        "WRITE",
    }
)


class Stage1Error(Exception):
    """Structured Stage 1 error mapped to C9 ErrorEnvelope."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


@dataclass(frozen=True)
class Stage1Outcome:
    """Full Stage 1 result including rules, FinOps ledger entry, and prompt-injection flags."""

    rules: list[ExtractedRule]
    ledger_entry: TokenLedgerEntry
    injection_flags: list[InjectionFlag]
    fault_injected: bool


_COBOL_DATA_ITEM_RE = re.compile(
    r"^\s*(0[1-9]|[1-4]\d|66|77|88)\s+([A-Z][A-Z0-9-]*)(.*)$",
    re.IGNORECASE,
)
_PARAGRAPH_HEADER_RE = re.compile(r"^\s{7}([A-Z0-9][A-Z0-9-]*)\.\s*$", re.IGNORECASE)
_PROCEDURE_DIV_RE = re.compile(r"\bPROCEDURE\s+DIVISION\b", re.IGNORECASE)
_WORKING_STORAGE_RE = re.compile(r"\bWORKING-STORAGE\s+SECTION\b", re.IGNORECASE)
_LINKAGE_SECTION_RE = re.compile(r"\bLINKAGE\s+SECTION\b", re.IGNORECASE)
_FILE_SECTION_RE = re.compile(r"\bFILE\s+SECTION\b", re.IGNORECASE)
_PERFORM_SIMPLE_RE = re.compile(r"\bPERFORM\s+([A-Z0-9][A-Z0-9-]*)\b", re.IGNORECASE)
_STATEMENT_EXPLICIT_ID_RE = re.compile(
    r"\b(?:(?:WS|LS|ACCT|ERR|TXN|RPT)-[A-Z0-9-]+|\d{4}-[A-Z0-9-]+)\b"
)
_COBOL_KEYWORDS_IGNORE_PERFORM = frozenset({"UNTIL", "VARYING", "WITH", "TEST", "TIMES"})


@dataclass(frozen=True)
class StaticDataItem:
    """Statically declared COBOL field parsed from DATA DIVISION or a copybook."""

    name: str
    level: str
    section: str
    file: str
    line: int
    pic: str | None
    has_value: bool
    is_numeric: bool


@dataclass(frozen=True)
class StaticParagraphSummary:
    """Statically observed paragraph bounds, PERFORM targets, writes, and reads."""

    name: str
    file: str
    start_line: int
    end_line: int
    calls: tuple[str, ...]
    writes: tuple[str, ...]
    reads: tuple[str, ...]
    linkage_mutations: tuple[tuple[int, str], ...]
    loop_conditions: tuple[str, ...]


@dataclass(frozen=True)
class StaticCobolFacts:
    """Deterministic static analysis across a COBOL program and its loaded copybooks."""

    data_items: dict[str, StaticDataItem]
    paragraphs: dict[str, StaticParagraphSummary]
    missing_copybooks: tuple[str, ...]
    ws_uninitialized_numeric: tuple[str, ...]
    ws_uninitialized_callee_risks: tuple[dict[str, Any], ...]
    linkage_mutations: tuple[dict[str, Any], ...]


def load_module_sources(module: str, samples_dir: Path | None = None) -> dict[str, list[str]]:
    """Read pinned <MODULE>.cbl and referenced .cpy copybooks read-only (including nested COPY)."""
    base_dir = samples_dir or DEFAULT_SAMPLES_DIR
    module_upper = module.strip().upper()
    main_name = f"{module_upper}.cbl"
    main_path = base_dir / main_name
    if not main_path.is_file():
        raise Stage1Error("MODULE_NOT_FOUND", f"COBOL source '{main_name}' not found.")

    main_lines = main_path.read_text(encoding="utf-8").splitlines()
    sources: dict[str, list[str]] = {main_name: main_lines}
    queue = [main_lines]

    while queue:
        cur_lines = queue.pop(0)
        for line in cur_lines:
            if _is_cobol_comment(line):
                continue
            match = _COPY_RE.search(line)
            if match:
                copy_name = f"{match.group(1).upper()}.cpy"
                copy_path = base_dir / copy_name
                if copy_path.is_file() and copy_name not in sources:
                    copy_lines = copy_path.read_text(encoding="utf-8").splitlines()
                    sources[copy_name] = copy_lines
                    queue.append(copy_lines)
    return sources


def _is_cobol_comment(line: str) -> bool:
    """Return True if a COBOL line is blank or a comment (col 7 *// or inline *>)."""
    stripped = line.strip()
    if not stripped:
        return True
    if len(line) >= 7 and line[6] in ("*", "/"):
        return True
    if stripped.startswith("*>") or stripped.startswith("*"):
        return True
    return False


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


def _is_boilerplate_rule(statement: str) -> bool:
    cleaned = re.sub(r"\s+", " ", statement.strip()).upper()
    if cleaned in _BOILERPLATE_STATEMENTS:
        return True
    if re.fullmatch(r"(?:END-IF|END-EVALUATE|END-PERFORM)\.?$", cleaned):
        return True
    return False


def _detect_comment_contradictions(
    ranges: list[SourceLineRange],
    sources: dict[str, list[str]],
) -> tuple[list[str], list[str]]:
    """Flag comment-vs-code contradictions such as banker's rounding comments paired with bare ROUNDED."""
    flags: list[str] = []
    claims: list[str] = []

    for r in ranges:
        file_lines = sources.get(r.file)
        if file_lines is None or r.start < 1 or r.end > len(file_lines):
            continue

        window_start = max(1, r.start - 15)
        window_end = min(len(file_lines), r.end + 5)
        window_lines = file_lines[window_start - 1 : window_end]
        exec_slice = [
            file_lines[idx]
            for idx in range(r.start - 1, r.end)
            if not _is_cobol_comment(file_lines[idx])
        ]
        has_bare_rounded = any(
            re.search(r"\bROUNDED\b", ln, re.IGNORECASE)
            and not re.search(r"\bNEAREST-EVEN\b", ln, re.IGNORECASE)
            for ln in exec_slice
        )
        if not has_bare_rounded:
            continue

        comment_text = " ".join(
            ln.lstrip(" *>/").strip() for ln in window_lines if _is_cobol_comment(ln) and ln.strip()
        )
        if re.search(r"banker'?s\s+rounding|round\s+half\s+to\s+even", comment_text, re.IGNORECASE):
            flag = "comment_contradicts_code:rounded_half_away_from_zero"
            if flag not in flags:
                flags.append(flag)
            claims.append(
                "Comment claims banker's rounding (half to even), whereas bare COBOL ROUNDED rounds half away from zero."
            )
    return flags, claims


def analyze_cobol_static_facts(sources: dict[str, list[str]]) -> StaticCobolFacts:
    """Extract static declarations, COPY status, LINKAGE writes, and PERFORM dependencies without claiming runtime verification."""
    data_items: dict[str, StaticDataItem] = {}
    missing_copybooks: list[str] = []

    for fname, file_lines in sources.items():
        section = "COPYBOOK" if fname.upper().endswith(".CPY") else "DATA"
        in_proc = False
        for line_no, raw in enumerate(file_lines, start=1):
            if _is_cobol_comment(raw):
                continue
            code = raw[:72]
            if _PROCEDURE_DIV_RE.search(code):
                in_proc = True
                continue
            if in_proc:
                continue
            copy_m = _COPY_RE.search(code)
            if copy_m:
                cpy = f"{copy_m.group(1).upper()}.cpy"
                if cpy not in sources and cpy not in missing_copybooks:
                    missing_copybooks.append(cpy)
            if _WORKING_STORAGE_RE.search(code):
                section = "WORKING-STORAGE"
                continue
            if _LINKAGE_SECTION_RE.search(code):
                section = "LINKAGE"
                continue
            if _FILE_SECTION_RE.search(code):
                section = "FILE"
                continue

            item_m = _COBOL_DATA_ITEM_RE.match(code)
            if not item_m:
                continue
            level, name, rest = item_m.group(1), item_m.group(2).upper(), item_m.group(3).upper()
            if name == "FILLER":
                continue
            # Look ahead 1 line in case PIC or VALUE wraps to next line.
            combined_rest = rest
            if line_no < len(file_lines) and not _is_cobol_comment(file_lines[line_no]):
                next_code = file_lines[line_no][:72].strip().upper()
                if not _COBOL_DATA_ITEM_RE.match(file_lines[line_no][:72]):
                    combined_rest = f"{rest} {next_code}"
            pic_m = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?([0-9SXAVZ$*,.\-+()/]+)", combined_rest)
            pic_raw = pic_m.group(1).rstrip(".") if pic_m else None
            has_value = bool(re.search(r"\bVALUES?\b", combined_rest))
            is_numeric = bool(pic_raw and ("9" in pic_raw) and ("X" not in pic_raw))
            if name not in data_items:
                data_items[name] = StaticDataItem(
                    name=name,
                    level=level,
                    section=section,
                    file=fname,
                    line=line_no,
                    pic=pic_raw,
                    has_value=has_value,
                    is_numeric=is_numeric,
                )

    paragraphs: dict[str, StaticParagraphSummary] = {}
    all_linkage_mutations: list[dict[str, Any]] = []
    main_files = [fn for fn in sources if fn.upper().endswith((".CBL", ".COB"))]

    for fname in main_files:
        file_lines = sources[fname]
        in_proc = False
        cur_para: str | None = None
        para_start = 1
        cur_calls: list[str] = []
        cur_writes: list[str] = []
        cur_reads: list[str] = []
        cur_ls_muts: list[tuple[int, str]] = []
        cur_loops: list[str] = []
        last_line = len(file_lines)

        def flush_para(end_ln: int) -> None:
            if cur_para is None:
                return
            paragraphs[cur_para] = StaticParagraphSummary(
                name=cur_para,
                file=fname,
                start_line=para_start,
                end_line=max(para_start, end_ln),
                calls=tuple(dict.fromkeys(cur_calls)),
                writes=tuple(dict.fromkeys(cur_writes)),
                reads=tuple(dict.fromkeys(cur_reads)),
                linkage_mutations=tuple(cur_ls_muts),
                loop_conditions=tuple(dict.fromkeys(cur_loops)),
            )

        for line_no, raw in enumerate(file_lines, start=1):
            if _is_cobol_comment(raw):
                continue
            code = raw[:72].rstrip()
            if not in_proc:
                if _PROCEDURE_DIV_RE.search(code):
                    in_proc = True
                continue
            para_m = _PARAGRAPH_HEADER_RE.match(code)
            if para_m:
                flush_para(line_no - 1)
                cur_para = para_m.group(1).upper()
                para_start = line_no
                cur_calls, cur_writes, cur_reads, cur_ls_muts, cur_loops = [], [], [], [], []
                continue
            if cur_para is None:
                continue

            upper = re.sub(r"\s+", " ", code).strip().upper()
            perf_m = _PERFORM_SIMPLE_RE.search(upper)
            if perf_m:
                tgt = perf_m.group(1).upper()
                if tgt not in _COBOL_KEYWORDS_IGNORE_PERFORM:
                    cur_calls.append(tgt)
            if re.search(r"\bPERFORM\b.*\b(?:VARYING|UNTIL)\b", upper) or upper.startswith(("UNTIL ", "FROM ")):
                cur_loops.append(f"{fname}:{line_no}: {upper}")

            # Identify written targets and read symbols.
            line_writes: list[str] = []
            move_m = re.search(r"\bMOVE\s+(.+?)\s+TO\s+([A-Z0-9_-]+(?:\s+[A-Z0-9_-]+)*)", upper)
            if move_m:
                for tok in move_m.group(2).split():
                    base = tok.split("(")[0].rstrip(".")
                    if base in data_items or base.startswith(("WS-", "LS-", "ACCT-")):
                        line_writes.append(base)
            for pattern in (
                r"\bCOMPUTE\s+([A-Z0-9_-]+)",
                r"\b(?:ADD|SUBTRACT)\s+.+?\s+(?:TO|GIVING|FROM)\s+([A-Z0-9_-]+)",
                r"\bSTRING\b.+\bINTO\s+([A-Z0-9_-]+)",
                r"\bINITIALIZE\s+([A-Z0-9_-]+)",
            ):
                m = re.search(pattern, upper)
                if m:
                    line_writes.append(m.group(1).split("(")[0].rstrip("."))
            for w in line_writes:
                cur_writes.append(w)
                item = data_items.get(w)
                if (item and item.section == "LINKAGE") or w.startswith("LS-"):
                    cur_ls_muts.append((line_no, w))
                    all_linkage_mutations.append(
                        {"file": fname, "line": line_no, "paragraph": cur_para, "target": w, "statement": upper}
                    )

            for sym in _COBOL_SYMBOL_RE.findall(upper):
                base_sym = sym.split("(")[0]
                if base_sym not in line_writes:
                    cur_reads.append(base_sym)

        flush_para(last_line)

    ws_uninit_numeric = tuple(
        sorted(
            name
            for name, item in data_items.items()
            if item.section == "WORKING-STORAGE" and item.is_numeric and not item.has_value and item.pic is not None
        )
    )
    ws_uninit_set = set(ws_uninit_numeric)

    ws_callee_risks: list[dict[str, Any]] = []
    for caller in paragraphs.values():
        for callee_name in caller.calls:
            callee = paragraphs.get(callee_name)
            if callee is None:
                continue
            for var_name in callee.reads:
                if (
                    var_name in ws_uninit_set
                    and var_name not in callee.writes
                    and var_name not in caller.writes
                ):
                    other_writers = sorted(
                        p.name for p in paragraphs.values() if var_name in p.writes and p.name != caller.name
                    )
                    if other_writers:
                        ws_callee_risks.append(
                            {
                                "caller": caller.name,
                                "caller_file": caller.file,
                                "caller_start": caller.start_line,
                                "caller_end": caller.end_line,
                                "callee": callee.name,
                                "variable": var_name,
                                "other_writers": other_writers,
                            }
                        )

    return StaticCobolFacts(
        data_items=data_items,
        paragraphs=paragraphs,
        missing_copybooks=tuple(missing_copybooks),
        ws_uninitialized_numeric=ws_uninit_numeric,
        ws_uninitialized_callee_risks=tuple(ws_callee_risks),
        linkage_mutations=tuple(all_linkage_mutations),
    )


def verify_rule_static(
    ranges: list[SourceLineRange],
    sources: dict[str, list[str]],
    *,
    statement: str = "",
    facts: StaticCobolFacts | None = None,
) -> tuple[list[str], bool, list[str]]:
    """Verify 1-based physical line ranges point to executable COBOL statements & check copybook/static grounding."""
    if not ranges:
        return [], False, ["missing_line_ranges"]

    resolved_facts = facts or analyze_cobol_static_facts(sources)
    symbols: set[str] = set()
    extra_flags: list[str] = []
    all_ranges_valid = True

    if resolved_facts.missing_copybooks:
        for cpy in resolved_facts.missing_copybooks:
            extra_flags.append(f"missing_copybook:{cpy}")

    # Collect paragraph & copybook symbols available in or called from the cited ranges.
    called_paragraph_symbols: set[str] = set()

    for r in ranges:
        file_lines = sources.get(r.file)
        if file_lines is None:
            all_ranges_valid = False
            extra_flags.append(f"unknown_file:{r.file}")
            continue
        if r.start < 1 or r.end > len(file_lines):
            all_ranges_valid = False
            extra_flags.append(f"line_out_of_bounds:{r.file}:{r.start}-{r.end}")
            continue

        exec_lines = [
            file_lines[idx]
            for idx in range(r.start - 1, r.end)
            if not _is_cobol_comment(file_lines[idx])
        ]
        if not exec_lines:
            all_ranges_valid = False
            extra_flags.append(f"comment_or_blank_only:{r.file}:{r.start}-{r.end}")
            continue

        for exec_line in exec_lines:
            upper_line = exec_line.upper()
            for sym in _COBOL_SYMBOL_RE.findall(upper_line):
                symbols.add(sym)
                # Track referenced copybook declarations.
                decl = resolved_facts.data_items.get(sym)
                if decl and decl.file.upper().endswith(".CPY"):
                    symbols.add(f"{decl.file}:{sym}")
            for token in re.findall(r"[A-Z][A-Z0-9-]*", upper_line):
                if token in _COBOL_VERBS:
                    symbols.add(token)
            perf_m = _PERFORM_SIMPLE_RE.search(upper_line)
            if perf_m:
                tgt = perf_m.group(1).upper()
                if tgt in resolved_facts.paragraphs:
                    called_paragraph_symbols.add(tgt)
                    callee = resolved_facts.paragraphs[tgt]
                    called_paragraph_symbols.update(callee.reads)
                    called_paragraph_symbols.update(callee.writes)

        # Attach statically observed LINKAGE mutation / uninitialized WS dependency flags for cited range.
        for mut in resolved_facts.linkage_mutations:
            if mut["file"] == r.file and r.start <= mut["line"] <= r.end:
                flag = f"static_linkage_mutation:{mut['target']}"
                if flag not in extra_flags:
                    extra_flags.append(flag)

        for risk in resolved_facts.ws_uninitialized_callee_risks:
            if (
                risk["caller_file"] == r.file
                and not (r.end < risk["caller_start"] or r.start > risk["caller_end"])
            ):
                flag = f"static_ws_no_value_dependency:{risk['variable']}->{risk['callee']}"
                if flag not in extra_flags:
                    extra_flags.append(flag)

    # Verify any explicit COBOL identifiers (WS-/LS-/ACCT-/ERR-/NNNN-*) named in the rule statement
    # actually align with cited lines, called paragraphs, or copybook/data declarations cited therein.
    if statement:
        cited_upper_text = " ".join(
            sources[r.file][idx].upper()
            for r in ranges
            if r.file in sources and 1 <= r.start <= r.end <= len(sources[r.file])
            for idx in range(r.start - 1, r.end)
        )
        for stmt_id in _STATEMENT_EXPLICIT_ID_RE.findall(statement.upper()):
            if (
                stmt_id not in symbols
                and stmt_id not in called_paragraph_symbols
                and stmt_id not in cited_upper_text
            ):
                all_ranges_valid = False
                extra_flags.append(f"statement_identifier_ungrounded:{stmt_id}")

    sorted_symbols = sorted(symbols)
    static_verified = all_ranges_valid and len(sorted_symbols) > 0
    if all_ranges_valid and not sorted_symbols:
        extra_flags.append("no_executable_symbols_found")
    return sorted_symbols, static_verified, extra_flags


def _extract_pic9_string_sites(
    facts: StaticCobolFacts,
    sources: dict[str, list[str]],
) -> list[str]:
    """Identify PROCEDURE DIVISION STRING/DISPLAY statements formatting unsigned PIC 9(n) fields."""
    sites: list[str] = []
    main_files = [fn for fn in sources if fn.upper().endswith((".CBL", ".COB"))]
    for fname in main_files:
        in_proc = False
        active_verb: str | None = None
        site_line = 0
        buf: list[str] = []

        def flush_site() -> None:
            nonlocal active_verb, buf
            if active_verb is None or not buf:
                active_verb = None
                buf = []
                return
            joined = " ".join(buf)
            expr = re.split(r"\bINTO\b", joined, maxsplit=1)[0] if active_verb == "STRING" else joined
            hints: list[str] = []
            seen: set[str] = set()
            for sym in _COBOL_SYMBOL_RE.findall(expr):
                base = sym.split("(")[0]
                if base in seen:
                    continue
                seen.add(base)
                item = facts.data_items.get(base)
                if item and item.pic:
                    m_w = re.fullmatch(r"9\((\d+)\)", item.pic.upper())
                    if m_w:
                        width = int(m_w.group(1))
                        hints.append(f"{base} (PIC {item.pic} -> String.format(\"%0{width}d\", ...))")
            if hints:
                sites.append(f"- {fname}:{site_line} {active_verb}: " + ", ".join(hints))
            active_verb = None
            buf = []

        for line_no, raw in enumerate(sources[fname], start=1):
            if _is_cobol_comment(raw):
                continue
            code = raw[:72].rstrip()
            if not in_proc:
                if _PROCEDURE_DIV_RE.search(code):
                    in_proc = True
                continue
            upper = re.sub(r"\s+", " ", code).strip().upper()
            if not upper:
                continue
            verb_m = re.match(r"^(STRING|DISPLAY)\b", upper)
            if verb_m:
                flush_site()
                active_verb = verb_m.group(1)
                site_line = line_no
                buf = [upper.rstrip(".")]
            elif active_verb is not None:
                if _PARAGRAPH_HEADER_RE.match(code) or re.match(
                    r"^(MOVE|COMPUTE|IF|ELSE|END-IF|PERFORM|ADD|SUBTRACT|MULTIPLY|DIVIDE|SET|STOP|GOBACK|EVALUATE|WHEN|WRITE|OPEN|CLOSE|READ)\b",
                    upper,
                ):
                    flush_site()
                    continue
                buf.append(upper.rstrip("."))
            if active_verb is not None and upper.endswith("."):
                flush_site()
        flush_site()
    return sites


def format_static_pic_summary(
    facts: StaticCobolFacts,
    sources: dict[str, list[str]] | None = None,
) -> str:
    """Format statically declared DATA DIVISION PIC widths cleanly for prompt grounding."""
    pic_entries = [
        f"- {item.name}: PIC {item.pic} ({item.file}:{item.line}, {item.section}"
        f"{', VALUE' if item.has_value else ', no VALUE'})"
        for item in facts.data_items.values()
        if item.pic
    ]
    sections: list[str] = []
    if sources:
        sites = _extract_pic9_string_sites(facts, sources)
        if sites:
            sections.append(
                "PROCEDURE DIVISION STRING/DISPLAY Unsigned PIC 9(n) Formatting Sites:\n"
                + "\n".join(sites)
            )
    if pic_entries:
        sections.append("Static DATA DIVISION PIC Table (from COBOL source/copybooks):\n" + "\n".join(pic_entries))
    return "\n\n".join(sections)


def _format_static_facts_context(facts: StaticCobolFacts) -> str:
    """Summarize deterministic static COBOL facts for Stage 1 prompt grounding (non-authoritative helper context)."""
    lines: list[str] = ["Static COBOL Structure Summary (statically observed from source + copybooks):"]
    cpy_files = sorted({item.file for item in facts.data_items.values() if item.file.upper().endswith(".CPY")})
    lines.append(f"- Loaded copybook declarations from: {', '.join(cpy_files) if cpy_files else 'none'}")
    if facts.ws_uninitialized_numeric:
        preview = ", ".join(facts.ws_uninitialized_numeric[:15])
        lines.append(f"- WORKING-STORAGE numeric items without VALUE clause: {preview}")
    if facts.ws_uninitialized_callee_risks:
        for risk in facts.ws_uninitialized_callee_risks[:6]:
            lines.append(
                f"- Cross-paragraph static dependency: {risk['caller']} PERFORMs {risk['callee']}, "
                f"which reads WORKING-STORAGE {risk['variable']} (no VALUE clause; written only in {', '.join(risk['other_writers'])})"
            )
    if facts.linkage_mutations:
        muts = ", ".join(f"{m['file']}:{m['line']} {m['target']}" for m in facts.linkage_mutations[:8])
        lines.append(f"- Static LINKAGE mutations: {muts}")
    loop_paras = [
        f"{p.name} ({len(p.loop_conditions)} loop header(s))"
        for p in facts.paragraphs.values()
        if p.loop_conditions
    ]
    if loop_paras:
        lines.append(f"- Paragraphs with PERFORM loop conditions: {', '.join(loop_paras)}")
    fixed_num = [
        f"{item.name} (PIC {item.pic})"
        for item in facts.data_items.values()
        if item.pic and item.is_numeric
    ]
    if fixed_num:
        lines.append(f"- Numeric DATA DIVISION PIC declarations: {', '.join(fixed_num[:25])}")
    return "\n".join(lines)


def _format_stage1_prompt(
    module: str,
    wrapped_sources: str,
    facts: StaticCobolFacts | None = None,
) -> str:
    intcalc_guidance = ""
    if module == "INTCALC":
        intcalc_guidance = (
            "Module-specific focus for INTCALC.cbl:\n"
            "- Extract day-count convention selection rules (ACT/360 for MONEY-MARKET/CD, ACT/365 for CHECKING/SAVINGS/OTHER, 30/360 for LOAN/MORTGAGE) and the US 30/360 day-count adjustment formula.\n"
            "- Extract ROUNDED arithmetic vs unrounded truncation rules (e.g., COMPUTE ... ROUNDED vs unrounded COMPUTE).\n"
            "- Extract system date usage (FUNCTION CURRENT-DATE) for interest period end date.\n"
            "- Explicitly check lines 354-357: the comment claims banker's rounding (half to even), whereas bare COBOL ROUNDED rounds half away from zero. Treat executable code as the specification and mark the comment claim as contradicted in comment_claims and risk_flags.\n\n"
        )
    static_context = f"{_format_static_facts_context(facts)}\n\n" if facts is not None else ""

    return (
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n\n"
        f"You are analyzing legacy COBOL module {module}.\n"
        "Extract business rules (concise, plain-English) strictly from EXECUTABLE COBOL STATEMENTS.\n"
        "Record statically observed WORKING-STORAGE initializations/VALUE clauses, MOVE/COMPUTE assignments, PERFORM boundaries, loop termination conditions, mutations to WORKING-STORAGE or LINKAGE fields prior to later PERFORM/DISPLAY statements, COPY copybook declarations, and explicit PIC/SIGN/USAGE output-formatting clauses.\n"
        "Explicitly distinguish statically observed initialization and assignments in the source from inferred runtime execution behaviour (record inferred consequences separately in comment_claims or risk_flags without claiming runtime data-flow verification from static source alone).\n"
        "Skip boilerplate control-flow statements (such as GOBACK, STOP RUN, EXIT, EXIT PARAGRAPH, CONTINUE, or banner DISPLAY headers) unless they implement domain status/error logic.\n"
        "Treat COBOL comments (* or *>) ONLY as unverified claims to verify (record them in comment_claims), NEVER as ground truth. If a comment contradicts executable code, treat the executable code as the spec and flag the contradiction.\n"
        "Do NOT mint rule IDs (no R-... IDs); the backend assigns IDs.\n"
        "Cite exact 1-based physical line ranges using the line numbers shown below (including .cpy copybook files where relevant).\n"
        f"{intcalc_guidance}"
        f"{static_context}"
        "Return ONLY valid JSON of the form:\n"
        '{"rules": [{"statement": "Concise plain-English business rule...", "category": "rounding|daycount|validation|tiering|status|io", '
        '"lines": [{"file": "...", "start": 1, "end": 1}], '
        '"risk_flags": ["..."], "comment_claims": ["..."]}]}\n\n'
        f"{wrapped_sources}"
    )


def extract_rules_detailed(
    *,
    module: str,
    run_id: str,
    gemini_client: GeminiClient,
    samples_dir: Path | None = None,
    fault: str | FaultMode | None = None,
) -> Stage1Outcome:
    """Run Stage 1 with prompt-injection guard, boilerplate filtering, and static verification."""
    module_upper = module.strip().upper()
    sources = load_module_sources(module_upper, samples_dir=samples_dir)
    static_facts = analyze_cobol_static_facts(sources)
    wrapped_sources, injection_flags, fault_injected = wrap_untrusted_sources(
        sources, numbered=True, fault=fault
    )
    prompt = _format_stage1_prompt(module_upper, wrapped_sources, facts=static_facts)

    # Pass non-prompt_injection faults to GeminiClient; prompt_injection is handled at prompt guard layer.
    client_fault = None if fault_injected else fault
    call_result = gemini_client.generate(
        run_id=run_id,
        feature="stage1",
        prompt=prompt,
        fault=client_fault,
    )

    try:
        parsed = json.loads(_strip_json_fences(call_result.text))
    except json.JSONDecodeError as exc:
        raise Stage1Error("STAGE1_BAD_JSON", f"Stage 1 Gemini output was not valid JSON: {exc}") from exc

    raw_rules: list[dict[str, Any]] = parsed.get("rules", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_rules, list):
        raise Stage1Error("STAGE1_INVALID_SCHEMA", "Stage 1 output 'rules' field must be a list.")

    extracted: list[ExtractedRule] = []
    rule_seq = 0
    for item in raw_rules:
        if not isinstance(item, dict):
            continue
        statement = str(item.get("statement", "")).strip()
        if not statement or _is_boilerplate_rule(statement):
            continue

        rule_seq += 1
        rule_id = f"R-{module_upper}-{rule_seq:03d}"
        raw_lines = item.get("lines") or item.get("source_lines") or []
        line_ranges = [SourceLineRange.model_validate(lr) for lr in raw_lines]
        category_raw = str(item.get("category", "validation")).strip().lower()
        try:
            category = RuleCategory(category_raw)
        except ValueError:
            category = RuleCategory.VALIDATION

        verified_symbols, static_verified, extra_flags = verify_rule_static(
            line_ranges,
            sources,
            statement=statement,
            facts=static_facts,
        )
        contra_flags, contra_claims = _detect_comment_contradictions(line_ranges, sources)

        risk_flags = list(dict.fromkeys([str(f) for f in item.get("risk_flags", [])] + extra_flags + contra_flags))
        comment_claims = list(dict.fromkeys([str(c) for c in item.get("comment_claims", [])] + contra_claims))

        extracted.append(
            ExtractedRule(
                rule_id=rule_id,
                module=module_upper,
                statement=statement,
                category=category,
                lines=line_ranges,
                risk_flags=risk_flags,
                comment_claims=comment_claims,
                verified_symbols=verified_symbols,
                static_verified=static_verified,
            )
        )

    return Stage1Outcome(
        rules=extracted,
        ledger_entry=call_result.ledger_entry,
        injection_flags=injection_flags,
        fault_injected=fault_injected,
    )


def extract_rules(
    *,
    module: str,
    run_id: str,
    gemini_client: GeminiClient,
    samples_dir: Path | None = None,
    fault: str | FaultMode | None = None,
) -> tuple[list[ExtractedRule], TokenLedgerEntry]:
    """Run Stage 1 rule extraction and static 1-based line/symbol verification."""
    outcome = extract_rules_detailed(
        module=module,
        run_id=run_id,
        gemini_client=gemini_client,
        samples_dir=samples_dir,
        fault=fault,
    )
    return outcome.rules, outcome.ledger_entry
