"""API tests for backend/core/app.py."""

from __future__ import annotations

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from backend.core.app import create_app
from backend.core.sandbox_client import SandboxClient


@pytest.fixture()
def client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite:///{(tmp_path / 'api.db').as_posix()}")
    return TestClient(create_app(sandbox_client=SandboxClient(handler=lambda _target, _req: None)))


def test_health_and_openapi(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["app_env"] in {"dev", "demo"}
    assert {body["services"][k] for k in ("database", "sandbox_cobol", "sandbox_java")} == {"ok"}

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    spec = openapi.json()
    assert "/api/health" in spec["paths"]
    assert "/api/runs" in spec["paths"]


def test_create_get_and_missing_module_run(client: TestClient) -> None:
    created = client.post("/api/runs", json={"module": "VALENGN", "baseline": "B2"})
    assert created.status_code == 201
    run_data = created.json()
    run_id = run_data["run_id"]
    UUID(run_id)
    assert run_data["module"] == "VALENGN"
    assert run_data["status"] == "pending"

    fetched = client.get(f"/api/runs/{run_id}")
    assert fetched.status_code == 200
    assert fetched.json()["run_id"] == run_id

    listed = client.get("/api/runs")
    assert listed.status_code == 200
    assert any(item["run_id"] == run_id for item in listed.json())

    missing = client.post("/api/runs", json={"module": "DOES_NOT_EXIST"})
    assert missing.status_code == 404
    err = missing.json()
    assert err["error"]["code"] == "MODULE_NOT_FOUND"


def test_dev_ui_env_gate(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "dev")
    resp_dev = client.get("/dev-ui")
    assert resp_dev.status_code == 200
    assert "CodeVouch Developer Console" in resp_dev.text

    monkeypatch.setenv("APP_ENV", "demo")
    resp_demo = client.get("/dev-ui")
    assert resp_demo.status_code == 404
    assert resp_demo.json()["error"]["code"] == "DEV_UI_DISABLED"
