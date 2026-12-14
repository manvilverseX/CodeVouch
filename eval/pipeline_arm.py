"""B2 pipeline arm and held-out parity scoring (eval/PROTOCOL.md sections 3, 4.3 and 5)."""

from __future__ import annotations

from typing import Any

from backend.core.contracts import CanonicalFixture, ParityVerdict, SandboxStatus
from backend.core.evidence import persist_run_artifacts, save_model_reply
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.stages.stage1_rules import extract_rules_detailed
from backend.stages.stage2_tests import (
    Stage2Error,
    Stage2Outcome,
    format_stage2_counterexamples,
    validate_rules_against_cobol,
)
from backend.stages.stage3_translate import (
    build_legacy_run_request,
    compare_case_outputs,
    declared_channels,
    translate_and_verify_detailed,
)


def score_heldout(
    module: str,
    java_source: str,
    cases: list[dict[str, Any]],
    client: SandboxClient,
) -> list[dict[str, Any]]:
    """Compare Java with COBOL on each held-out case. Every arm is scored by this one function.

    The COBOL side goes through build_legacy_run_request, the same oracle Stage 3 uses.
    """
    from eval.baselines import java_request

    module = module.strip().upper()
    channel = declared_channels(module)[0]
    results: list[dict[str, Any]] = []
    for raw in cases:
        case = CanonicalFixture.model_validate(raw)
        parity = None
        try:
            java = client.run_java(java_request(module, java_source, case.model_dump(mode="json")))
            if java.status != SandboxStatus.OK or java.exit_code != 0:
                verdict = ParityVerdict.CANDIDATE_ERROR.value
            else:
                cobol = client.run_cobol(build_legacy_run_request(module, case, job_id=f"score-{case.case_id}"))
                if cobol.status != SandboxStatus.OK or cobol.exit_code != 0:
                    verdict = ParityVerdict.LEGACY_ERROR.value
                else:
                    # Same C3 comparator as Stage 3 and the repair loop (copybook-aware for INTEREST.RPT).
                    parity = compare_case_outputs(
                        module=module,
                        case_id=case.case_id,
                        channel=channel,
                        legacy_outputs=cobol.outputs,
                        candidate_outputs=java.outputs,
                    )
                    verdict = parity.verdict.value
        except SandboxClientError:
            verdict = "infra_error"
        except (ValueError, TypeError):
            # The held-out fixture does not fit the module's input layout: the oracle cannot run it.
            verdict = ParityVerdict.LEGACY_ERROR.value
        row: dict[str, Any] = {"case_id": case.case_id, "verdict": verdict}
        if parity is not None and parity.diffs:
            # Record-level detail: which output records and fields diverged.
            row["mismatched_records"] = sorted({d.record for d in parity.diffs})
            row["fields"] = sorted({d.field for d in parity.diffs})
        results.append(row)
    return results


def run_b2(
    module: str,
    run_id: str,
    repair_cases: list[dict[str, Any]],
    gemini: GeminiClient,
    sandbox: SandboxClient,
) -> dict[str, Any]:
    """Full 3-stage CodeVouch pipeline (Stage 1 -> Stage 2 -> Stage 3 + bounded repair) on repair cases only.

    Token use across Stage 1, Stage 2, Stage 3, and all repair iterations is read from gemini.ledger by the caller.
    """
    module = module.upper()
    gemini.on_reply = save_model_reply
    fixtures = [CanonicalFixture.model_validate(c) for c in repair_cases]
    stage1 = extract_rules_detailed(module=module, run_id=run_id, gemini_client=gemini)
    rules = stage1.rules

    stage2_outcome: Stage2Outcome | None = None
    stage2_context = ""
    stage2_meta: dict[str, Any] = {}
    try:
        stage2_outcome = validate_rules_against_cobol(
            module=module,
            rules=rules,
            fixtures=fixtures,
            sandbox_client=sandbox,
            gemini_client=gemini,
            run_id=run_id,
            enforce_repair_only=True,
        )
        stage2_context = format_stage2_counterexamples(stage2_outcome)
        stage2_meta = {
            "status": "ok",
            "total_cases": stage2_outcome.total_cases,
            "passed_cases": stage2_outcome.passed_cases,
            "failed_cases": stage2_outcome.failed_cases,
            "pass_rate": str(stage2_outcome.rule_validation_pass_rate),
            "statement_coverage": str(stage2_outcome.coverage.statement_coverage),
            "paragraph_coverage": str(stage2_outcome.coverage.paragraph_coverage),
        }
    except Stage2Error as exc:
        if "C15" in exc.code or "HELDOUT" in exc.code:
            raise
        stage2_meta = {"status": "failed", "code": exc.code, "error": exc.message[:500]}
        return {
            "java_source": "",
            "status": "stage2_failed",
            "error": exc.message[:500],
            "retry_count": 0,
            "rollback_count": 0,
            "repair_status": "skipped",
            "stage2": stage2_meta,
        }

    stage3 = translate_and_verify_detailed(
        module=module,
        run_id=run_id,
        rules=rules,
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=sandbox,
        enable_repair=True,
        stage2_context=stage2_context,
    )
    java_source = stage3.java_code or "".join(c.java_code for c in stage3.changes)
    seen_p: set[tuple[str, str]] = set()
    parity = []
    for c in stage3.changes:
        for p in c.parity_results:
            k = (p.case_id, p.channel.value)
            if k not in seen_p:
                seen_p.add(k)
                parity.append(p)
    outcome: dict[str, Any] = {
        "retry_count": stage3.repair_attempts,
        "rollback_count": stage3.rollbacks,
        "repair_status": stage3.repair_status,
        "stage2": stage2_meta,
    }

    persist_run_artifacts(
        run_id=run_id,
        module=module,
        rules=rules,
        stage2_outcome=stage2_outcome,
        stage3_outcome=stage3,
        token_ledger=list(gemini.ledger),
        audit_head_hash=None,
    )

    # Same meaning as B0/B1: "passed" is compiles and runs. Parity is reported on the held-out set.
    status, error = "passed", None
    broken = [r for r in parity if r.verdict in (ParityVerdict.CANDIDATE_ERROR, ParityVerdict.LEGACY_ERROR)]
    if broken:
        first = broken[0].diffs[0] if broken[0].diffs else None
        field = first.field if first else "sandbox_cobol"
        status = {"javac": "compile_failed", "c16_structure": "compile_failed", "runtime": "runtime_failed"}.get(
            field, "infra_failed"
        )
        error = (first.candidate if first else "legacy run failed")[:500]
    return {**outcome, "java_source": java_source, "status": status, "error": error}
