"""Tests for B0/B1 baselines, C16 prompt packaging, JSONL manifests, and POST /api/benchmarks/run."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.audit.router import create_audit_app
from eval.baselines import (
    LLMResult,
    SandboxResult,
    build_c16_prompt,
    compute_cost_usd,
    load_cobol_with_copybooks,
    run_baseline,
)


def test_load_valengn_and_c16_prompt_includes_errcodes() -> None:
    cobol, copybooks = load_cobol_with_copybooks("VALENGN")
    assert "PROGRAM-ID.    VALENGN." in cobol
    assert "ERRCODES.cpy" in copybooks
    prompt = build_c16_prompt("VALENGN", cobol, copybooks)
    assert "com.codevouch.gen.valengn" in prompt
    assert "ValengnTranslation" in prompt
    assert "java.time.Clock" in prompt
    assert "ERRCODES.cpy" in prompt


def test_compute_cost_usd_uses_decimal_pricing() -> None:
    cost = compute_cost_usd("gemini-2.5-pro", prompt_tokens=1_000_000, completion_tokens=1_000_000)
    assert cost == "11.250000"


def test_b0_runs_once_without_retries_and_writes_jsonl(tmp_path: Path) -> None:
    llm_calls = 0

    def fake_llm(_run_id: str, _feature: str, _prompt: str) -> LLMResult:
        nonlocal llm_calls
        llm_calls += 1
        return LLMResult(
            text="```java\npackage com.codevouch.gen.valengn;\npublic class ValengnTranslation {}\n```",
            model_id="gemini-2.5-pro",
            prompt_tokens=100,
            completion_tokens=50,
        )

    def fake_sandbox(_module: str, _src: str, _case: dict) -> SandboxResult:
        return SandboxResult(ok=False, stage="compile", stderr="error: ';' expected", exit_code=1)

    manifest = run_baseline(
        arm="B0",
        module="VALENGN",
        run_id="test-b0-valengn",
        llm_fn=fake_llm,
        sandbox_fn=fake_sandbox,
        runs_dir=tmp_path,
    )
    assert llm_calls == 1
    assert manifest["arm"] == "B0"
    assert manifest["retry_count"] == 0
    assert manifest["status"] == "compile_failed"
    assert "';' expected" in (manifest["error"] or "")

    jsonl_path = tmp_path / "test-b0-valengn.jsonl"
    assert jsonl_path.is_file()
    lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["run_id"] == "test-b0-valengn"


def test_b1_retries_compiler_error_and_recovers(tmp_path: Path) -> None:
    prompts_seen: list[str] = []

    def fake_llm(_run_id: str, _feature: str, prompt: str) -> LLMResult:
        prompts_seen.append(prompt)
        return LLMResult(
            text=f"// attempt {len(prompts_seen)}\npublic class ValengnTranslation {{}}",
            model_id="gemini-2.5-flash",
            prompt_tokens=200,
            completion_tokens=100,
        )

    attempts = 0

    def fake_sandbox(_module: str, _src: str, _case: dict) -> SandboxResult:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return SandboxResult(ok=False, stage="compile", stderr=f"javac error #{attempts}", exit_code=1)
        return SandboxResult(ok=True, stage="ok", exit_code=0)

    manifest = run_baseline(
        arm="B1",
        module="VALENGN",
        run_id="test-b1-valengn",
        llm_fn=fake_llm,
        sandbox_fn=fake_sandbox,
        runs_dir=tmp_path,
    )
    assert manifest["status"] == "passed"
    assert manifest["retry_count"] == 2
    assert manifest["prompt_tokens"] == 600
    assert manifest["completion_tokens"] == 300
    assert len(prompts_seen) == 3
    assert "javac error #1" in prompts_seen[1]
    assert "javac error #2" in prompts_seen[2]


def test_post_benchmarks_run_endpoint_records_manifest_and_audit(tmp_path: Path, monkeypatch) -> None:
    import eval.baselines as baselines_mod

    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite:///{(tmp_path / 'audit.db').as_posix()}")
    monkeypatch.setattr(baselines_mod, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(
        baselines_mod,
        "default_gemini_caller",
        lambda: (lambda _rid, _feat, _p: LLMResult("class ValengnTranslation {}", "gemini-2.5-flash", 10, 5)),
    )
    monkeypatch.setattr(
        baselines_mod,
        "default_sandbox_java_caller",
        lambda: (lambda _m, _s, _c: SandboxResult(ok=True, stage="ok", exit_code=0)),
    )

    from backend.audit.db import AuditEventRow, get_engine
    from backend.audit.ledger import verify_run_audit_rows

    get_engine.cache_clear()
    AuditEventRow.metadata.create_all(get_engine())
    client = TestClient(create_audit_app())
    resp = client.post("/api/benchmarks/run", json={"arm": "B1", "module": "VALENGN", "run_id": "api-bench-1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "passed"
    assert body["audit_event_hash"]
    assert (tmp_path / "runs" / "api-bench-1.jsonl").is_file()

    events, verified, _ = verify_run_audit_rows("api-bench-1")
    assert verified is True
    assert len(events) == 1
    assert events[0].event_type == "benchmark_run_completed"


def test_sandbox_caller_sends_c1_request_and_does_not_retry_infra_errors(tmp_path):
    from backend.core.contracts import SandboxRunResponse
    from backend.core.sandbox_client import SandboxClientError
    from eval.baselines import LLMResult, default_sandbox_java_caller, run_baseline

    seen = []

    class OkClient:
        def run_java(self, req):
            seen.append(req)
            return SandboxRunResponse(job_id=req.job_id, status="ok", exit_code=0, duration_ms=1, outputs={})

    case = {"case_id": "VALENGN-1", "as_of_date": "20261209"}
    assert default_sandbox_java_caller(client=OkClient())("VALENGN", "class X {}", case).ok
    assert seen[0].entrypoint == "com.codevouch.gen.valengn.ValengnTranslation"
    assert "src/com/codevouch/gen/valengn/ValengnTranslation.java" in seen[0].workdir_files

    class DownClient:
        def run_java(self, req):
            raise SandboxClientError("sandbox_unreachable", "down", True)

    manifest = run_baseline(
        arm="B1",
        module="VALENGN",
        run_id="infra",
        llm_fn=lambda *a: LLMResult("class X {}", "m", 1, 1),
        sandbox_fn=default_sandbox_java_caller(client=DownClient()),
        runs_dir=tmp_path,
    )
    assert (manifest["status"], manifest["retry_count"]) == ("infra_failed", 0)
    from backend.core.case_json import CASE_JSON_HELPER_SHA256
    assert manifest["case_json_helper_sha256"] == CASE_JSON_HELPER_SHA256


def test_default_gemini_caller_routes_retry_to_repair_feature(monkeypatch):
    from backend.core.gemini_client import GeminiClient
    from eval.baselines import default_gemini_caller

    seen_models: list[tuple[str, str]] = []

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        seen_models.append((model, prompt))
        return "class X {}", 10, 5

    monkeypatch.setenv("GEMINI_MODEL_STAGE3", "gemini-2.5-pro")
    monkeypatch.setenv("GEMINI_MODEL_REPAIR", "gemini-2.5-flash")
    client = GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None)
    caller = default_gemini_caller(client)
    caller("run-1", "baseline_b1", "initial")
    caller("run-1", "baseline_b1_retry", "retry")
    assert seen_models == [("gemini-2.5-pro", "initial"), ("gemini-2.5-flash", "retry")]


