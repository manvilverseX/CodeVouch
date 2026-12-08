"""Integration check: C12 faults against Manvil's real GeminiClient retry loop.

Skipped automatically on branches where backend.core.gemini_client is not merged yet.
"""

from __future__ import annotations

import pytest

pytest.importorskip("backend.core.gemini_client")

from backend.audit import get_active_fault  # noqa: E402
from backend.core.gemini_client import GeminiClient, GeminiClientError  # noqa: E402


def _client() -> GeminiClient:
    return GeminiClient(
        sleep_fn=lambda _s: None,
        sdk_caller=lambda model, prompt, temperature, seed: ("ok", 10, 5),
    )


def test_header_429x3_recovers_in_real_gemini_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.delenv("CODEVOUCH_FAULT", raising=False)
    fault = get_active_fault(header_fault="429x3")
    res = _client().generate(run_id="r1", feature="stage1", prompt="p", fault=fault, bypass_cache=True)
    assert res.text == "ok"
    assert res.attempts == 4


def test_env_503x1_recovers_in_real_gemini_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("CODEVOUCH_FAULT", "503x1")
    res = _client().generate(run_id="r2", feature="stage1", prompt="p", fault=get_active_fault(), bypass_cache=True)
    assert res.attempts == 2


def test_timeout_surfaces_as_gemini_client_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.delenv("CODEVOUCH_FAULT", raising=False)
    with pytest.raises(GeminiClientError) as exc:
        _client().generate(
            run_id="r3", feature="stage1", prompt="p", fault=get_active_fault(header_fault="timeout"), bypass_cache=True
        )
    assert exc.value.code == "GEMINI_TIMEOUT"
