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


def _extract_comment_markers(java_code: str, start_idx: int, end_idx: int, comment_spans: list[tuple[int, int]]) -> list[str]:
    """Extract @cobol markers strictly from real // comment spans inside [start_idx, end_idx)."""
    markers: list[str] = []
    for cs, ce in comment_spans:
        if ce <= start_idx or cs >= end_idx:
            continue
        seg = java_code[max(cs, start_idx) : min(ce, end_idx)]
        for mm in _COBOL_MARKER_RE.finditer(seg):
            for raw_name in mm.group(1).split(","):
                cleaned = raw_name.strip().upper()
                if cleaned and cleaned not in markers:
                    markers.append(cleaned)
    return markers


def _scan_java_structure(java_code: str) -> list[tuple[int, int, str, list[str]]]:
    """Return raw method/type spans (start_idx, end_idx, title, cobol_markers) inside the top-level class."""
    n = len(java_code)
    i = 0
    depth = 0
    in_line_comment = False
    in_block_comment = False
    in_string = False
    in_text_block = False
    in_char = False
    line_comment_start = -1
    line_comment_spans: list[tuple[int, int]] = []

    class_body_start = -1
    member_start = -1
    spans: list[tuple[int, int, str, list[str]]] = []

    # Pass 1 scans lexical tokens so strings/text-blocks/comments never trigger braces or @cobol false hits.
    brace_events: list[tuple[int, int]] = []  # (index, +1/-1)
    semi_at_depth1: list[int] = []

    while i < n:
        ch = java_code[i]
        nxt = java_code[i : i + 2]
        nxt3 = java_code[i : i + 3]

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                if line_comment_start != -1:
                    line_comment_spans.append((line_comment_start, i))
                    line_comment_start = -1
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
            line_comment_start = i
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
            if depth == 0 and class_body_start == -1:
                class_body_start = i + 1
                member_start = i + 1
            brace_events.append((i, 1))
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
            brace_events.append((i, -1))
            if depth == 1 and member_start != -1 and class_body_start != -1:
                block = java_code[member_start : i + 1]
                brace_pos = block.find("{")
                sig = block[:brace_pos] if brace_pos != -1 else block
                sig_no_comments = re.sub(r"//[^\n]*|/\*.*?\*/", " ", sig, flags=re.S)
                is_field_init = "=" in sig_no_comments
                is_static_block = sig_no_comments.strip() == "static"
                is_type_decl = bool(re.search(r"\b(class|interface|enum|record)\s+([A-Za-z_][A-Za-z0-9_]*)", sig_no_comments))
                is_method = ("(" in sig_no_comments and ")" in sig_no_comments and not is_field_init and not is_static_block)

                if is_method or is_type_decl:
                    # Inspect comments inside the member as well so markers on nested class methods are preserved.
                    markers = _extract_comment_markers(java_code, member_start, i + 1, line_comment_spans)
                    if is_type_decl:
                        tm = re.search(r"\b(?:class|interface|enum|record)\s+([A-Za-z_][A-Za-z0-9_]*)", sig_no_comments)
                        title = tm.group(1) if tm else f"type_{len(spans) + 1}"
                    else:
                        tm = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", sig_no_comments)
                        title = tm.group(1) if tm else f"method_{len(spans) + 1}"
                    spans.append((member_start, i + 1, title, markers))
                member_start = i + 1
        elif ch == ";" and depth == 1:
            semi_at_depth1.append(i)
            member_start = i + 1

        i += 1

    if in_line_comment and line_comment_start != -1:
        line_comment_spans.append((line_comment_start, n))
        # Re-extract trailing comments if EOF lacked newline
    return spans


def assign_java_line_ranges(
    whole_java: str,
    slices: list[JavaMethodSlice],
    java_file: str,
) -> list[SourceLineRange]:
    """Compute non-overlapping 1-based line ranges covering whole_java for every slice."""
    total_lines = max(1, len(whole_java.splitlines()))
    if not slices:
        return []
    if len(slices) == 1:
        return [SourceLineRange(file=java_file, start=1, end=total_lines)]

    starts: list[int] = []
    for idx, sl in enumerate(slices):
        if idx == 0:
            starts.append(1)
            continue
        segment = whole_java[sl.start_idx : sl.end_idx]
        m = re.search(r"\S", segment)
        real_offset = sl.start_idx + (m.start() if m else 0)
        line_no = whole_java[:real_offset].count("\n") + 1
        line_no = max(starts[-1] + 1, min(line_no, total_lines)) if starts[-1] < total_lines else total_lines
        starts.append(line_no)

    ranges: list[SourceLineRange] = []
    for idx, start in enumerate(starts):
        if idx + 1 < len(starts):
            end = max(start, starts[idx + 1] - 1)
        else:
            end = total_lines
        ranges.append(SourceLineRange(file=java_file, start=start, end=end))
    return ranges


def split_java_methods(java_code: str) -> list[JavaMethodSlice]:
    """Split Java losslessly into contiguous method slices.

    Adjacent unmarked helper methods merge into one 'Shared helper code' slice.
    If fewer than 2 slices remain or no @cobol markers exist, returns 1 slice covering all bytes.
    """
    if not java_code:
        return [JavaMethodSlice(title="Program", start_idx=0, end_idx=0, start_line=1, end_line=1, java_code="")]

    spans = _scan_java_structure(java_code)
    has_markers = any(m for _, _, _, m in spans)
    if len(spans) < 2 or not has_markers:
        total_lines = max(1, len(java_code.splitlines()))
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

    # Merge adjacent methods with identical non-empty markers, and merge consecutive unmarked helpers.
    merged: list[tuple[int, int, str, list[str]]] = []
    for start_idx, end_idx, title, markers in spans:
        if merged and ((markers and merged[-1][3] == markers) or (not markers and not merged[-1][3])):
            prev_s, _prev_e, prev_t, prev_m = merged[-1]
            new_title = prev_t if markers else "Shared helper code"
            merged[-1] = (prev_s, end_idx, new_title, prev_m)
        else:
            unit_title = title if markers else "Shared helper code"
            merged.append((start_idx, end_idx, unit_title, markers))

    if len(merged) < 2:
        total_lines = max(1, len(java_code.splitlines()))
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

    raw_slices: list[JavaMethodSlice] = []
    for idx, (_s, end_idx, title, markers) in enumerate(merged):
        slice_start = 0 if idx == 0 else merged[idx - 1][1]
        slice_end = len(java_code) if idx == len(merged) - 1 else end_idx
        raw_slices.append(
            JavaMethodSlice(
                title=title,
                start_idx=slice_start,
                end_idx=slice_end,
                start_line=1,
                end_line=1,
                java_code=java_code[slice_start:slice_end],
                cobol_markers=markers,
            )
        )

    ranges = assign_java_line_ranges(java_code, raw_slices, "Program.java")
    for sl, lr in zip(raw_slices, ranges):
        sl.start_line = lr.start
        sl.end_line = lr.end
    return raw_slices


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
    cobol_source: str | list[str],
    cobol_file: str,
    rules: list[ExtractedRule],
    parity_results: list[ParityResult],
    evidence_valid: bool,
    updated_at: str,
) -> tuple[list[ChangeUnit], list[str]]:
    """Build method-level ChangeUnits with checked COBOL paragraph links and return unlinked rule IDs."""
    paragraphs = parse_cobol_paragraphs(cobol_source, cobol_file)
    slices = split_java_methods(java_code)
    java_file = f"{java_class}.java"
    ranges = assign_java_line_ranges(java_code, slices, java_file)

    if len(slices) == 1 and not slices[0].cobol_markers:
        legacy_lines = [line for r in rules for line in r.lines]
        unit = ChangeUnit(
            change_id=f"C-{run_id[:12]}-001",
            run_id=run_id,
            module=module,
            title=slices[0].title,
            sequence=1,
            java_lines=ranges[0],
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
    for seq, (sl, j_range) in enumerate(zip(slices, ranges), start=1):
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
                java_lines=j_range,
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


def recompute_units_after_edit(
    units: list[ChangeUnit],
    target_change_id: str,
    edited_slice: str,
    java_file: str,
) -> tuple[str, list[ChangeUnit]]:
    """Rebuild whole Java from edited slice and recompute exact non-overlapping java_lines."""
    slice_codes = [edited_slice if u.change_id == target_change_id else u.java_code for u in units]
    whole_java = "".join(slice_codes)

    fake_slices: list[JavaMethodSlice] = []
    pos = 0
    for code, u in zip(slice_codes, units):
        end_pos = pos + len(code)
        fake_slices.append(
            JavaMethodSlice(
                title=u.title or "Unit",
                start_idx=pos,
                end_idx=end_pos,
                start_line=1,
                end_line=1,
                java_code=code,
            )
        )
        pos = end_pos

    ranges = assign_java_line_ranges(whole_java, fake_slices, java_file)
    rebuilt: list[ChangeUnit] = []
    for code, u, j_range in zip(slice_codes, units, ranges):
        rebuilt.append(u.model_copy(update={"java_code": code, "java_lines": j_range}))
    return whole_java, rebuilt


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
