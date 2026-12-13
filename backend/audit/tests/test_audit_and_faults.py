"""Tests for Alembic C7 guard, C8 SHA-256 audit ledger, and C12 fault injection."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, update

from backend.audit import (
    AuditEventRow,
    FAULT_HEADER_NAME,
    GENESIS_PREV_HASH,
    append_event,
    assert_not_pagila_url,
    canonical_json,
    create_audit_app,
    execute_with_fault,
    get_engine,
    get_session,
    is_fault_injection_enabled,
    verify_audit_chain,
)
from backend.audit.db import resolve_database_url


def _alembic_cfg(db_url: str) -> Config:
    repo_root = Path(__file__).resolve().parents[3]
    cfg = Config(str(repo_root / "backend" / "audit" / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "backend" / "audit" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_single_head_and_upgrade_downgrade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "audit_mig.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("APP_DATABASE_URL", db_url)
    get_engine.cache_clear()

    cfg = _alembic_cfg(db_url)
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["0002_run_snapshots"]

    command.upgrade(cfg, "head")
    ev = append_event("run-mig-1", "run_created", {"module": "VALENGN"}, db_url=db_url)
    assert ev.seq == 0
    assert ev.prev_hash == GENESIS_PREV_HASH

    get_engine.cache_clear()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_c7_rejects_pagila_sandbox_url(monkeypatch: pytest.MonkeyPatch) -> None:
    pagila_url = "postgresql://codevouch:codevouch@db:5432/pagila_sandbox"
    with pytest.raises(RuntimeError, match="pagila_sandbox"):
        assert_not_pagila_url(pagila_url)

    monkeypatch.setenv("APP_DATABASE_URL", pagila_url)
    get_engine.cache_clear()
    with pytest.raises(RuntimeError, match="pagila_sandbox"):
        get_engine()


def test_c8_canonical_json_sorts_keys_formats_decimals_and_rejects_floats() -> None:
    raw = {"b": Decimal("10.50"), "a": {"z": 1, "m": "₹10.50"}}
    rendered = canonical_json(raw)
    assert rendered == '{"a":{"m":"₹10.50","z":1},"b":"10.50"}'

    with pytest.raises(ValueError, match="float is not allowed"):
        canonical_json({"bad_amount": 10.5})


def test_c8_hash_chain_and_get_audit_endpoint_detects_tampering(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_url = f"sqlite:///{(tmp_path / 'chain.db').as_posix()}"
    monkeypatch.setenv("APP_DATABASE_URL", db_url)
    get_engine.cache_clear()
    command.upgrade(_alembic_cfg(db_url), "head")

    t0 = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)
    e0 = append_event("run-chain-42", "run_started", {"baseline": "B2", "cost": Decimal("0.001200")}, timestamp=t0)
    e1 = append_event("run-chain-42", "stage1_done", {"rules_extracted": 5}, timestamp=t0)
    e2 = append_event("run-chain-42", "change_accepted", {"change_id": "C-run42-001"}, timestamp=t0)

    assert e0.prev_hash == GENESIS_PREV_HASH
    assert e1.prev_hash == e0.event_hash
    assert e2.prev_hash == e1.event_hash

    client = TestClient(create_audit_app())
    resp = client.get("/api/runs/run-chain-42/audit")
    assert resp.status_code == 200
    body = resp.json()
    assert body["verified"] is True
    assert body["event_count"] == 3
    assert body["head_hash"] == e2.event_hash

    # Simulate direct DB row tampering at seq=1 and confirm verification fails.
    with get_session(db_url) as sess:
        sess.execute(
            update(AuditEventRow)
            .where(AuditEventRow.run_id == "run-chain-42", AuditEventRow.seq == 1)
            .values(payload_json='{"rules_extracted":999}')
        )
        sess.commit()

    tampered = client.get("/api/runs/run-chain-42/audit")
    assert tampered.status_code == 200
    t_body = tampered.json()
    assert t_body["verified"] is False
    assert "seq=1" in (t_body["tamper_detail"] or "")

    # Tail truncation & unknown run checks (H2), plus malformed JSON / float tamper safety (M1).
    unknown = client.get("/api/runs/does-not-exist/audit")
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "RUN_NOT_FOUND"

    too_long = client.get("/api/runs/" + ("x" * 129) + "/audit")
    assert too_long.status_code == 400
    assert too_long.json()["error"]["code"] == "INVALID_RUN_ID"

    # Tail truncation caught when expected_count / expected_head_hash anchor is supplied.
    e_tail = append_event("run-trunc", "e0", {"i": 0}, timestamp=t0)
    e_tail2 = append_event("run-trunc", "e1", {"i": 1}, timestamp=t0)
    with get_session(db_url) as sess:
        sess.execute(delete(AuditEventRow).where(AuditEventRow.run_id == "run-trunc", AuditEventRow.seq == 1))
        sess.commit()
    trunc_resp = client.get(
        f"/api/runs/run-trunc/audit?expected_count=2&expected_head_hash={e_tail2.event_hash}"
    )
    assert trunc_resp.status_code == 200
    assert trunc_resp.json()["verified"] is False
    assert "tail truncation" in (trunc_resp.json()["tamper_detail"] or "").lower()
    assert e_tail.event_hash != e_tail2.event_hash

    # Broken JSON or float in DB returns verified=False (200) instead of crashing with 500.
    with get_session(db_url) as sess:
        sess.execute(
            update(AuditEventRow)
            .where(AuditEventRow.run_id == "run-chain-42", AuditEventRow.seq == 1)
            .values(payload_json="not-valid-json")
        )
        sess.commit()
    broken_resp = client.get("/api/runs/run-chain-42/audit")
    assert broken_resp.status_code == 200
    assert broken_resp.json()["verified"] is False

    ok, detail = verify_audit_chain([e0, e1, e2])
    assert ok is True and detail is None


def test_c12_fault_injection_429x3_recovers_via_header_and_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_url = f"sqlite:///{(tmp_path / 'faults.db').as_posix()}"
    monkeypatch.setenv("APP_DATABASE_URL", db_url)
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.delenv("CODEVOUCH_FAULT", raising=False)
    get_engine.cache_clear()
    command.upgrade(_alembic_cfg(db_url), "head")

    client = TestClient(create_audit_app())

    # 1) X-CodeVouch-Fault: 429x3 fails 3 times and succeeds cleanly on attempt 4.
    r429 = client.post("/api/runs/run-f1/fault-probe", headers={FAULT_HEADER_NAME: "429x3"})
    assert r429.status_code == 200
    data = r429.json()
    assert data["active_fault"] == "429x3"
    assert data["attempts"] == 4
    assert data["retries"] == 3
    assert data["result"] == {"status": "recovered"}

    # 2) CODEVOUCH_FAULT=503x1 env default recovers on attempt 2.
    monkeypatch.setenv("CODEVOUCH_FAULT", "503x1")
    r503 = client.post("/api/runs/run-f1/fault-probe")
    assert r503.status_code == 200
    assert r503.json()["attempts"] == 2
    assert r503.json()["retries"] == 1

    # 3) Header overrides env default: timeout returns C9 ErrorEnvelope (504).
    r_timeout = client.post("/api/runs/run-f1/fault-probe", headers={FAULT_HEADER_NAME: "timeout"})
    assert r_timeout.status_code == 504
    err = r_timeout.json()["error"]
    assert err["code"] == "GEMINI_TIMEOUT"
    assert err["retryable"] is True

    # 4) bad_json and prompt_injection modes behave deterministically in APP_ENV=demo.
    monkeypatch.setenv("APP_ENV", "demo")
    r_bad = client.post("/api/runs/run-f1/fault-probe", headers={FAULT_HEADER_NAME: "bad_json"})
    assert r_bad.status_code == 200
    assert r_bad.json()["result"] == "{malformed_json_from_fault"

    r_pi = client.post("/api/runs/run-f1/fault-probe", headers={FAULT_HEADER_NAME: "prompt_injection"})
    assert r_pi.status_code == 200
    assert r_pi.json()["prompt_injection_flagged"] is True

    # 5) Invalid fault header vs invalid CODEVOUCH_FAULT env return distinct C9 codes.
    r_inv = client.post("/api/runs/run-f1/fault-probe", headers={FAULT_HEADER_NAME: "bogus_fault"})
    assert r_inv.status_code == 400
    assert r_inv.json()["error"]["code"] == "INVALID_FAULT_HEADER"

    monkeypatch.setenv("CODEVOUCH_FAULT", "bogus_env_fault")
    r_inv_env = client.post("/api/runs/run-f1/fault-probe")
    assert r_inv_env.status_code == 400
    assert r_inv_env.json()["error"]["code"] == "INVALID_FAULT_ENV"
    monkeypatch.delenv("CODEVOUCH_FAULT", raising=False)

    # 6) Probe refuses to append to a real non-probe run (H1).
    append_event("real-run-99", "stage1_done", {"rules": 2}, db_url=db_url)
    r_protected = client.post("/api/runs/real-run-99/fault-probe")
    assert r_protected.status_code == 409
    assert r_protected.json()["error"]["code"] == "REAL_RUN_PROTECTED"

    # 7) Outside dev|demo (prod or unset APP_ENV), faults and fault-probe are disabled (M2/H1).
    monkeypatch.delenv("APP_ENV", raising=False)
    assert is_fault_injection_enabled() is False
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("CODEVOUCH_FAULT", "timeout")
    assert client.post("/api/runs/run-f1/fault-probe").status_code == 404
    res = execute_with_fault(lambda: "clean", header_fault="429x3", sleep_fn=lambda _: None)
    assert res.value == "clean"
    assert res.attempts == 1
    assert res.active_fault is None

    # 8) resolve_database_url refuses missing APP_DATABASE_URL outside dev (M5).
    monkeypatch.delenv("APP_DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="APP_DATABASE_URL"):
        resolve_database_url()
