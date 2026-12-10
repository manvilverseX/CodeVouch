"""B2 pipeline arm and held-out parity scoring (eval/PROTOCOL.md sections 3, 4.3 and 5)."""

from __future__ import annotations

import base64
from typing import Any

from backend.core.contracts import CanonicalFixture, ParityVerdict, SandboxKind, SandboxRunRequest, SandboxStatus
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.sandboxes.gnucobol.valengn_driver import build_valengn_run_request
from backend.stages.repair_loop import run_bounded_repair
from backend.stages.stage1_rules import extract_rules_detailed, load_module_sources
from backend.stages.stage3_translate import compare_channel_outputs, declared_channels, translate_and_verify
from eval.mutation import REPORT, SAMPLES_DIR, intcalc_request


def _text(outputs: dict[str, str], key: str) -> str:
    return base64.b64decode(outputs.get(key, "")).decode("utf-8", errors="replace")


class OracleSandboxClient(SandboxClient):
    """sandbox-cobol cannot build INTCALC's input file from case.json yet, so route it via eval/intcalc_driver.cbl."""

    def run_cobol(self, req: SandboxRunRequest):
        if req.entrypoint != "INTCALC":
            return super().run_cobol(req)
        case = CanonicalFixture.model_validate_json(base64.b64decode(req.workdir_files["case.json"]))
        source = (SAMPLES_DIR / "INTCALC.cbl").read_text(encoding="utf-8").replace("\r\n", "\n")
        return super().run_cobol(intcalc_request(source, case))


def score_heldout(
    module: str,
    java_source: str,
    cases: list[dict[str, Any]],
    client: SandboxClient,
) -> list[dict[str, str]]:
    """Compare Java with COBOL on each held-out case. Every arm is scored by this one function."""
    from eval.baselines import java_request

    channel = declared_channels(module)[0]
    key = REPORT if channel.value == REPORT else "stdout"
    results: list[dict[str, str]] = []
    for raw in cases:
        case = CanonicalFixture.model_validate(raw)
        try:
            java = client.run_java(java_request(module, java_source, case.model_dump(mode="json")))
            if java.status != SandboxStatus.OK:
                verdict = ParityVerdict.CANDIDATE_ERROR.value
            else:
                if module.upper() == "VALENGN":
                    cobol_req = build_valengn_run_request(case.model_dump(mode="json"))
                else:
                    cobol_req = SandboxRunRequest(
                        job_id=f"score-{case.case_id}",
                        kind=SandboxKind.RUN,
                        workdir_files={"case.json": base64.b64encode(case.model_dump_json().encode()).decode()},
                        entrypoint=module.upper(),
                        env={"AS_OF_DATE": case.as_of_date},
                    )
                cobol = client.run_cobol(cobol_req)
                if cobol.status != SandboxStatus.OK:
                    verdict = ParityVerdict.LEGACY_ERROR.value
                else:
                    verdict = compare_channel_outputs(
                        case_id=case.case_id,
                        channel=channel,
                        legacy_text=_text(cobol.outputs, key),
                        candidate_text=_text(java.outputs, key),
                    ).verdict.value
        except SandboxClientError:
            verdict = "infra_error"
        results.append({"case_id": case.case_id, "verdict": verdict})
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
