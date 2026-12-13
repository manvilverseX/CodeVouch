"""Visitors' own Gemini keys: used for one request, never saved, never replaced by the server's key."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.audit.db import AuditBase, get_engine
from backend.audit.ledger import verify_run_audit_rows
from backend.core import gemini_client as gc
from backend.core.app import create_app
from backend.core.gemini_client import GeminiClient, GeminiClientError
from backend.core.sample_runs import export_runs, load_runs

KEY = "AIzaTestVisitorKey0123456789abcdef"
HEADERS = {"X-Gemini-Api-Key": KEY}


@pytest.fixture
def public(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    db = tmp_path / "public.db"
    monkeypatch.setenv("APP_ENV", "demo")
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite:///{db.as_posix()}")
    monkeypatch.setenv("REQUIRE_USER_KEY", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "server-key-that-must-not-be-used")
    get_engine.cache_clear()
    yield db
    get_engine.cache_clear()


def test_a_public_site_never_falls_back_to_the_server_key(public: Path) -> None:
    calls: list[str] = []
    client = TestClient(create_app(gemini_client=GeminiClient(sdk_caller=lambda *a: calls.append("x") or ("", 0, 0))))
    assert client.get("/api/health").json()["services"]["gemini"] == "user_key"
    run_id = client.post("/api/runs", json={"module": "VALENGN"}).json()["run_id"]

    refused = client.post(f"/api/runs/{run_id}/execute", json={})
    assert (refused.status_code, refused.json()["error"]["code"]) == (422, "GEMINI_API_KEY_REQUIRED")
    assert calls == []
    # Refused before it started, so the run can still be started with a key.
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "pending"
    with pytest.raises(GeminiClientError, match="no Gemini key"):
        GeminiClient()._get_client()
    assert client.post("/api/benchmarks/run", json={"arm": "B0", "module": "VALENGN"}).status_code == 404


def test_the_visitor_key_is_not_saved_or_logged(public: Path, caplog: pytest.LogCaptureFixture) -> None:
    seen: list[str | None] = []

    class Client(GeminiClient):
        def with_api_key(self, api_key: str) -> GeminiClient:
            seen.append(api_key)

            def fail(*_a: object) -> tuple[str, int, int]:
                raise RuntimeError(f"upstream said {api_key}")

            return GeminiClient(sdk_caller=fail, api_key=api_key)

    caplog.set_level(logging.DEBUG)
    client = TestClient(create_app(gemini_client=Client()))
    run_id = client.post("/api/runs", json={"module": "VALENGN"}).json()["run_id"]
    response = client.post(f"/api/runs/{run_id}/execute", json={}, headers=HEADERS)

    assert seen == [KEY]
    assert response.status_code >= 400
    assert "[key removed]" in response.text
    trail = client.get(f"/api/runs/{run_id}/audit").text
    for text in (response.text, trail, client.get("/api/runs").text, caplog.text):
        assert KEY not in text
    assert KEY.encode() not in public.read_bytes()


def test_a_key_with_the_wrong_shape_is_refused(public: Path) -> None:
    client = TestClient(create_app())
    for bad in ("short", "has spaces in it and is long enough", "x" * 300):
        response = client.post("/api/gemini-key/check", headers={"X-Gemini-Api-Key": bad})
        assert response.json()["error"]["code"] == "INVALID_API_KEY_FORMAT"
        assert bad not in response.text


def test_visitors_do_not_share_replies_or_usage() -> None:
    shared = GeminiClient(sdk_caller=lambda *_: ("reply", 1, 1))
    first, second = shared.with_api_key(KEY), shared.with_api_key(KEY[::-1])
    first.generate(run_id="a", feature="stage1", prompt="p")
    assert second.generate(run_id="b", feature="stage1", prompt="p").cached is False
    assert [e.run_id for e in second.ledger] == ["b"]
    assert shared.ledger == []


def test_google_refusing_a_key_is_reported_in_plain_words() -> None:
    error = RuntimeError("API key not valid. Please pass a valid API key.")
    error.code = 400  # type: ignore[attr-defined]
    described = GeminiClient(api_key=KEY)._describe_error(error, 1)
    assert (described.code, described.retryable) == ("GEMINI_KEY_REJECTED", False)


def test_sample_runs_keep_a_valid_chain_and_never_replace_a_run(public: Path) -> None:
    samples = json.loads((gc.REPO_ROOT / "deploy" / "sample_runs.json").read_text(encoding="utf-8"))
    AuditBase.metadata.create_all(bind=get_engine())
    assert load_runs(samples) == len(samples) > 0
    assert load_runs(samples) == 0
    ids = [s["run"]["run_id"] for s in samples]
    assert export_runs(ids) == samples
    for run_id in ids:
        events, verified, _ = verify_run_audit_rows(run_id)
        assert verified and events
