"""Focused tests for C4 runtime trace normalization and exact file:line mapping."""

from __future__ import annotations

import json
from pathlib import Path

from backend.core.contracts import (
    DiffKind,
    FieldDiff,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    SourceLocation,
    TraceEvent,
)
from backend.sandboxes.trace_mapper import (
    annotate_parity_diffs_with_trace,
    index_cobol_writes,
    map_divergent_field_to_source,
    normalize_trace_to_jsonl,
    parse_trace_jsonl,
)


def test_trace_normalization_ordering_and_malformed_handling(tmp_path: Path) -> None:
    raw_trace = "\n".join(
        [
            "PROGRAM-ID: INTCALC\tLine: 249\tSection/Paragraph: 0000-MAIN-CONTROL\tSource: '/work/cv_1/samples/cobol-banking-masterclass/INTCALC.cbl'",
            "GARBAGE NOT A TRACE LINE",
            "PROGRAM-ID: INTCALC\tSection/Paragraph: 3100-CALC-ACCOUNT-INTEREST",  # missing line & file
            "samples/cobol-banking-masterclass/INTCALC.cbl:571: INTCALC 3100-CALC-ACCOUNT-INTEREST",
            '{"program": "INTCALC", "paragraph": "3100-CALC-ACCOUNT-INTEREST", "file": "INTCALC.cbl", "line": 592}',
        ]
    )

    out_jsonl = tmp_path / "trace.jsonl"
    result = normalize_trace_to_jsonl(
        raw_trace,
        module="INTCALC",
        run_id="run-trace-1",
        case_id="INTCALC-0004",
        output_path=out_jsonl,
    )

    assert out_jsonl.is_file()
    lines = out_jsonl.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4  # malformed line skipped safely and recorded
    assert result.malformed_count == 1

    records = parse_trace_jsonl(out_jsonl.read_text(encoding="utf-8"))
    assert [r.seq for r in records] == [0, 1, 2, 3]
    assert records[0].line == 249
    assert records[0].file == "INTCALC.cbl"
    assert records[0].paragraph == "0000-MAIN-CONTROL"

    # Missing source metadata must NOT invent a line number!
    assert records[1].paragraph == "3100-CALC-ACCOUNT-INTEREST"
    assert records[1].line is None
    assert records[1].metadata_complete is False

    assert records[2].line == 571
    assert records[2].metadata_complete is True
    assert records[3].line == 592

    # Valid TraceEvent contracts only emitted for complete metadata records
    events = result.trace_events
    assert all(isinstance(ev, TraceEvent) for ev in events)
    assert [ev.line for ev in events] == [249, 571, 592]


def test_index_cobol_writes_discovers_intcalc_exact_lines() -> None:
    writes = index_cobol_writes(module="INTCALC")
    interest_lines = {w.line for w in writes.get("WS-INTEREST-AMOUNT", [])}
    assert {303, 313, 323, 366, 382, 571, 577}.issubset(interest_lines)
    rd_int_writes = writes.get("WS-RD-INT", [])
    assert len(rd_int_writes) == 1
    assert rd_int_writes[0].line == 592
    assert rd_int_writes[0].source_var == "WS-INTEREST-AMOUNT"


def test_last_write_mapping_exact_intcalc_line_and_multiple_writes() -> None:
    # Trace shows 2000-DEMONSTRATE-CONVENTIONS writes (303, 313, 323, 366, 382)
    # followed by 3100-CALC-ACCOUNT-INTEREST write at 571 and report move at 592.
    raw_trace = "\n".join(
        [
            "INTCALC.cbl:303: INTCALC 2000-DEMONSTRATE-CONVENTIONS",
            "INTCALC.cbl:313: INTCALC 2000-DEMONSTRATE-CONVENTIONS",
            "INTCALC.cbl:323: INTCALC 2000-DEMONSTRATE-CONVENTIONS",
            "INTCALC.cbl:366: INTCALC 2000-DEMONSTRATE-CONVENTIONS",
            "INTCALC.cbl:382: INTCALC 2000-DEMONSTRATE-CONVENTIONS",
            "INTCALC.cbl:571: INTCALC 3100-CALC-ACCOUNT-INTEREST",
            "INTCALC.cbl:592: INTCALC 3100-CALC-ACCOUNT-INTEREST",
            "INTCALC.cbl:595: INTCALC 3100-CALC-ACCOUNT-INTEREST",
        ]
    )
    norm = normalize_trace_to_jsonl(raw_trace, module="INTCALC", run_id="r1", case_id="INTCALC-0004")

    # Report column INT-AMT traces through WS-RD-INT (592) back to last WS-INTEREST-AMOUNT write (571)
    attr_int = map_divergent_field_to_source(
        field="INT-AMT",
        trace_records=norm.records,
        module="INTCALC",
    )
    assert attr_int.status == "resolved"
    assert attr_int.evidence_kind == "direct"
    assert attr_int.source == SourceLocation(file="INTCALC.cbl", line=571)
    assert attr_int.location_str == "INTCALC.cbl:571"
    assert [loc.line for loc in attr_int.write_chain] == [571, 592]

    # When zero-principal branch runs instead (line 577 after 571 in earlier account), last write is 577!
    raw_trace_zero = "\n".join(
        [
            "INTCALC.cbl:571: INTCALC 3100-CALC-ACCOUNT-INTEREST",
            "INTCALC.cbl:592: INTCALC 3100-CALC-ACCOUNT-INTEREST",
            "INTCALC.cbl:577: INTCALC 3100-CALC-ACCOUNT-INTEREST",
            "INTCALC.cbl:592: INTCALC 3100-CALC-ACCOUNT-INTEREST",
        ]
    )
    norm_zero = normalize_trace_to_jsonl(raw_trace_zero, module="INTCALC", run_id="r2", case_id="INTCALC-0005")
    attr_zero = map_divergent_field_to_source(
        field="INT-AMT",
        trace_records=norm_zero.records,
        module="INTCALC",
    )
    assert attr_zero.status == "resolved"
    assert attr_zero.source == SourceLocation(file="INTCALC.cbl", line=577)
    assert attr_zero.location_str == "INTCALC.cbl:577"


def test_inferred_vs_unresolved_attribution_and_parity_annotation() -> None:
    # Paragraph-only trace without statement line numbers: cannot directly prove 571 vs 577,
    # whereas WS-RD-INT only has one write in 3100-CALC-ACCOUNT-INTEREST (inferred 592) and
    # WS-INTEREST-AMOUNT is ambiguous between 571 and 577 in that paragraph.
    para_only = "PROGRAM-ID: INTCALC\tSection/Paragraph: 3100-CALC-ACCOUNT-INTEREST"
    norm_para = normalize_trace_to_jsonl(para_only, module="INTCALC", run_id="r3", case_id="INTCALC-0004")

    attr_rd = map_divergent_field_to_source(
        field="WS-RD-INT",
        trace_records=norm_para.records,
        module="INTCALC",
        follow_copies=False,
    )
    assert attr_rd.status == "resolved"
    assert attr_rd.evidence_kind == "inferred"
    assert attr_rd.source == SourceLocation(file="INTCALC.cbl", line=592)

    # Empty or unknown-field trace returns explicit unresolved without guessing
    attr_unknown = map_divergent_field_to_source(
        field="NONEXISTENT-FIELD",
        trace_records=norm_para.records,
        module="INTCALC",
    )
    assert attr_unknown.status == "unresolved"
    assert attr_unknown.source is None
    assert attr_unknown.location_str is None

    attr_empty = map_divergent_field_to_source(
        field="INT-AMT",
        trace_records=[],
        module="INTCALC",
    )
    assert attr_empty.status == "unresolved"
    assert attr_empty.source is None

    # Annotate ParityResult FieldDiffs directly
    parity = ParityResult(
        case_id="INTCALC-0004",
        channel=OutputChannel.INTEREST_RPT,
        verdict=ParityVerdict.MISMATCH,
        diffs=[
            FieldDiff(
                record=1,
                field="INT-AMT",
                pic="S9(13)V99",
                legacy="0.01",
                candidate="0.00",
                kind=DiffKind.ROUNDING,
            )
        ],
    )
    direct_trace = normalize_trace_to_jsonl(
        "INTCALC.cbl:571: INTCALC 3100-CALC-ACCOUNT-INTEREST\n"
        "INTCALC.cbl:592: INTCALC 3100-CALC-ACCOUNT-INTEREST\n",
        module="INTCALC",
        run_id="r4",
        case_id="INTCALC-0004",
    )
    annotated = annotate_parity_diffs_with_trace(
        parity,
        trace_records=direct_trace.records,
        module="INTCALC",
    )
    assert annotated.diffs[0].legacy_source == SourceLocation(file="INTCALC.cbl", line=571)


def test_valengn_write_extraction_and_trace_attribution(tmp_path: Path) -> None:
    """STRING/DISPLAY write sites in VALENGN must resolve ERROR_CODE/ERROR_MESSAGE/DISPLAY diffs to exact lines."""
    cbl = tmp_path / "VALENGN.cbl"
    cbl.write_text(
        "\n".join(
            [
                "       IDENTIFICATION DIVISION.",
                "       PROGRAM-ID. VALENGN.",
                "       PROCEDURE DIVISION.",
                "       1000-MAIN.",
                "           DISPLAY '  Full validation passed for ' LS-INPUT-DATA.",
                "           MOVE 'N' TO LS-RESULT-CODE",
                "           MOVE '1010' TO LS-ERROR-CODE",
                "           STRING 'Luhn check failed (sum=' DELIMITED SIZE",
                "                  '00081)' DELIMITED SIZE",
                "             INTO LS-ERROR-MESSAGE.",
                "           SET WS-FLAG TO TRUE.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    writes = index_cobol_writes(module="VALENGN", samples_dir=tmp_path)
    assert any(w.file == "VALENGN.cbl" and w.line == 8 for w in writes["LS-ERROR-MESSAGE"])
    assert any(w.file == "VALENGN.cbl" and w.line == 5 for w in writes["DISPLAY"])
    assert any(w.file == "VALENGN.cbl" and w.line == 11 for w in writes["WS-FLAG"])

    trace = normalize_trace_to_jsonl(
        "VALENGN.cbl:5: VALENGN 1000-MAIN\n"
        "VALENGN.cbl:7: VALENGN 1000-MAIN\n"
        "VALENGN.cbl:8: VALENGN 1000-MAIN\n",
        module="VALENGN",
        run_id="r-val",
        case_id="VALENGN-0007",
        samples_dir=tmp_path,
    )
    parity = ParityResult(
        case_id="VALENGN-0007",
        channel=OutputChannel.STDOUT,
        verdict=ParityVerdict.MISMATCH,
        diffs=[
            FieldDiff(record=1, field="DISPLAY", pic="X", legacy="A", candidate="B", kind=DiffKind.OTHER),
            FieldDiff(record=3, field="ERROR_CODE", pic="X(4)", legacy="1010", candidate="1005", kind=DiffKind.OTHER),
            FieldDiff(record=4, field="ERROR_MESSAGE", pic="X(50)", legacy="sum=00081", candidate="sum=81", kind=DiffKind.OTHER),
        ],
    )
    annotated = annotate_parity_diffs_with_trace(
        parity,
        trace_records=trace.records,
        module="VALENGN",
        samples_dir=tmp_path,
    )
    assert annotated.diffs[0].legacy_source == SourceLocation(file="VALENGN.cbl", line=5)
    assert annotated.diffs[1].legacy_source == SourceLocation(file="VALENGN.cbl", line=7)
    assert annotated.diffs[2].legacy_source == SourceLocation(file="VALENGN.cbl", line=8)
