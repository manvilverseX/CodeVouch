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
from backend.stages.stage3_translate import (
    Stage3Error,
    _compile_and_run_java,
    _strip_code_fences,
    java_coords,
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
    attempts: int = Field(..., ge=0)
    rollbacks: int = Field(..., ge=0)
    status: Literal["already_passing", "repaired", "escalated"]
    attempt_logs: list[RepairAttemptLog] = Field(default_factory=list)
    ledger_entries: list[TokenLedgerEntry] = Field(default_factory=list)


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
) -> SplitManifest:
    """C15 fail-closed guard: every repair fixture must be split=='repair' AND registered as repair
    in the frozen, integrity-checked fixtures/<MODULE>/split.json. A held-out case_id relabelled
    'repair' in a request, an unregistered case, or a missing/tampered manifest all stop the loop.
    Returns the verified manifest for the prompt leakage scan.
    """
    assert_repair_split_only(fixtures)
    base_dir = fixtures_dir or DEFAULT_FIXTURES_DIR
    try:
        enforce_repair_split_guard(fixtures, fixtures_dir=base_dir)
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


def _format_repair_prompt(
    *,
    module: str,
    java_package: str,
    java_class: str,
    current_java: str,
    failing_results: list[ParityResult],
    wrapped_sources: str,
) -> str:
    diffs_json = json.dumps([r.model_dump(mode="json") for r in failing_results], indent=2)
    return (
        f"{UNTRUSTED_DATA_SYSTEM_RULE}\n\n"
        f"Repair the Java translation for COBOL module {module}.\n"
        f"Preserve C16 packaging: package {java_package}; public class {java_class}; "
        "main(String[] args) with BigDecimal (RoundingMode.HALF_UP for ROUNDED, RoundingMode.DOWN for truncation) "
        "and java.time.Clock from as_of_date.\n"
        "Return ONLY the complete corrected Java source file.\n\n"
        f"Observed failures on repair fixtures:\n{diffs_json}\n\n"
        f"Current Java code:\n```java\n{current_java}\n```\n\n"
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
) -> RepairOutcome:
    """Run bounded repair (max 3 attempts) on repair-split fixtures with snapshot rollback."""
    manifest = guard_repair_fixtures(fixtures, fixtures_dir=fixtures_dir)
    if max_attempts > MAX_REPAIR_ATTEMPTS:
        max_attempts = MAX_REPAIR_ATTEMPTS

    module_upper = module.strip().upper()
    java_package, java_class = java_coords(module_upper)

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
    baseline_passed_ids = _passing_case_ids(baseline_results)

    if baseline_ok:
        return RepairOutcome(
            final_java_code=initial_java_code,
            final_parity_results=baseline_results,
            evidence_valid=True,
            attempts=0,
            rollbacks=0,
            status="already_passing",
            attempt_logs=[],
            ledger_entries=[],
        )

    best_code = initial_java_code
    best_results = baseline_results
    best_passed_ids = set(baseline_passed_ids)

    wrapped_sources, _flags, _fault_injected = wrap_untrusted_sources(sources, numbered=True, fault=fault)
    attempt_logs: list[RepairAttemptLog] = []
    ledger_entries: list[TokenLedgerEntry] = []
    rollbacks = 0

    for attempt in range(1, max_attempts + 1):
        assert_repair_split_only(fixtures)

        failing = [r for r in best_results if r.verdict != ParityVerdict.MATCH]
        prompt = _format_repair_prompt(
            module=module_upper,
            java_package=java_package,
            java_class=java_class,
            current_java=best_code,
            failing_results=failing,
            wrapped_sources=wrapped_sources,
        )
        _assert_prompt_has_no_heldout(prompt, manifest)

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
        cand_passed_ids = _passing_case_ids(cand_results)

        if cand_ok:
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
                attempts=attempt,
                rollbacks=rollbacks,
                status="repaired",
                attempt_logs=attempt_logs,
                ledger_entries=ledger_entries,
            )

        regressed = (not best_passed_ids.issubset(cand_passed_ids)) or (
            len(cand_passed_ids) < len(best_passed_ids)
        )
        compile_or_runtime_error = any(r.verdict == ParityVerdict.CANDIDATE_ERROR for r in cand_results)

        if regressed or (compile_or_runtime_error and len(best_passed_ids) > 0):
            rollbacks += 1
            attempt_logs.append(
                RepairAttemptLog(
                    attempt=attempt,
                    status="reverted_on_regression",
                    passed_count=len(cand_passed_ids),
                    total_count=len(fixtures),
                    detail="Reverted to last passing snapshot after regression or error.",
                )
            )
            continue

        if len(cand_passed_ids) > len(best_passed_ids):
            best_code = candidate_code
            best_results = cand_results
            best_passed_ids = cand_passed_ids

        attempt_logs.append(
            RepairAttemptLog(
                attempt=attempt,
                status="compile_error" if compile_or_runtime_error else "mismatch",
                passed_count=len(cand_passed_ids),
                total_count=len(fixtures),
                detail="Repair attempt did not pass all repair fixtures.",
            )
        )

    attempt_logs.append(
        RepairAttemptLog(
            attempt=max_attempts,
            status="escalated",
            passed_count=len(best_passed_ids),
            total_count=len(fixtures),
            detail=f"Escalated after {max_attempts} bounded repair attempts.",
        )
    )
    return RepairOutcome(
        final_java_code=best_code,
        final_parity_results=best_results,
        evidence_valid=False,
        attempts=max_attempts,
        rollbacks=rollbacks,
        status="escalated",
        attempt_logs=attempt_logs,
        ledger_entries=ledger_entries,
    )
