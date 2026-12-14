"""Deterministic SHA-256 evidence digests recorded in C8 audit event payloads.

Each digest is sha256(canonical_json(value)) using the same canonical JSON as the audit chain
(sorted keys, no whitespace, UTF-8, decimals as strings, floats rejected), so anyone holding the
artifact (rules, fixtures, Java source, parity results) can recompute it and compare it with the
hash-chained event. The chain itself is unchanged: these are ordinary payload fields.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Sequence

from backend.audit.ledger import canonical_json
from backend.core.contracts import (
    CanonicalFixture,
    ChangeUnit,
    ExtractedRule,
    FixtureSplit,
    ParityResult,
    TokenLedgerEntry,
)
from backend.sandboxes.fixture_split import SplitGuardError, load_split_manifest

logger = logging.getLogger(__name__)

EVIDENCE_HASH_ALGORITHM = "sha256(canonical_json)"


def sha256_canonical(value: Any) -> str:
    """SHA-256 hex digest of the C8 canonical JSON of value."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_text(text: str) -> str:
    """SHA-256 hex digest of UTF-8 text with LF line endings (Java source, COBOL source)."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def rules_digest(rules: Sequence[ExtractedRule]) -> str:
    return sha256_canonical([r.model_dump(mode="json") for r in rules])


def fixtures_digest(fixtures: Sequence[CanonicalFixture]) -> str:
    return sha256_canonical([fx.model_dump(mode="json") for fx in fixtures])


def parity_digest(results: Sequence[ParityResult]) -> str:
    return sha256_canonical([r.model_dump(mode="json") for r in results])


def module_source_digest(module: str, samples_dir: Path) -> str | None:
    path = samples_dir / f"{module.strip().upper()}.cbl"
    if not path.is_file():
        return None
    return sha256_text(path.read_text(encoding="utf-8"))


def split_manifest_digest(module: str, fixtures_dir: Path) -> str | None:
    """integrity_sha256 of the frozen split.json, or None when absent or failing its own check."""
    try:
        return load_split_manifest(fixtures_dir / module.strip().upper() / "split.json").integrity_sha256
    except SplitGuardError:
        return None


def fixture_evidence(
    fixtures: Sequence[CanonicalFixture],
    *,
    module: str,
    fixtures_dir: Path,
) -> dict[str, Any]:
    """Which cases were used, by split, plus their digest and the split manifest's integrity hash."""
    return {
        "fixtures_sha256": fixtures_digest(fixtures),
        "repair_case_ids": [fx.case_id for fx in fixtures if fx.split == FixtureSplit.REPAIR],
        "heldout_case_ids": [fx.case_id for fx in fixtures if fx.split == FixtureSplit.HELDOUT],
        "split_manifest_sha256": split_manifest_digest(module, fixtures_dir),
    }


def change_evidence(change: ChangeUnit) -> dict[str, Any]:
    """Digests binding a change's Java source to the parity results that were recorded for it."""
    return {
        "change_id": change.change_id,
        "java_sha256": sha256_text(change.java_code),
        "parity_sha256": parity_digest(change.parity_results),
        "evidence_valid": change.evidence_valid,
    }


def models_used(entries: Sequence[TokenLedgerEntry]) -> list[str]:
    return sorted({e.model for e in entries})


def served_models(entries: Sequence[TokenLedgerEntry]) -> list[str]:
    """Models the provider says answered. Empty when it was not recorded."""
    return sorted({e.served_model for e in entries if e.served_model})


def save_model_reply(entry: TokenLedgerEntry, text: str, repo_root: Path | None = None) -> None:
    """Keep each raw model reply, including every repair attempt. Logged on failure, never raised."""
    try:
        replies = resolve_artifacts_dir(repo_root) / entry.run_id / "model_replies"
        replies.mkdir(parents=True, exist_ok=True)
        number = sum(1 for _ in replies.iterdir()) + 1
        (replies / f"{number:02d}_{entry.stage}.txt").write_text(text, encoding="utf-8")
    except OSError:
        logger.exception("Could not save the %s reply of run %s", entry.stage, entry.run_id)


def resolve_artifacts_dir(repo_root: Path | None = None) -> Path:
    """Resolve artifact bundle storage directory (isolated in temp under pytest unless explicitly overridden)."""
    override = os.getenv("CODEVOUCH_ARTIFACTS_DIR", "").strip()
    if override:
        return Path(override)
    if os.getenv("PYTEST_CURRENT_TEST"):
        return Path(tempfile.gettempdir()) / "codevouch_pytest_artifacts"
    base = repo_root if repo_root is not None else Path(__file__).resolve().parents[2]
    return base / "reports" / "artifacts"


def dedupe_parity_results(changes: Sequence[ChangeUnit]) -> list[Any]:
    """Return each (case_id, channel) ParityResult once across multi-unit ChangeUnits."""
    seen: set[tuple[str, str]] = set()
    out: list[Any] = []
    for ch in changes:
        for p in (ch.parity_results or []):
            key = (p.case_id, p.channel.value)
            if key not in seen:
                seen.add(key)
                out.append(p)
    return out


def compute_traceability_coverage(
    *,
    module: str,
    rules: Sequence[ExtractedRule],
    stage2_outcome: Any | None,
    changes: Sequence[ChangeUnit],
    samples_dir: Path | None = None,
) -> dict[str, Any]:
    """Build PS-01.3 traceability coverage across rules, Stage 2 tests, and ChangeUnits.

    Never fabricates Java-to-COBOL line mappings; explicitly distinguishes static bounds,
    copybook declarations, and dynamic GnuCOBOL -ftraceall runtime execution evidence.
    """
    module_upper = module.strip().upper()
    base_samples = samples_dir or (Path(__file__).resolve().parents[2] / "samples" / "cobol-banking-masterclass")
    line_counts: dict[str, int] = {}
    if base_samples.is_dir():
        for p in base_samples.iterdir():
            if p.is_file() and p.suffix.lower() in {".cbl", ".cob", ".cpy"}:
                line_counts[p.name.upper()] = len(p.read_text(encoding="utf-8", errors="replace").splitlines())

    def _span_static_valid(span: Any) -> bool:
        fname = Path(str(getattr(span, "file", ""))).name.upper()
        start = int(getattr(span, "start", 0))
        end = int(getattr(span, "end", 0))
        max_ln = line_counts.get(fname)
        if max_ln is None:
            return start >= 1 and end >= start
        return 1 <= start <= end <= max_ln

    def _span_is_copybook(span: Any) -> bool:
        return Path(str(getattr(span, "file", ""))).suffix.lower() == ".cpy"

    trace_events = list(getattr(stage2_outcome, "trace_events", None) or []) if stage2_outcome is not None else []
    raw_traces = dict(getattr(stage2_outcome, "raw_traces", None) or {}) if stage2_outcome is not None else {}
    traced_lines_by_file: dict[str, set[int]] = {}
    for ev in trace_events:
        fname = Path(str(getattr(ev, "file", ""))).name.upper()
        traced_lines_by_file.setdefault(fname, set()).add(int(getattr(ev, "line", 0)))

    def _span_dynamically_traced(span: Any) -> bool:
        fname = Path(str(getattr(span, "file", ""))).name.upper()
        start = int(getattr(span, "start", 0))
        end = int(getattr(span, "end", 0))
        lines = traced_lines_by_file.get(fname)
        if not lines:
            return False
        return any(start <= ln <= end for ln in lines)

    rules_static_valid = 0
    rules_dynamic_traced = 0
    unmapped_or_static_only_rules: list[dict[str, Any]] = []
    for r in rules:
        spans = list(r.lines or [])
        static_ok = bool(spans) and all(_span_static_valid(sp) for sp in spans)
        if static_ok:
            rules_static_valid += 1
        dyn_ok = any(_span_dynamically_traced(sp) for sp in spans)
        if dyn_ok:
            rules_dynamic_traced += 1
        elif not static_ok or any(_span_is_copybook(sp) for sp in spans) or stage2_outcome is not None:
            reason = (
                "invalid_or_missing_static_span"
                if not static_ok
                else ("copybook_declaration_only" if all(_span_is_copybook(sp) for sp in spans) else "not_hit_by_executed_cobol_fixtures")
            )
            unmapped_or_static_only_rules.append({"rule_id": r.rule_id, "reason": reason})

    case_results = list(getattr(stage2_outcome, "case_results", None) or []) if stage2_outcome is not None else []
    tests_with_trace_events = sum(1 for c in case_results if getattr(c, "trace_events", None))
    tests_with_raw_trace = sum(1 for c in case_results if c.case_id in raw_traces and bool(raw_traces[c.case_id].strip()))
    tests_missing_trace = [c.case_id for c in case_results if not getattr(c, "trace_events", None)]

    changes_static_valid = 0
    changes_dynamic_traced = 0
    changes_missing_mapping: list[str] = []
    for ch in changes:
        spans = list(ch.legacy_lines or [])
        static_ok = bool(spans) and all(_span_static_valid(sp) for sp in spans)
        if static_ok:
            changes_static_valid += 1
        else:
            changes_missing_mapping.append(ch.change_id)
        if any(_span_dynamically_traced(sp) for sp in spans) or any(
            d.legacy_source is not None and _span_dynamically_traced(
                type("LocSpan", (), {"file": d.legacy_source.file, "start": d.legacy_source.line, "end": d.legacy_source.line})()
            )
            for p in (ch.parity_results or [])
            for d in (p.diffs or [])
        ):
            changes_dynamic_traced += 1

    return {
        "module": module_upper,
        "rules": {
            "total": len(rules),
            "static_valid": rules_static_valid,
            "dynamic_traced": rules_dynamic_traced,
            "static_only_or_untraced": len(unmapped_or_static_only_rules),
            "details": unmapped_or_static_only_rules,
        },
        "tests": {
            "total": len(case_results),
            "with_normalized_trace": tests_with_trace_events,
            "with_raw_trace": tests_with_raw_trace,
            "missing_trace_case_ids": tests_missing_trace,
        },
        "changes": {
            "total": len(changes),
            "static_valid": changes_static_valid,
            "dynamic_traced": changes_dynamic_traced,
            "missing_static_mapping": changes_missing_mapping,
            "java_to_cobol_lines_inferred": False,
        },
        "trace_artifacts": {
            "normalized_trace_retained": bool(trace_events),
            "normalized_trace_event_count": len(trace_events),
            "raw_trace_retained": bool(raw_traces),
            "raw_trace_case_count": len(raw_traces),
        },
    }


def _dump_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n", encoding="utf-8")


def persist_stage_evidence(
    *,
    run_id: str,
    rules: Sequence[ExtractedRule],
    stage2_outcome: Any | None,
    repo_root: Path | None = None,
) -> Path:
    """Write the Stage 1 and Stage 2 evidence. Called after each stage, so a later failure keeps it."""
    run_dir = resolve_artifacts_dir(repo_root) / str(run_id)
    run_dir.mkdir(parents=True, exist_ok=True)

    _dump_json(run_dir / "stage1_rules.json", [r.model_dump(mode="json") for r in rules])
    if stage2_outcome is not None:
        _dump_json(
            run_dir / "stage2_outcome.json",
            stage2_outcome.model_dump(mode="json") if hasattr(stage2_outcome, "model_dump") else stage2_outcome,
        )
        trace_events = getattr(stage2_outcome, "trace_events", None) or []
        if trace_events:
            (run_dir / "stage2_trace.jsonl").write_text(
                "\n".join(
                    json.dumps(ev.model_dump(mode="json") if hasattr(ev, "model_dump") else ev, sort_keys=True)
                    for ev in trace_events
                )
                + "\n",
                encoding="utf-8",
            )
        raw_traces = getattr(stage2_outcome, "raw_traces", None) or {}
        if raw_traces:
            _dump_json(run_dir / "stage2_raw_traces.json", raw_traces)
    return run_dir


def persist_run_artifacts(
    *,
    run_id: str,
    module: str,
    rules: Sequence[ExtractedRule],
    stage2_outcome: Any | None,
    stage3_outcome: Any,
    token_ledger: Sequence[TokenLedgerEntry],
    audit_head_hash: str | None,
    repo_root: Path | None = None,
    samples_dir: Path | None = None,
) -> Path:
    """Persist structured JSON/Java/trace artifacts for a completed pipeline run."""
    run_dir = persist_stage_evidence(
        run_id=run_id, rules=rules, stage2_outcome=stage2_outcome, repo_root=repo_root
    )

    _dump_json(
        run_dir / "traceability_report.json",
        compute_traceability_coverage(
            module=module,
            rules=rules,
            stage2_outcome=stage2_outcome,
            changes=list(getattr(stage3_outcome, "changes", None) or []),
            samples_dir=samples_dir,
        ),
    )

    if getattr(stage3_outcome, "stage3_prompt", ""):
        (run_dir / "stage3_prompt.txt").write_text(stage3_outcome.stage3_prompt, encoding="utf-8")
    if getattr(stage3_outcome, "initial_java_code", ""):
        (run_dir / "initial_translation.java").write_text(stage3_outcome.initial_java_code, encoding="utf-8")
    if getattr(stage3_outcome, "changes", None):
        whole_java = getattr(stage3_outcome, "java_code", "") or "".join(c.java_code for c in stage3_outcome.changes)
        (run_dir / "final_translation.java").write_text(whole_java, encoding="utf-8")
        _dump_json(
            run_dir / "parity_results.json",
            [p.model_dump(mode="json") for p in dedupe_parity_results(stage3_outcome.changes)],
        )

    _dump_json(
        run_dir / "repair_history.json",
        {
            "repair_attempts": getattr(stage3_outcome, "repair_attempts", 0),
            "rollbacks": getattr(stage3_outcome, "rollbacks", 0),
            "repair_status": getattr(stage3_outcome, "repair_status", "unknown"),
            "attempt_logs": [
                a.model_dump(mode="json") if hasattr(a, "model_dump") else a
                for a in getattr(stage3_outcome, "attempt_logs", [])
            ],
            "repair_prompts": list(getattr(stage3_outcome, "repair_prompts", [])),
        },
    )
    _dump_json(run_dir / "token_ledger.json", [e.model_dump(mode="json") for e in token_ledger])
    _dump_json(
        run_dir / "manifest.json",
        {
            "run_id": str(run_id),
            "module": module,
            "rule_count": len(rules),
            "repair_attempts": getattr(stage3_outcome, "repair_attempts", 0),
            "rollbacks": getattr(stage3_outcome, "rollbacks", 0),
            "repair_status": getattr(stage3_outcome, "repair_status", "unknown"),
            "evidence_valid": bool(
                getattr(stage3_outcome, "changes", None)
                and all(c.evidence_valid for c in stage3_outcome.changes)
            ),
            "audit_head_hash": audit_head_hash,
            "models": models_used(token_ledger),
            "served_models": served_models(token_ledger),
        },
    )
    return run_dir
