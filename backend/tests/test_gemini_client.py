"""Offline unit tests for backend/core/gemini_client.py."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from backend.core.contracts import FaultMode, TokenLedgerEntry
from backend.core.gemini_client import GeminiClient, GeminiClientError


def test_per_feature_model_and_deterministic_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_MODEL_STAGE1", "gemini-2.5-flash")
    monkeypatch.setenv("GEMINI_MODEL_STAGE3", "gemini-2.5-pro")
    monkeypatch.setenv("GEMINI_TEMPERATURE", "0")
    monkeypatch.setenv("GEMINI_SEED", "42")

    observed: list[tuple[str, str, float, int]] = []

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        observed.append((model, prompt, temperature, seed))
        return '{"rules": []}', 1000, 500

    client = GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None)
    res1 = client.generate(run_id="run-1", feature="stage1", prompt="extract rules")
    res3 = client.generate(run_id="run-1", feature="stage3", prompt="translate cobol")

    assert res1.model == "gemini-2.5-flash"
    assert res3.model == "gemini-2.5-pro"
    assert observed[0] == ("gemini-2.5-flash", "extract rules", 0.0, 42)
    assert observed[1] == ("gemini-2.5-pro", "translate cobol", 0.0, 42)


def test_prompt_hash_cache_hit_and_finops_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_MODEL_STAGE1", "gemini-2.5-flash")
    calls = 0

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        nonlocal calls
        calls += 1
        return '{"ok": true}', 2000, 1000

    cache_file = tmp_path / "gemini_cache.json"
    client = GeminiClient(cache_path=cache_file, sdk_caller=fake_sdk, sleep_fn=lambda _: None)

    first = client.generate(run_id="run-cache", feature="stage1", prompt="same prompt")
    second = client.generate(run_id="run-cache", feature="stage1", prompt="same prompt")

    assert calls == 1
    assert first.cached is False
    assert second.cached is True
    assert second.text == '{"ok": true}'
    assert isinstance(first.ledger_entry, TokenLedgerEntry)
    assert Decimal(first.ledger_entry.estimated_cost_usd) > Decimal("0")
    assert second.ledger_entry.estimated_cost_usd == "0.000000"
    assert cache_file.exists()


def test_fault_injection_429x3_503x1_and_env_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    calls = 0

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        nonlocal calls
        calls += 1
        return "recovered", 100, 50

    monkeypatch.setenv("APP_ENV", "dev")
    client = GeminiClient(
        max_retries=3,
        backoff_base_s=0.01,
        sleep_fn=sleeps.append,
        sdk_caller=fake_sdk,
    )

    # 429x3 fails 3 times, recovers on 4th attempt
    res_429 = client.generate(
        run_id="run-f1",
        feature="stage1",
        prompt="p1",
        fault=FaultMode.RATE_LIMIT_429X3,
    )
    assert res_429.text == "recovered"
    assert res_429.attempts == 4
    assert len(sleeps) == 3

    # 503x1 fails once, recovers on 2nd attempt
    res_503 = client.generate(
        run_id="run-f2",
        feature="stage1",
        prompt="p2",
        fault=FaultMode.UNAVAILABLE_503X1,
    )
    assert res_503.text == "recovered"
    assert res_503.attempts == 2

    # timeout raises retryable GeminiClientError
    with pytest.raises(GeminiClientError) as exc_info:
        client.generate(run_id="run-f3", feature="stage1", prompt="p3", fault=FaultMode.TIMEOUT)
    assert exc_info.value.code == "GEMINI_TIMEOUT"
    assert exc_info.value.retryable is True

    # bad_json returns malformed JSON string
    res_bad = client.generate(
        run_id="run-f4",
        feature="stage1",
        prompt="p4",
        fault=FaultMode.BAD_JSON,
    )
    assert res_bad.text.startswith("{malformed")

    # Faults ignored when APP_ENV is neither dev nor demo, or when APP_ENV is unset (fail closed)
    monkeypatch.setenv("APP_ENV", "prod")
    res_prod = client.generate(
        run_id="run-f5",
        feature="stage1",
        prompt="p5",
        fault=FaultMode.TIMEOUT,
    )
    assert res_prod.text == "recovered"

    monkeypatch.delenv("APP_ENV", raising=False)
    res_unset = client.generate(
        run_id="run-f6",
        feature="stage1",
        prompt="p6",
        fault=FaultMode.TIMEOUT,
    )
    assert res_unset.text == "recovered"


def test_pricing_loaded_from_eval_pricing_json() -> None:
    from backend.core.gemini_client import estimate_cost_usd, load_pricing_rates

    rates = load_pricing_rates()
    assert rates["gemini-2.5-flash"] == (Decimal("0.30"), Decimal("2.50"))
    assert estimate_cost_usd("gemini-2.5-flash", 1_000_000, 1_000_000) == "2.800000"


def test_vertex_ai_client_initialization_and_location(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify GEMINI_PROVIDER=vertex_ai wires vertexai=True, VERTEX_PROJECT_ID, and VERTEX_LOCATION=asia-south1."""
    import sys
    from types import ModuleType

    captured: list[dict[str, object]] = []

    def fake_client(**kwargs: object) -> str:
        captured.append(dict(kwargs))
        return "mock-vertex-client"

    fake_genai = ModuleType("google.genai")
    fake_genai.Client = fake_client  # type: ignore[attr-defined]
    fake_google = ModuleType("google")
    fake_google.genai = fake_genai  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)

    monkeypatch.setenv("GEMINI_PROVIDER", "vertex_ai")
    monkeypatch.setenv("VERTEX_PROJECT_ID", "demo-project-123")
    monkeypatch.setenv("VERTEX_LOCATION", "asia-south1")

    client = GeminiClient(sleep_fn=lambda _: None)
    resolved = client._get_client()
    assert resolved == "mock-vertex-client"
    assert captured == [{"vertexai": True, "project": "demo-project-123", "location": "asia-south1"}]


def test_vertex_ai_fails_closed_when_project_id_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    from types import ModuleType

    fake_genai = ModuleType("google.genai")
    fake_genai.Client = lambda **kwargs: "should-not-init"  # type: ignore[attr-defined]
    fake_google = ModuleType("google")
    fake_google.genai = fake_genai  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)

    monkeypatch.setenv("GEMINI_PROVIDER", "vertex_ai")
    monkeypatch.delenv("VERTEX_PROJECT_ID", raising=False)
    monkeypatch.setenv("VERTEX_LOCATION", "asia-south1")

    client = GeminiClient(sleep_fn=lambda _: None)
    with pytest.raises(GeminiClientError) as exc_info:
        client._get_client()
    assert exc_info.value.code == "VERTEX_PROJECT_MISSING"


def test_served_model_and_attempts_are_recorded_when_the_provider_redirects(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_MODEL_STAGE1", "gemini-2.5-flash")

    class Response:
        text = "ok"
        model_version = "gemini-3.5-flash-lite"
        usage_metadata = None

    class Models:
        calls = 0

        def generate_content(self, **_kwargs: object) -> Response:
            self.calls += 1
            if self.calls == 1:
                error = RuntimeError("busy")
                error.code = 503  # type: ignore[attr-defined]
                raise error
            return Response()

    pytest.importorskip("google.genai", reason="google-genai is not installed")
    client = GeminiClient(sleep_fn=lambda _: None)
    client._client = type("Sdk", (), {"models": Models()})()
    replies: list[str] = []
    client.on_reply = lambda entry, text: replies.append(f"{entry.stage}:{text}")

    entry = client.generate(run_id="r", feature="stage1", prompt="p").ledger_entry
    assert (entry.model, entry.served_model, entry.attempts) == ("gemini-2.5-flash", "gemini-3.5-flash-lite", 2)
    assert replies == ["stage1:ok"]
    # A cached answer still names the model that produced it, and is not kept twice.
    assert client.generate(run_id="r", feature="stage1", prompt="p").ledger_entry.served_model == "gemini-3.5-flash-lite"
    assert len(replies) == 1
