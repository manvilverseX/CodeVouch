"""Optional adapter bridging `codevouch` to the repository's historical C3 `semantic_diff` engine."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from codevouch.exceptions import UnsupportedProgramError
from codevouch.models import CaseResult, ComparisonStatus, FieldDifference


def compare_with_legacy_c3(
    *,
    case_id: str,
    channel: str,
    expected: str | Mapping[str, Any] | Sequence[Mapping[str, Any]],
    actual: str | Mapping[str, Any] | Sequence[Mapping[str, Any]],
    whitespace_mode: str = "trailing",
) -> CaseResult:
    """Delegate directly to `backend.sandboxes.semantic_diff.compare_outputs` when installed."""
    try:
        from backend.core.contracts import OutputChannel
        from backend.sandboxes.semantic_diff import compare_outputs as c3_compare
    except ImportError as exc:
        raise UnsupportedProgramError(
            "Historical C3 semantic_diff adapter requires the repository `backend` package.",
            code="LEGACY_ADAPTER_UNAVAILABLE",
        ) from exc

    c3_channel = OutputChannel(channel)
    res = c3_compare(
        case_id=case_id,
        channel=c3_channel,
        legacy=expected,
        candidate=actual,
        whitespace_mode=whitespace_mode,  # type: ignore[arg-type]
    )
    diffs = [
        FieldDifference(
            record=d.record,
            field=d.field,
            status=(
                ComparisonStatus.FORMAT_MISMATCH
                if d.kind.value in ("whitespace", "rounding", "date_format")
                else ComparisonStatus.VALUE_MISMATCH
            ),
            expected=d.legacy,
            actual=d.candidate,
            note=f"C3 diff kind={d.kind.value}",
        )
        for d in res.diffs
    ]
    return CaseResult(
        case_id=res.case_id,
        status=ComparisonStatus.MATCH if not diffs else diffs[0].status,
        expected=expected,
        actual=actual,
        differences=diffs,
    )
