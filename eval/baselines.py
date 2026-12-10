"""B0 (one-shot) and B1 (compiler-error retry) baselines for CodeVouch (C1, C13, C16)."""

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
    """Build C16-compliant COBOL-to-Java BigDecimal translation prompt."""
    mod_upper = module.upper()
    mod_lower = module.lower()
    class_name = f"{mod_lower.capitalize()}Translation"
    copy_section = "\n\n".join(f"--- {name} ---\n{body}" for name, body in sorted(copybooks.items()))
    return (
        f"Translate the COBOL module {mod_upper}.cbl into a single Java 17 source file.\n"
        f"Packaging requirements (C16):\n"
        f"- Package: com.codevouch.gen.{mod_lower}\n"
        f"- Public class: {class_name}\n"
        f"- Entrypoint: public static void main(String[] args) where args[0] is path to case.json "
        f"and args[1] is output directory.\n"
        f"- Use java.math.BigDecimal for all monetary/numeric calculations (never float or double).\n"
        f"- Use java.time.Clock pinned from case.json as_of_date when reading current date.\n"
        f"- Write the same output channel files as COBOL into args[1].\n"
        f"- Return ONLY valid Java source code.\n\n"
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


def default_gemini_caller() -> LLMCallable:
    """Call Manvil's shared GeminiClient (C13) with C12 fault propagation."""
    try:
        from backend.core.gemini_client import GeminiClient  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "backend.core.gemini_client is not available on this branch yet; "
            "merge backend/core or pass llm_fn explicitly."
        ) from exc
    from backend.audit.faults import get_active_fault

    client = GeminiClient()

    def _call(run_id: str, feature: str, prompt: str) -> LLMResult:
        res = client.generate(run_id=run_id, feature=feature, prompt=prompt, fault=get_active_fault())
        return LLMResult(
            text=res.text,
            model_id=res.model,
            prompt_tokens=res.ledger_entry.prompt_tokens,
            completion_tokens=res.ledger_entry.completion_tokens,
        )

    return _call


def default_sandbox_java_caller(sandbox_url: str | None = None, client: Any = None) -> SandboxCallable:
    """Compile and run a Java translation in sandbox-java through the shared C1 client."""
    from backend.core.contracts import SANDBOX_TIMEOUT_RUN_S, SandboxKind, SandboxRunRequest, SandboxStatus
    from backend.core.sandbox_client import SandboxClient, SandboxClientError

    client = client or SandboxClient(java_url=sandbox_url)

    def _b64(text: str) -> str:
        return base64.b64encode(text.encode("utf-8")).decode("ascii")

    def _run(module: str, java_source: str, case: dict[str, Any]) -> SandboxResult:
        package = f"com.codevouch.gen.{module.lower()}"
        name = f"{module.lower().capitalize()}Translation"
        try:
            resp = client.run_java(
                SandboxRunRequest(
                    job_id=f"baseline-{case.get('case_id', 'unknown')}",
                    kind=SandboxKind.RUN,
                    workdir_files={
                        f"src/{package.replace('.', '/')}/{name}.java": _b64(java_source),
                        "case.json": _b64(json.dumps(case)),
                    },
                    entrypoint=f"{package}.{name}",
                    args=["case.json", "."],
                    env={"AS_OF_DATE": str(case.get("as_of_date", ""))},
                    timeout_s=SANDBOX_TIMEOUT_RUN_S,
                    collect=["stdout", "stderr"],
                )
            )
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
) -> dict[str, Any]:
    """Run B0 (0 retries) or B1 (max 3 compiler/runtime retries) and append manifest to JSONL."""
    norm_arm = arm.upper()
    if norm_arm not in {"B0", "B1"}:
        raise ValueError(f"Unsupported baseline arm '{arm}'; expected 'B0' or 'B1'.")

    start_ms = time.perf_counter_ns() // 1_000_000
    cobol_source, copybooks = load_cobol_with_copybooks(module)
    base_prompt = build_c16_prompt(module, cobol_source, copybooks)
    case_list = cases or [{"case_id": f"{module.upper()}-SMOKE-001", "as_of_date": "20261209"}]

    llm = llm_fn or default_gemini_caller()
    sandbox = sandbox_fn or default_sandbox_java_caller()
    pricing = load_pricing()

    prompt_tokens = 0
    completion_tokens = 0
    total_cost = Decimal("0")
    model_ids: set[str] = set()
    retry_count = 0
    max_retries = 0 if norm_arm == "B0" else max_b1_retries

    java_source = ""
    status = "passed"
    error_msg: str | None = None
    case_verdicts: list[dict[str, Any]] = []

    try:
        res = llm(run_id, f"baseline_{norm_arm.lower()}", base_prompt)
        java_source = strip_java_fences(res.text)
        prompt_tokens += res.prompt_tokens
        completion_tokens += res.completion_tokens
        total_cost += Decimal(compute_cost_usd(res.model_id, res.prompt_tokens, res.completion_tokens, pricing))
        model_ids.add(res.model_id)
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
            except Exception as exc:
                status = "llm_failed"
                error_msg = str(exc)
                break

    wall_time_ms = max(0, (time.perf_counter_ns() // 1_000_000) - start_ms)

    manifest = {
        "run_id": run_id,
        "commit_sha": _git_sha(),
        "arm": norm_arm,
        "module": module.upper(),
        "model_ids": sorted(model_ids),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": f"{total_cost:.6f}",
        "wall_time_ms": wall_time_ms,
        "retry_count": retry_count,
        "rollback_count": 0,
        "status": status,
        "cases": case_verdicts,
        "error": error_msg,
    }

    runs_dir = runs_dir or RUNS_DIR
    runs_dir.mkdir(parents=True, exist_ok=True)
    out_path = runs_dir / f"{run_id}.jsonl"
    with out_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(manifest, sort_keys=True) + "\n")

    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run CodeVouch B0/B1 baseline on a COBOL module")
    parser.add_argument("--arm", required=True, choices=["B0", "B1"])
    parser.add_argument("--module", default="VALENGN")
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)

    manifest = run_baseline(arm=args.arm, module=args.module, run_id=args.run_id)
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
