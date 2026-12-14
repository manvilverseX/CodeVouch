"""Split translated Java into method-level ChangeUnits with checked COBOL paragraph links."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from backend.core.contracts import (
    ChangeReviewState,
    ChangeUnit,
    ExtractedRule,
    FieldDiff,
    ParityResult,
    SourceLineRange,
)

_PARAGRAPH_RE = re.compile(r"^ {0,7}([A-Z0-9][A-Z0-9-]*)\.\s*(?:\*>.*)?$")
_COBOL_MARKER_RE = re.compile(r"//[ \t]*@cobol[ \t]+([A-Za-z0-9_, \t-]+)")
_SKIP_HEADERS = frozenset(
    {
        "IDENTIFICATION",
        "ENVIRONMENT",
        "DATA",
        "PROCEDURE",
        "CONFIGURATION",
        "INPUT-OUTPUT",
        "FILE",
        "WORKING-STORAGE",
        "LOCAL-STORAGE",
        "LINKAGE",
        "REPORT",
        "SCREEN",
        "EXIT",
    }
)


@dataclass(frozen=True)
class CobolParagraph:
    name: str
    file: str
    start: int
    end: int


@dataclass
class JavaMethodSlice:
    title: str
    start_idx: int
    end_idx: int
    start_line: int
    end_line: int
    java_code: str
    cobol_markers: list[str] = field(default_factory=list)


def parse_cobol_paragraphs(cobol_source: str | list[str], cobol_file: str) -> dict[str, CobolParagraph]:
    """Parse 1-based physical paragraph ranges from PROCEDURE DIVISION onward."""
    lines = cobol_source if isinstance(cobol_source, list) else cobol_source.splitlines()
    in_procedure = False
    headers: list[tuple[str, int]] = []

    for lineno, raw in enumerate(lines, start=1):
        if len(raw) >= 7 and raw[6] in ("*", "/"):
            continue
        stripped = raw.strip()
        if not stripped:
            continue
        upper = stripped.upper()
        if not in_procedure:
            if "PROCEDURE DIVISION" in upper:
                in_procedure = True
            continue
        if upper.endswith(" SECTION.") or " DIVISION." in upper:
            continue
        # Strip fixed-format sequence area (cols 1-6) if present
        code_area = raw[6:] if len(raw) > 6 and raw[:6].isdigit() else raw
        m = _PARAGRAPH_RE.match(code_area.upper())
        if not m:
            continue
        name = m.group(1)
        if name in _SKIP_HEADERS or name.startswith("END-"):
            continue
        headers.append((name, lineno))

    paragraphs: dict[str, CobolParagraph] = {}
    total_lines = len(lines)
    for idx, (name, start) in enumerate(headers):
        end = headers[idx + 1][1] - 1 if idx + 1 < len(headers) else total_lines
        if end < start:
            end = start
        paragraphs[name] = CobolParagraph(name=name, file=cobol_file, start=start, end=end)
    return paragraphs


def _scan_java_structure(java_code: str) -> list[tuple[int, int, str, list[str]]]:
    """Return raw method spans (start_idx, end_idx, title, cobol_markers) inside the top-level class."""
    n = len(java_code)
    i = 0
    depth = 0
    in_line_comment = False
    in_block_comment = False
    in_string = False
    in_text_block = False
    in_char = False

    class_body_start = -1
    member_start = -1
    spans: list[tuple[int, int, str, list[str]]] = []

    while i < n:
        ch = java_code[i]
        nxt = java_code[i : i + 2]
        nxt3 = java_code[i : i + 3]

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if nxt == "*/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue
        if in_text_block:
            if nxt3 == '"""':
                in_text_block = False
                i += 3
            elif ch == "\\":
                i += 2
            else:
                i += 1
            continue
        if in_string:
            if ch == "\\":
                i += 2
            elif ch == '"':
                in_string = False
                i += 1
            else:
                i += 1
            continue
        if in_char:
            if ch == "\\":
                i += 2
            elif ch == "'":
                in_char = False
                i += 1
            else:
                i += 1
            continue

        if nxt == "//":
            in_line_comment = True
            i += 2
            continue
        if nxt == "/*":
            in_block_comment = True
            i += 2
            continue
        if nxt3 == '"""':
            in_text_block = True
            i += 3
            continue
        if ch == '"':
            in_string = True
            i += 1
            continue
        if ch == "'":
            in_char = True
            i += 1
            continue

        if ch == "{":
            if depth == 0:
                class_body_start = i + 1
                member_start = i + 1
            elif depth == 1 and member_start == -1:
                member_start = i
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
            if depth == 1 and member_start != -1 and class_body_start != -1:
                block = java_code[member_start : i + 1]
                # Only treat as a method if it has '(' before its opening '{'
                brace_pos = block.find("{")
                sig = block[:brace_pos] if brace_pos != -1 else block
                if "(" in sig and ")" in sig:
                    markers: list[str] = []
                    for mm in _COBOL_MARKER_RE.finditer(sig):
                        for raw_name in mm.group(1).split(","):
                            cleaned = raw_name.strip().upper()
                            if cleaned and cleaned not in markers:
                                markers.append(cleaned)
                    title_match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", sig)
                    title = title_match.group(1) if title_match else f"method_{len(spans) + 1}"
                    spans.append((member_start, i + 1, title, markers))
                member_start = i + 1
        elif ch == ";" and depth == 1:
            # Field or static initializer statement ended; next member starts after ';'
            member_start = i + 1

        i += 1

    return spans


def split_java_methods(java_code: str) -> list[JavaMethodSlice]:
    """Split Java losslessly into contiguous method slices.

    If fewer than 2 methods are found or no @cobol markers exist, returns 1 slice covering all bytes.
    """
    if not java_code:
        return [JavaMethodSlice(title="Program", start_idx=0, end_idx=0, start_line=1, end_line=1, java_code="")]

    total_lines = java_code.count("\n") + 1
    spans = _scan_java_structure(java_code)
    has_markers = any(m for _, _, _, m in spans)
    if len(spans) < 2 or not has_markers:
        return [
            JavaMethodSlice(
                title="Program",
                start_idx=0,
                end_idx=len(java_code),
                start_line=1,
                end_line=total_lines,
                java_code=java_code,
                cobol_markers=[m for _, _, _, ms in spans for m in ms],
            )
        ]

    # Merge adjacent methods that share identical non-empty @cobol markers.
    merged: list[tuple[int, int, str, list[str]]] = []
    for start_idx, end_idx, title, markers in spans:
        if merged and markers and merged[-1][3] == markers:
            prev_s, _prev_e, prev_t, prev_m = merged[-1]
            merged[-1] = (prev_s, end_idx, prev_t, prev_m)
        else:
            merged.append((start_idx, end_idx, title, markers))

    if len(merged) < 2:
        return [
            JavaMethodSlice(
                title=merged[0][2],
                start_idx=0,
                end_idx=len(java_code),
                start_line=1,
                end_line=total_lines,
                java_code=java_code,
                cobol_markers=merged[0][3],
            )
        ]

    slices: list[JavaMethodSlice] = []
    for idx, (_s, end_idx, title, markers) in enumerate(merged):
        slice_start = 0 if idx == 0 else merged[idx - 1][1]
        slice_end = len(java_code) if idx == len(merged) - 1 else end_idx
        start_line = java_code[:slice_start].count("\n") + 1
        end_line = java_code[:slice_end].count("\n") + 1
        slices.append(
            JavaMethodSlice(
                title=title,
                start_idx=slice_start,
                end_idx=slice_end,
                start_line=start_line,
                end_line=end_line,
                java_code=java_code[slice_start:slice_end],
                cobol_markers=markers,
            )
        )
    return slices


def _ranges_overlap(a: SourceLineRange, b: SourceLineRange) -> bool:
    if a.file != b.file:
        return False
    return not (a.end < b.start or b.end < a.start)


def build_change_units(
    *,
    run_id: str,
    module: str,
    java_package: str,
    java_class: str,
    java_code: str,
    cobol_source: str,
    cobol_file: str,
    rules: list[ExtractedRule],
    parity_results: list[ParityResult],
    evidence_valid: bool,
    updated_at: str,
) -> tuple[list[ChangeUnit], list[str]]:
    """Build method-level ChangeUnits with checked COBOL paragraph links and return unlinked rule IDs."""
    paragraphs = parse_cobol_paragraphs(cobol_source, cobol_file)
    slices = split_java_methods(java_code)

    if len(slices) == 1 and not slices[0].cobol_markers:
        legacy_lines = [line for r in rules for line in r.lines]
        unit = ChangeUnit(
            change_id=f"C-{run_id[:12]}-001",
            run_id=run_id,
            module=module,
            title=slices[0].title,
            sequence=1,
            java_lines=SourceLineRange(file=f"{java_class}.java", start=1, end=max(1, java_code.count("\n") + 1)),
            mapping_basis="unmapped",
            rule_ids=[r.rule_id for r in rules],
            legacy_lines=legacy_lines,
            java_package=java_package,
            java_class=java_class,
            java_code=java_code,
            state=ChangeReviewState.CHECKED if evidence_valid else ChangeReviewState.PROPOSED,
            parity_results=parity_results,
            evidence_valid=evidence_valid,
            updated_at=updated_at,
        )
        return [unit], []

    linked_rule_ids: set[str] = set()
    units: list[ChangeUnit] = []
    for seq, sl in enumerate(slices, start=1):
        resolved_names: list[str] = []
        unresolved_names: list[str] = []
        legacy_lines: list[SourceLineRange] = []

        for name in sl.cobol_markers:
            para = paragraphs.get(name)
            if para is not None:
                resolved_names.append(name)
                legacy_lines.append(SourceLineRange(file=para.file, start=para.start, end=para.end))
            else:
                unresolved_names.append(name)

        mapping_basis = "translator_named_paragraph" if resolved_names else "unmapped"
        unit_rule_ids: list[str] = []
        if legacy_lines:
            for r in rules:
                if any(_ranges_overlap(rl, ll) for rl in r.lines for ll in legacy_lines):
                    unit_rule_ids.append(r.rule_id)
                    linked_rule_ids.add(r.rule_id)

        units.append(
            ChangeUnit(
                change_id=f"C-{run_id[:12]}-{seq:03d}",
                run_id=run_id,
                module=module,
                title=sl.title,
                sequence=seq,
                java_lines=SourceLineRange(file=f"{java_class}.java", start=sl.start_line, end=sl.end_line),
                mapping_basis=mapping_basis,
                cobol_paragraphs=resolved_names,
                unresolved_paragraphs=unresolved_names,
                rule_ids=unit_rule_ids,
                legacy_lines=legacy_lines,
                java_package=java_package,
                java_class=java_class,
                java_code=sl.java_code,
                state=ChangeReviewState.CHECKED if evidence_valid else ChangeReviewState.PROPOSED,
                parity_results=parity_results,
                evidence_valid=evidence_valid,
                updated_at=updated_at,
            )
        )

    unlinked_rule_ids = [r.rule_id for r in rules if r.rule_id not in linked_rule_ids]
    return units, unlinked_rule_ids


def link_diff_to_java_unit(diff: FieldDiff, units: list[ChangeUnit]) -> FieldDiff:
    """Attach linked Java unit and range when diff.legacy_source falls inside a resolved paragraph."""
    if diff.legacy_source is None:
        return diff
    matches = [
        u
        for u in units
        if u.mapping_basis == "translator_named_paragraph"
        and any(
            ll.file == diff.legacy_source.file and ll.start <= diff.legacy_source.line <= ll.end
            for ll in u.legacy_lines
        )
    ]
    if len(matches) == 1:
        u = matches[0]
        return diff.model_copy(
            update={
                "candidate_lines": u.java_lines,
                "candidate_change_id": u.change_id,
                "candidate_mapping_basis": u.mapping_basis,
            }
        )
    if len(matches) > 1:
        return diff.model_copy(
            update={
                "candidate_change_ids": [u.change_id for u in matches],
                "candidate_mapping_basis": "ambiguous_multiple_units",
            }
        )
    return diff


def rebuild_java_from_unit_edit(units: list[ChangeUnit], target_change_id: str, edited_slice: str) -> str:
    """Replace only the edited unit's slice and return the rebuilt whole Java file."""
    return "".join(edited_slice if u.change_id == target_change_id else u.java_code for u in units)
