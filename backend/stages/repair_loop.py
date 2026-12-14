"""Bounded repair loop (max 3 attempts, repair-split isolation C15, snapshot rollback)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from backend.core.contracts import (
    CanonicalFixture,
    ContractModel,
    FaultMode,
    FixtureSplit,
    ParityResult,
    ParityVerdict,
    TokenLedgerEntry,
)
from backend.core.gemini_client import GeminiClient
from backend.core.prompt_guard import UNTRUSTED_DATA_SYSTEM_RULE, wrap_untrusted_sources
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.fixture_split import (
    DEFAULT_FIXTURES_DIR,
    SplitGuardError,
    SplitManifest,
    assert_no_heldout_prompt_leakage,
    enforce_repair_split_guard,
    load_split_manifest,
)
from backend.stages.stage1_rules import analyze_cobol_static_facts, format_static_pic_summary
from backend.stages.stage3_translate import (
    Stage3Error,
    _compile_and_run_java,
    _strip_code_fences,
    c16_translation_spec,
    has_repairable_failure,
    java_coords,
    raise_if_sandbox_unreachable,
)

MAX_REPAIR_ATTEMPTS = 3


class HeldOutIsolationError(Stage3Error):
    """Raised when a heldout fixture enters the bounded repair loop (C15 violation)."""

    def __init__(self, case_ids: list[str]) -> None:
        super().__init__(
            code="HELDOUT_FIXTURE_FORBIDDEN",
            message=f"C15 violation: repair loop requires split=='repair'; found heldout cases: {case_ids}",
            retryable=False,
        )


class RepairAttemptLog(ContractModel):
    """Per-attempt outcome recorded by the bounded repair loop."""

    attempt: int = Field(..., ge=1)
    status: Literal[
        "repaired",
        "reverted_on_regression",
        "compile_error",
        "runtime_error",
        "mismatch",
        "escalated",
    ]
    passed_count: int = Field(..., ge=0)
    total_count: int = Field(..., ge=0)
    detail: str = ""


class RepairOutcome(ContractModel):
    """Structured telemetry returned after bounded repair completes."""

    final_java_code: str
    final_parity_results: list[ParityResult] = Field(default_factory=list)
    evidence_valid: bool
    has_valid_executable: bool = True
    attempts: int = Field(..., ge=0)
    rollbacks: int = Field(..., ge=0)
    status: Literal["already_passing", "repaired", "escalated", "compile_failed", "runtime_failed", "not_repairable"]
    attempt_logs: list[RepairAttemptLog] = Field(default_factory=list)
    ledger_entries: list[TokenLedgerEntry] = Field(default_factory=list)
    repair_prompts: list[str] = Field(default_factory=list)


class SplitManifestGuardError(Stage3Error):
    """Raised when repair fixtures do not match the frozen fixtures/<MODULE>/split.json (C15, fail closed)."""

    def __init__(self, detail: str) -> None:
        super().__init__(code="C15_SPLIT_GUARD_FAILED", message=detail, retryable=False)


def assert_repair_split_only(fixtures: list[CanonicalFixture]) -> None:
    """Enforce C15: repair loop may only inspect split == 'repair' fixtures."""
    bad = [fx.case_id for fx in fixtures if fx.split != FixtureSplit.REPAIR]
    if bad:
        raise HeldOutIsolationError(bad)


def guard_repair_fixtures(
    fixtures: list[CanonicalFixture],
    *,
    fixtures_dir: Path | None = None,
    split_manifest: SplitManifest | None = None,
) -> SplitManifest:
    """C15 fail-closed guard: every repair fixture must be split=='repair' AND registered as repair
    in the frozen, integrity-checked fixtures/<MODULE>/split.json (or validated runtime manifest).
    A held-out case_id relabelled 'repair', an unregistered case, or a missing/tampered manifest
    all stop the loop. Returns the verified manifest for the prompt leakage scan.
    """
    assert_repair_split_only(fixtures)
    base_dir = fixtures_dir or DEFAULT_FIXTURES_DIR
    try:
        enforce_repair_split_guard(
            fixtures,
            fixtures_dir=base_dir,
            split_manifest=split_manifest,
        )
        if split_manifest is not None:
            return split_manifest
        return load_split_manifest(base_dir / fixtures[0].module.upper() / "split.json")
    except SplitGuardError as exc:
        raise SplitManifestGuardError(str(exc)) from exc


def _assert_prompt_has_no_heldout(prompt: str, manifest: SplitManifest) -> None:
    try:
        assert_no_heldout_prompt_leakage(prompt, manifest=manifest)
    except SplitGuardError as exc:
        raise SplitManifestGuardError(str(exc)) from exc


def _passing_case_ids(results: list[ParityResult]) -> set[str]:
    return {r.case_id for r in results if r.verdict == ParityVerdict.MATCH}


def _classify_candidate_error(results: list[ParityResult]) -> tuple[str, str]:
    """Classify compile vs runtime CANDIDATE_ERROR and extract diagnostic message."""
    compile_fields = {"javac", "c16_structure", "sandbox_java"}
    details: list[str] = []
    kind = "compile_error"
    for r in results:
        if r.verdict != ParityVerdict.CANDIDATE_ERROR:
            continue
        if not r.diffs:
            kind = "runtime_error"
            details.append(f"{r.case_id}: candidate execution failed")
            continue
        for d in r.diffs:
            if d.field not in compile_fields:
                kind = "runtime_error"
            details.append(f"{r.case_id} [{d.field}]: {d.candidate}")
    return kind, ("; ".join(details)[:600] or "Candidate failed compilation or execution.")


def _select_failing_repair_samples(
    fixtures: list[CanonicalFixture],
    failing_results: list[ParityResult],
    limit: int = 7,
) -> list[dict[str, object]]:
    """Return up to `limit` repair-split fixture payloads matching failing cases (never heldout)."""
    assert_repair_split_only(fixtures)
    failing_ids = {r.case_id for r in failing_results if r.verdict != ParityVerdict.MATCH}
    selected = [fx for fx in fixtures if fx.case_id in failing_ids] or fixtures
    return [fx.model_dump(mode="json") for fx in selected[:limit]]


def _format_repair_prompt(
    *,
    module: str,
    java_package: str,
    java_class: str,
    current_java: str,
    failing_results: list[ParityResult],
    repair_samples: list[dict[str, object]],
    attempt_history: list[RepairAttemptLog],
    wrapped_sources: str,
    stage2_context: str = "",
    pic_summary: str = "",
) -> str:
    diffs_json = json.dumps([r.model_dump(mode="json") for r in failing_results], indent=2)
    samples_json = json.dumps(repair_samples, indent=2)
    history_lines = (
        "\n".join(
            f"- Attempt {log.attempt} [{log.status}] ({log.passed_count}/{log.total_count} passed): {log.detail}"
            for log in attempt_history
        )
        or "None yet (initial baseline attempt)."
    )
    pic_block = f"{pic_summary.strip()}\n\n" if pic_summary.strip() else ""
    stage2_block = (
        f"Stage 2 validation counterexamples & trace context:\n{stage2_context.strip()}\n\n"
        if stage2_context.strip()
        else ""
    )
    return (
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n\n"
        f"Repair the Java translation for COBOL module {module}.\n"
        f"{c16_translation_spec(module)}"
        f"Keep package {java_package} and public class {java_class}.\n"
        "Before editing, trace the numbered COBOL lines against the failing repair inputs and observed COBOL outputs:\n"
        "1) Verify WORKING-STORAGE initial/zero defaults and whether counters/flags are assigned before PERFORM.\n"
        "2) Trace MOVE/COMPUTE assignments to WORKING-STORAGE or LINKAGE fields: `MOVE src TO target` replaces ALL `n` chars of `target` (left-justified, right-padded with spaces for `PIC X(n)` — never keep stale suffix characters from `target`).\n"
        "3) Check PERFORM ... UNTIL loop entry and termination conditions.\n"
        "4) Match exact PIC, sign clause, USAGE, and literal edited-mask widths (count every `$`, `,`, `9`/`Z`, `.`, trailing `-` verbatim so 10-digit+ `$` amounts are never clipped).\n"
        "5) Keep every `// @cobol PARAGRAPH-NAME` comment directly above its Java method.\n"
        "Return ONLY the complete corrected Java source file.\n\n"
        f"{pic_block}"
        f"{stage2_block}"
        f"Prior attempt diagnostics:\n{history_lines}\n\n"
        f"Sample failing repair fixture inputs (split=='repair'):\n{samples_json}\n\n"
        f"Observed failures on repair fixtures:\n{diffs_json}\n\n"
        f"Current valid working Java code:\n```java\n{current_java}\n```\n\n"
        f"Untrusted legacy COBOL reference:\n{wrapped_sources}"
    )


def run_bounded_repair(
    *,
    run_id: str,
    module: str,
    initial_java_code: str,
    fixtures: list[CanonicalFixture],
    sources: dict[str, list[str]],
    gemini_client: GeminiClient,
    sandbox_client: SandboxClient,
    compare_legacy: bool = True,
    fault: str | FaultMode | None = None,
    max_attempts: int = MAX_REPAIR_ATTEMPTS,
    fixtures_dir: Path | None = None,
    split_manifest: SplitManifest | None = None,
    stage2_context: str = "",
    initial_parity_results: list[ParityResult] | None = None,
) -> RepairOutcome:
    """Run bounded repair (max 3 attempts) on repair-split fixtures with 4-way state tracking."""
    manifest = guard_repair_fixtures(
        fixtures,
        fixtures_dir=fixtures_dir,
        split_manifest=split_manifest,
    )
    if max_attempts > MAX_REPAIR_ATTEMPTS:
        max_attempts = MAX_REPAIR_ATTEMPTS

    module_upper = module.strip().upper()
    java_package, java_class = java_coords(module_upper)

    if initial_parity_results is not None:
        baseline_results = list(initial_parity_results)
        baseline_ok = (
            bool(baseline_results)
            and compare_legacy
            and all(r.verdict == ParityVerdict.MATCH for r in baseline_results)
        )
    else:
        baseline_results, baseline_ok = _compile_and_run_java(
            run_id=f"{run_id}-baseline",
            module=module_upper,
            java_package=java_package,
            java_class=java_class,
            java_code=initial_java_code,
            fixtures=fixtures,
            sandbox_client=sandbox_client,
            compare_legacy=compare_legacy,
        )
    baseline_error = any(r.verdict == ParityVerdict.CANDIDATE_ERROR for r in baseline_results)
    baseline_passed_ids = _passing_case_ids(baseline_results) if not baseline_error else set()

    if baseline_ok:
        return RepairOutcome(
            final_java_code=initial_java_code,
            final_parity_results=baseline_results,
            evidence_valid=True,
            has_valid_executable=True,
            attempts=0,
            rollbacks=0,
            status="already_passing",
            attempt_logs=[],
            ledger_entries=[],
            repair_prompts=[],
        )

    best_passing_code: str | None = initial_java_code if baseline_passed_ids else None
    best_passing_results: list[ParityResult] | None = baseline_results if baseline_passed_ids else None
    best_passing_ids: set[str] = set(baseline_passed_ids)

    best_valid_code: str | None = initial_java_code if not baseline_error else None
    best_valid_results: list[ParityResult] | None = baseline_results if not baseline_error else None

    working_code = best_passing_code or best_valid_code or initial_java_code
    working_results = list(baseline_results)
    last_error_kind: Literal["compile_failed", "runtime_failed"] = "compile_failed"
    last_results = list(baseline_results)
    last_candidate_code = initial_java_code
    if baseline_error:
        err_kind, baseline_diag = _classify_candidate_error(baseline_results)
        last_error_kind = "runtime_failed" if err_kind == "runtime_error" else "compile_failed"
        baseline_note = f"Baseline error ({err_kind}): {baseline_diag}"
    else:
        baseline_note = ""

    wrapped_sources, _flags, _fault_injected = wrap_untrusted_sources(sources, numbered=True, fault=fault)
    pic_summary = format_static_pic_summary(analyze_cobol_static_facts(sources), sources=sources)
    attempt_logs: list[RepairAttemptLog] = []
    ledger_entries: list[TokenLedgerEntry] = []
    repair_prompts: list[str] = []
    rollbacks = 0

    for attempt in range(1, max_attempts + 1):
        assert_repair_split_only(fixtures)

        failing = [r for r in working_results if r.verdict != ParityVerdict.MATCH]
        if baseline_error and not attempt_logs and not failing:
            failing = list(baseline_results)
        repair_samples = _select_failing_repair_samples(fixtures, failing)
        prompt = _format_repair_prompt(
            module=module_upper,
            java_package=java_package,
            java_class=java_class,
            current_java=working_code,
            failing_results=failing,
            repair_samples=repair_samples,
            attempt_history=attempt_logs,
            wrapped_sources=wrapped_sources,
            stage2_context=stage2_context,
            pic_summary=pic_summary,
        )
        if baseline_note and not attempt_logs:
            prompt = f"{prompt}\n\nInitial baseline failure detail:\n{baseline_note}"
        _assert_prompt_has_no_heldout(prompt, manifest)
        repair_prompts.append(prompt)

        call_res = gemini_client.generate(
            run_id=run_id,
            feature="repair",
            prompt=prompt,
            fault=fault,
            bypass_cache=True,
        )
        ledger_entries.append(call_res.ledger_entry)
        candidate_code = _strip_code_fences(call_res.text)

        cand_results, cand_ok = _compile_and_run_java(
            run_id=f"{run_id}-repair-{attempt}",
            module=module_upper,
            java_package=java_package,
            java_class=java_class,
            java_code=candidate_code,
            fixtures=fixtures,
            sandbox_client=sandbox_client,
            compare_legacy=compare_legacy,
        )
        raise_if_sandbox_unreachable(cand_results)
        compile_or_runtime_error = any(r.verdict == ParityVerdict.CANDIDATE_ERROR for r in cand_results)
        cand_passed_ids = _passing_case_ids(cand_results) if not compile_or_runtime_error else set()
        last_results = cand_results
        last_candidate_code = candidate_code

        if cand_ok and not compile_or_runtime_error:
            attempt_logs.append(
                RepairAttemptLog(
                    attempt=attempt,
                    status="repaired",
                    passed_count=len(cand_passed_ids),
                    total_count=len(fixtures),
                    detail="All repair fixtures passed.",
                )
            )
            return RepairOutcome(
                final_java_code=candidate_code,
                final_parity_results=cand_results,
                evidence_valid=True,
                has_valid_executable=True,
                attempts=attempt,
                rollbacks=rollbacks,
                status="repaired",
                attempt_logs=attempt_logs,
                ledger_entries=ledger_entries,
                repair_prompts=repair_prompts,
            )

        regressed = (not best_passing_ids.issubset(cand_passed_ids)) or (
            len(cand_passed_ids) < len(best_passing_ids)
        )

        if not regressed and not has_repairable_failure(cand_results):
            # The rest was skipped or COBOL itself failed, so another model call cannot change it.
            detail = f"{len(cand_passed_ids)}/{len(fixtures)} matched; the rest could not be compared with COBOL."
            attempt_logs.append(
                RepairAttemptLog(
                    attempt=attempt,
                    status="mismatch",
                    passed_count=len(cand_passed_ids),
                    total_count=len(fixtures),
                    detail=detail,
                )
            )
            return RepairOutcome(
                final_java_code=candidate_code,
                final_parity_results=cand_results,
                evidence_valid=False,
                has_valid_executable=True,
                attempts=attempt,
                rollbacks=rollbacks,
                status="not_repairable",
                attempt_logs=attempt_logs,
                ledger_entries=ledger_entries,
                repair_prompts=repair_prompts,
            )

        if compile_or_runtime_error or regressed:
            err_kind, err_diag = (
                _classify_candidate_error(cand_results)
                if compile_or_runtime_error
                else ("reverted_on_regression", f"Dropped previously passing case(s): {sorted(best_passing_ids - cand_passed_ids)}")
            )
            if compile_or_runtime_error:
                last_error_kind = "runtime_failed" if err_kind == "runtime_error" else "compile_failed"

            # Revert working_code strictly to last valid snapshot (best passing > best valid > initial).
            working_code = best_passing_code or best_valid_code or initial_java_code
            working_results = list(best_passing_results or best_valid_results or cand_results)

            if len(best_passing_ids) > 0:
                rollbacks += 1
                log_status: Literal["reverted_on_regression", "compile_error", "runtime_error"] = "reverted_on_regression"
                detail = f"Reverted working draft to best passing snapshot; failed candidate error: {err_diag}"
            else:
                log_status = "compile_error" if err_kind == "compile_error" else ("runtime_error" if err_kind == "runtime_error" else "reverted_on_regression")
                detail = f"Preserved prior valid draft; failed candidate error: {err_diag}"

            attempt_logs.append(
                RepairAttemptLog(
                    attempt=attempt,
                    status=log_status,
                    passed_count=len(cand_passed_ids),
                    total_count=len(fixtures),
                    detail=detail[:600],
                )
            )
            continue

        # Candidate compiles, executes cleanly, and preserves every previously passing case.
        # Advance working_code/results and best_valid_code/results on both strict improvements and ties.
        best_valid_code = candidate_code
        best_valid_results = list(cand_results)
        working_code = candidate_code
        working_results = list(cand_results)

        if len(cand_passed_ids) > len(best_passing_ids):
            best_passing_code = candidate_code
            best_passing_results = list(cand_results)
            best_passing_ids = set(cand_passed_ids)
            detail = f"Parity improved to {len(cand_passed_ids)}/{len(fixtures)}; promoted best passing snapshot."
        else:
            detail = f"Valid candidate preserved {len(cand_passed_ids)}/{len(fixtures)} passing cases; advanced working draft."

        attempt_logs.append(
            RepairAttemptLog(
                attempt=attempt,
                status="mismatch",
                passed_count=len(cand_passed_ids),
                total_count=len(fixtures),
                detail=detail,
            )
        )

    attempt_logs.append(
        RepairAttemptLog(
            attempt=max_attempts,
            status="escalated",
            passed_count=len(best_passing_ids),
            total_count=len(fixtures),
            detail=f"Exhausted {max_attempts} bounded repair attempts.",
        )
    )

    if best_passing_code is not None and best_passing_results is not None:
        return RepairOutcome(
            final_java_code=best_passing_code,
            final_parity_results=best_passing_results,
            evidence_valid=False,
            has_valid_executable=True,
            attempts=max_attempts,
            rollbacks=rollbacks,
            status="escalated",
            attempt_logs=attempt_logs,
            ledger_entries=ledger_entries,
            repair_prompts=repair_prompts,
        )

    if best_valid_code is not None and best_valid_results is not None:
        return RepairOutcome(
            final_java_code=best_valid_code,
            final_parity_results=best_valid_results,
            evidence_valid=False,
            has_valid_executable=True,
            attempts=max_attempts,
            rollbacks=rollbacks,
            status="escalated",
            attempt_logs=attempt_logs,
            ledger_entries=ledger_entries,
            repair_prompts=repair_prompts,
        )

    return RepairOutcome(
        final_java_code=last_candidate_code,
        final_parity_results=last_results,
        evidence_valid=False,
        has_valid_executable=False,
        attempts=max_attempts,
        rollbacks=rollbacks,
        status=last_error_kind,
        attempt_logs=attempt_logs,
        ledger_entries=ledger_entries,
        repair_prompts=repair_prompts,
    )
