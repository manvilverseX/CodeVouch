"""B0 (one-shot), B1 (compiler-error retry) and B2 (full pipeline) benchmark arms (C1, C13, C16)."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
PRICING_PATH = REPO_ROOT / "eval" / "pricing.json"
RUNS_DIR = REPO_ROOT / "reports" / "runs"

COPY_RE = re.compile(r"^\s*COPY\s+([A-Z0-9_-]+)\s*\.", re.IGNORECASE | re.MULTILINE)
FENCE_RE = re.compile(r"^```(?:java)?\s*\n(.*?)\n```\s*$", re.DOTALL | re.IGNORECASE)


@dataclass
class LLMResult:
    text: str
    model_id: str
    prompt_tokens: int
    completion_tokens: int
    served_model: str | None = None


@dataclass
class SandboxResult:
    ok: bool
    stage: str  # "compile" | "runtime" | "infra" | "ok"
    stderr: str = ""
    exit_code: int = 0


LLMCallable = Callable[[str, str, str], LLMResult]  # (run_id, feature, prompt) -> LLMResult
SandboxCallable = Callable[[str, str, dict[str, Any]], SandboxResult]  # (module, java_source, case) -> SandboxResult


def _git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


FIXTURES_DIR = REPO_ROOT / "fixtures"


def load_canonical_cases(module: str, fixtures_dir: Path | None = None) -> tuple[list[dict[str, Any]], str]:
    """All canonical C2 fixtures for a module, checked against its frozen split.json (C15).

    Returns (cases, split manifest integrity hash). Fails if the manifest is missing or tampered,
    if any case's split disagrees with the manifest, or if there is no held-out case to score:
    a benchmark run without held-out cases would report nothing.
    """
    from backend.sandboxes.fixture_split import load_split_manifest
    from backend.stages.stage2_tests import load_module_cases

    base = fixtures_dir or FIXTURES_DIR
    module_upper = module.strip().upper()
    manifest = load_split_manifest(base / module_upper / "split.json")
    fixtures = load_module_cases(module_upper, fixtures_dir=base)
    expected = {cid: "repair" for cid in manifest.repair_case_ids}
    expected.update({cid: "heldout" for cid in manifest.heldout_case_ids})
    actual = {fx.case_id: fx.split.value for fx in fixtures}
    if actual != expected:
        raise ValueError(f"{module_upper} fixtures do not match split.json (case ids or splits differ).")
    if not manifest.heldout_case_ids:
        raise ValueError(f"{module_upper} split.json has no held-out cases to score.")
    return [fx.model_dump(mode="json") for fx in fixtures], manifest.integrity_sha256


def generation_settings(gemini_client: Any = None) -> dict[str, Any]:
    """The C13 sampling settings every arm runs with (read from the shared GeminiClient)."""
    from backend.core.gemini_client import GeminiClient

    client = gemini_client if gemini_client is not None else GeminiClient()
    return {"temperature": str(client._get_temperature()), "seed": client._get_seed()}


def load_pricing(pricing_path: Path = PRICING_PATH) -> dict[str, Any]:
    return json.loads(pricing_path.read_text(encoding="utf-8"))


def compute_cost_usd(
    model_id: str,
    prompt_tokens: int,
    completion_tokens: int,
    pricing: dict[str, Any] | None = None,
) -> str:
    """Compute list-price-equivalent USD cost using Decimal strings from eval/pricing.json."""
    table = (pricing or load_pricing()).get("models", {})
    rates = table.get(model_id)
    if not rates:
        return "0.000000"
    in_rate = Decimal(str(rates["input_per_1m_usd"]))
    out_rate = Decimal(str(rates["output_per_1m_usd"]))
    cost = (Decimal(prompt_tokens) * in_rate + Decimal(completion_tokens) * out_rate) / Decimal("1000000")
    return f"{cost:.6f}"


def load_cobol_with_copybooks(module: str, samples_dir: Path = SAMPLES_DIR) -> tuple[str, dict[str, str]]:
    """Read <MODULE>.cbl and any referenced COPY <NAME>. copybooks."""
    cbl_path = samples_dir / f"{module.upper()}.cbl"
    if not cbl_path.is_file():
        raise FileNotFoundError(f"COBOL module not found: {cbl_path}")
    source = cbl_path.read_text(encoding="utf-8")
    copybooks: dict[str, str] = {}
    for name in COPY_RE.findall(source):
        cpy_path = samples_dir / f"{name.upper()}.cpy"
        if cpy_path.is_file():
            copybooks[cpy_path.name] = cpy_path.read_text(encoding="utf-8")
    return source, copybooks


def strip_java_fences(text: str) -> str:
    match = FENCE_RE.match(text.strip())
    return match.group(1) if match else text.strip()


def build_c16_prompt(module: str, cobol_source: str, copybooks: dict[str, str]) -> str:
    """Build the B0/B1 translation prompt.

    The packaging and case.json I/O contract is the same c16_translation_spec text B2's Stage 3
    prompt uses, so the arms differ only in the feedback they get (eval/PROTOCOL.md section 3).
    """
    from backend.stages.stage3_translate import c16_translation_spec

    mod_upper = module.upper()
    copy_section = "\n\n".join(f"--- {name} ---\n{body}" for name, body in sorted(copybooks.items()))
    return (
        f"Translate the COBOL module {mod_upper}.cbl into a single Java 17 source file.\n"
        f"{c16_translation_spec(mod_upper)}"
        "Return ONLY valid Java source code (no commentary).\n\n"
        f"--- {mod_upper}.cbl ---\n{cobol_source}\n\n"
        f"{copy_section}"
    ).strip()


def build_b1_retry_prompt(base_prompt: str, prior_java: str, error_text: str, attempt: int) -> str:
    """Build B1 compiler/runtime-error-only retry prompt (no COBOL oracle or semantic diff)."""
    return (
        f"{base_prompt}\n\n"
        f"--- Previous Java Attempt (retry {attempt}) ---\n{prior_java}\n\n"
        f"--- sandbox-java compiler/runtime error ---\n{error_text}\n\n"
        f"Fix the Java compilation or runtime error above and return ONLY the corrected Java source."
    )


def default_gemini_caller(gemini_client: Any = None) -> LLMCallable:
    """Call Manvil's shared GeminiClient (C13) with C12 fault propagation."""
    try:
        from backend.core.gemini_client import GeminiClient  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "backend.core.gemini_client is not available on this branch yet; "
            "merge backend/core or pass llm_fn explicitly."
        ) from exc
    from backend.audit.faults import get_active_fault

    client = gemini_client or GeminiClient()

    def _call(run_id: str, feature: str, prompt: str) -> LLMResult:
        # "stage3" for initial pass and "repair" for compile retries so B1 and B2 resolve identical feature models.
        resolved_feature = "repair" if "retry" in feature else "stage3"
        res = client.generate(run_id=run_id, feature=resolved_feature, prompt=prompt, fault=get_active_fault())
        return LLMResult(
            text=res.text,
            model_id=res.model,
            prompt_tokens=res.ledger_entry.prompt_tokens,
            completion_tokens=res.ledger_entry.completion_tokens,
            served_model=res.ledger_entry.served_model,
        )

    return _call


def java_request(module: str, java_source: str, case: dict[str, Any]) -> Any:
    """C1 request that compiles and runs a C16 translation on one case (same request as Stage 3)."""
    from backend.stages.stage3_translate import build_java_run_request

    return build_java_run_request(
        module=module,
        java_code=java_source,
        case_json=json.dumps(case),
        as_of_date=str(case.get("as_of_date", "")),
        job_id=f"baseline-{case.get('case_id', 'unknown')}",
    )


def default_sandbox_java_caller(sandbox_url: str | None = None, client: Any = None) -> SandboxCallable:
    """Compile and run a Java translation in sandbox-java through the shared C1 client."""
    from backend.core.contracts import SandboxStatus
    from backend.core.sandbox_client import SandboxClient, SandboxClientError

    client = client or SandboxClient(java_url=sandbox_url)

    def _run(module: str, java_source: str, case: dict[str, Any]) -> SandboxResult:
        try:
            resp = client.run_java(java_request(module, java_source, case))
        except SandboxClientError as exc:
            # The sandbox being down is not the model's fault, so it must not trigger a retry.
            return SandboxResult(ok=False, stage="infra", stderr=str(exc), exit_code=1)

        if resp.status == SandboxStatus.OK:
            return SandboxResult(ok=True, stage="ok")
        log = "".join(
            base64.b64decode(resp.outputs.get(key, "")).decode("utf-8", errors="replace")
            for key in ("stderr", "stdout")
        )
        stage = "compile" if resp.status == SandboxStatus.COMPILE_ERROR else "runtime"
        return SandboxResult(ok=False, stage=stage, stderr=log, exit_code=resp.exit_code or 1)

    return _run


def run_baseline(
    *,
    arm: str,
    module: str,
    run_id: str,
    cases: list[dict[str, Any]] | None = None,
    llm_fn: LLMCallable | None = None,
    sandbox_fn: SandboxCallable | None = None,
    runs_dir: Path | None = None,
    max_b1_retries: int = 3,
    gemini_client: Any = None,
    sandbox_client: Any = None,
    split_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Run one arm once and append its manifest to JSONL.

    B0 has no retries, B1 up to 3 compiler/runtime retries, B2 is the CodeVouch pipeline.
    Cases marked split="heldout" are never shown to any arm; they only score the final Java.
    """
    norm_arm = arm.upper()
    if norm_arm not in {"B0", "B1", "B2"}:
        raise ValueError(f"Unsupported arm '{arm}'; expected 'B0', 'B1' or 'B2'.")

    start_ms = time.perf_counter_ns() // 1_000_000
    cobol_source, copybooks = load_cobol_with_copybooks(module)
    base_prompt = build_c16_prompt(module, cobol_source, copybooks)
    all_cases = cases or [{"case_id": f"{module.upper()}-SMOKE-001", "as_of_date": "20261209"}]
    case_list = [c for c in all_cases if c.get("split") != "heldout"]
    heldout = [c for c in all_cases if c.get("split") == "heldout"]
    if not case_list:
        raise ValueError("No repair-split cases: the arms need at least one case to run against.")
    pricing = load_pricing()

    prompt_tokens = 0
    completion_tokens = 0
    total_cost = Decimal("0")
    model_ids: set[str] = set()
    served_ids: set[str | None] = set()
    retry_count = 0
    max_retries = 0 if norm_arm == "B0" else max_b1_retries

    rollback_count = 0
    repair_status: str | None = None
    java_source = ""
    status = "passed"
    error_msg: str | None = None
    case_verdicts: list[dict[str, Any]] = []

    stage2_meta: dict[str, Any] | None = None
    if norm_arm == "B2":
        from backend.core.gemini_client import GeminiClient
        from backend.core.sandbox_client import SandboxClient, SandboxClientError
        from eval.pipeline_arm import run_b2

        gemini = gemini_client or GeminiClient()
        sandbox_client = sandbox_client or SandboxClient()
        try:
            result = run_b2(module, run_id, case_list, gemini, sandbox_client)
            java_source, status, error_msg = result["java_source"], result["status"], result["error"]
            retry_count, rollback_count = result["retry_count"], result["rollback_count"]
            repair_status = result["repair_status"]
            stage2_meta = result.get("stage2")
        except SandboxClientError as exc:
            status = "infra_failed"
            error_msg = str(exc)
        except Exception as exc:
            status = "llm_failed"
            error_msg = str(exc)
        # The ledger holds every call (rules, translation, repairs), including ones before a failure.
        for entry in gemini.ledger:
            prompt_tokens += entry.prompt_tokens
            completion_tokens += entry.completion_tokens
            total_cost += Decimal(compute_cost_usd(entry.model, entry.prompt_tokens, entry.completion_tokens, pricing))
            model_ids.add(entry.model)
            served_ids.add(entry.served_model)
    else:
        llm = llm_fn or (default_gemini_caller(gemini_client) if gemini_client is not None else default_gemini_caller())
        sandbox = sandbox_fn or default_sandbox_java_caller()

        try:
            res = llm(run_id, f"baseline_{norm_arm.lower()}", base_prompt)
            java_source = strip_java_fences(res.text)
            prompt_tokens += res.prompt_tokens
            completion_tokens += res.completion_tokens
            total_cost += Decimal(compute_cost_usd(res.model_id, res.prompt_tokens, res.completion_tokens, pricing))
            model_ids.add(res.model_id)
            served_ids.add(res.served_model)
        except Exception as exc:
            status = "llm_failed"
            error_msg = str(exc)

        if status == "passed":
            for attempt in range(max_retries + 1):
                case_verdicts = []
                first_failure: SandboxResult | None = None
                for case in case_list:
                    sb = sandbox(module, java_source, case)
                    case_verdicts.append(
                        {
                            "case_id": case.get("case_id", "unknown"),
                            "ok": sb.ok,
                            "stage": sb.stage,
                            "exit_code": sb.exit_code,
                        }
                    )
                    if not sb.ok and first_failure is None:
                        first_failure = sb

                if first_failure is None:
                    status = "passed"
                    error_msg = None
                    break

                status = {"compile": "compile_failed", "infra": "infra_failed"}.get(first_failure.stage, "runtime_failed")
                error_msg = first_failure.stderr
                if attempt >= max_retries or first_failure.stage == "infra":
                    break

                retry_count += 1
                retry_prompt = build_b1_retry_prompt(base_prompt, java_source, first_failure.stderr, retry_count)
                try:
                    res = llm(run_id, f"baseline_{norm_arm.lower()}_retry", retry_prompt)
                    java_source = strip_java_fences(res.text)
                    prompt_tokens += res.prompt_tokens
                    completion_tokens += res.completion_tokens
                    total_cost += Decimal(compute_cost_usd(res.model_id, res.prompt_tokens, res.completion_tokens, pricing))
                    model_ids.add(res.model_id)
                    served_ids.add(res.served_model)
                except Exception as exc:
                    status = "llm_failed"
                    error_msg = str(exc)
                    break

    wall_time_ms = max(0, (time.perf_counter_ns() // 1_000_000) - start_ms)

    heldout_results: list[dict[str, str]] = []
    if heldout:
        if status == "infra_failed" and not java_source.strip():
            # The sandbox was down: the inputs were not scored, which is not a failure of the Java.
            heldout_results = [{"case_id": c["case_id"], "verdict": "infra_error"} for c in heldout]
        elif status in {"llm_failed", "compile_failed", "stage2_failed"} or not java_source.strip():
            # No runnable Java: every held-out case counts as failed, none are dropped.
            heldout_results = [{"case_id": c["case_id"], "verdict": "candidate_error"} for c in heldout]
        else:
            from backend.core.sandbox_client import SandboxClient
            from eval.pipeline_arm import score_heldout

            heldout_results = score_heldout(module, java_source, heldout, sandbox_client or SandboxClient())

    from backend.core.case_json import CASE_JSON_HELPER_SHA256

    manifest = {
        "run_id": run_id,
        "commit_sha": _git_sha(),
        "arm": norm_arm,
        "module": module.upper(),
        "model_ids": sorted(model_ids),
        # What the provider says answered; a retired model id can be redirected.
        "served_model_ids": sorted(m for m in served_ids if m),
        "case_json_helper_sha256": CASE_JSON_HELPER_SHA256,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": f"{total_cost:.6f}",
        "wall_time_ms": wall_time_ms,
        "retry_count": retry_count,
        "rollback_count": rollback_count,
        "repair_status": repair_status,
        "heldout": heldout_results,
        "heldout_total": len(heldout_results),
        "heldout_matched": sum(1 for h in heldout_results if h.get("verdict") == "match"),
        "split_manifest_sha256": split_manifest_sha256,
        "generation": generation_settings(gemini_client),
        "cost_basis": "list_price_equivalent",
        "status": status,
        "cases": case_verdicts,
        "error": error_msg,
    }
    if stage2_meta is not None:
        manifest["stage2"] = stage2_meta

    runs_dir = runs_dir or RUNS_DIR
    runs_dir.mkdir(parents=True, exist_ok=True)
    out_path = runs_dir / f"{run_id}.jsonl"
    with out_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(manifest, sort_keys=True) + "\n")

    # Save whole Java, split units, and held-out evidence for B0, B1, and B2 so runs can be accepted later.
    if java_source.strip():
        art_dir = REPO_ROOT / "reports" / "artifacts" / runs_dir.name / run_id
        art_dir.mkdir(parents=True, exist_ok=True)
        (art_dir / "final_translation.java").write_text(java_source, encoding="utf-8")
        from backend.stages.change_units import build_change_units
        from backend.stages.stage1_rules import load_module_sources

        cobol_file = f"{module.upper()}.cbl"
        cobol_src = load_module_sources(module.upper()).get(cobol_file, "")
        units, _ = build_change_units(
            run_id=run_id,
            module=module.upper(),
            java_package=f"com.codevouch.gen.{module.lower()}",
            java_class=f"{module.capitalize()}Translation",
            java_code=java_source,
            cobol_source=cobol_src,
            cobol_file=cobol_file,
            rules=[],
            parity_results=[],
            evidence_valid=status == "passed",
            updated_at="",
        )
        (art_dir / "units.json").write_text(
            json.dumps([u.model_dump(mode="json") for u in units], indent=2),
            encoding="utf-8",
        )
        (art_dir / "parity_results.json").write_text(
            json.dumps(heldout_results, indent=2),
            encoding="utf-8",
        )

    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one CodeVouch benchmark arm on a COBOL module")
    parser.add_argument("--arm", required=True, choices=["B0", "B1", "B2"])
    parser.add_argument("--module", default="VALENGN")
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)

    manifest = run_baseline(arm=args.arm, module=args.module, run_id=args.run_id)
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
