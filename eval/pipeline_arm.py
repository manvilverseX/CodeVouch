"""B2 pipeline arm and held-out parity scoring (eval/PROTOCOL.md sections 3, 4.3 and 5)."""

from __future__ import annotations

from typing import Any

from backend.core.contracts import CanonicalFixture, ParityVerdict, SandboxStatus
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.stages.repair_loop import run_bounded_repair
from backend.stages.stage1_rules import extract_rules_detailed, load_module_sources
from backend.stages.stage3_translate import (
    build_legacy_run_request,
    compare_case_outputs,
    declared_channels,
    translate_and_verify,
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
    """Stage 1, then Stage 3 with the bounded repair loop, using repair-split cases only.

    Calls the repair loop here (as translate_and_verify does) because that wrapper drops
    the attempt and rollback counts. Token use is read from gemini.ledger by the caller.
    """
    module = module.upper()
    fixtures = [CanonicalFixture.model_validate(c) for c in repair_cases]
    rules = extract_rules_detailed(module=module, run_id=run_id, gemini_client=gemini).rules
    changes, _ = translate_and_verify(
        module=module,
        run_id=run_id,
        rules=rules,
        fixtures=fixtures,
        gemini_client=gemini,
        sandbox_client=sandbox,
    )
    java_source = changes[0].java_code
    parity = changes[0].parity_results
    outcome: dict[str, Any] = {"retry_count": 0, "rollback_count": 0, "repair_status": "passed_first_time"}

    if not changes[0].evidence_valid:
        repair = run_bounded_repair(
            run_id=run_id,
            module=module,
            initial_java_code=java_source,
            fixtures=fixtures,
            sources=load_module_sources(module),
            gemini_client=gemini,
            sandbox_client=sandbox,
        )
        java_source, parity = repair.final_java_code, repair.final_parity_results
        outcome = {"retry_count": repair.attempts, "rollback_count": repair.rollbacks, "repair_status": repair.status}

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
