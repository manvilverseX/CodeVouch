"""End-to-end API tests for Phase 2 execute, per-change review gate, and audit anchor verification."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.audit.db import get_engine
from backend.core.app import create_app
from backend.core.contracts import SandboxKind, SandboxRunRequest, SandboxRunResponse, SandboxStatus
from backend.core.gemini_client import GeminiClient
from backend.core.sandbox_client import SandboxClient

VALID_JAVA = """package com.codevouch.gen.valengn;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;

public class ValengnTranslation {
    public static void main(String[] args) {
        BigDecimal d = new BigDecimal("0.00").setScale(2, RoundingMode.HALF_UP);
        Clock c = Clock.fixed(LocalDate.of(2026, 3, 29).atStartOfDay(ZoneOffset.UTC).toInstant(), ZoneOffset.UTC);
        System.out.println("Y");
    }
}
"""


def _setup_audit_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    db_url = f"sqlite:///{(tmp_path / 'phase2_api.db').as_posix()}"
    monkeypatch.setenv("APP_DATABASE_URL", db_url)
    monkeypatch.setenv("APP_ENV", "dev")
    get_engine.cache_clear()
    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "backend" / "audit" / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "backend" / "audit" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    return db_url


def _make_client(*, compile_should_succeed: bool = True) -> tuple[TestClient, dict[str, bool]]:
    state = {"compile_ok": compile_should_succeed}

    def fake_sdk(_model: str, prompt: str, _temp: float, _seed: int) -> tuple[str, int, int]:
        if "Extract business rules" in prompt:
            return (
                json.dumps(
                    {
                        "rules": [
                            {
                                "statement": "Dispatches by LS-FUNCTION-CODE.",
                                "category": "validation",
                                "lines": [{"file": "VALENGN.cbl", "start": 159, "end": 175}],
                                "risk_flags": [],
                                "comment_claims": [],
                            }
                        ]
                    }
                ),
                400,
                120,
            )
        if "predicting expected COBOL" in prompt:
            return (
                json.dumps(
                    {
                        "predictions": [
                            {
                                "case_id": f"VALENGN-{i:04d}",
                                "rule_ids": ["R-VALENGN-001"],
                                "expected_linkage": {
                                    "LS-RESULT-CODE": "Y",
                                    "LS-ERROR-CODE": "",
                                    "LS-ERROR-MESSAGE": "",
                                },
                                "expected_stdout": "",
                            }
                            for i in range(1, 10)
                        ]
                    }
                ),
                300,
                90,
            )
        return VALID_JAVA, 600, 200

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        sandbox_calls.append((target, req.kind.value, req.entrypoint))
        if req.kind == SandboxKind.COMPILE and not state["compile_ok"]:
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.COMPILE_ERROR,
                exit_code=1,
                duration_ms=25,
                outputs={"stderr": base64.b64encode(b"compile failed").decode("ascii")},
            )
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=30,
            outputs={"stdout": base64.b64encode(b"Y").decode("ascii")},
        )

    sandbox_calls: list[tuple[str, str, str]] = []
    app = create_app(
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    )
    client = TestClient(app)
    client.sandbox_calls = sandbox_calls  # type: ignore[attr-defined]
    return client, state


def test_execute_edit_reverify_reject_and_audit_anchor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_audit_db(tmp_path, monkeypatch)
    client, sandbox_state = _make_client(compile_should_succeed=True)

    # Create and execute VALENGN run
    created = client.post("/api/runs", json={"module": "VALENGN", "baseline": "B2"})
    assert created.status_code == 201
    run_id = created.json()["run_id"]

    executed = client.post(f"/api/runs/{run_id}/execute")
    assert executed.status_code == 200
    ex_body = executed.json()
    assert ex_body["run"]["status"] == "completed"
    assert ex_body["rules"][0]["static_verified"] is True
    assert ex_body["run"]["audit_event_count"] == 3
    assert ex_body["run"]["audit_head_hash"]
    # Both java and cobol (valengn_driver) were invoked during initial execute
    assert ("cobol", "run", "VALENGN_DRIVER.cbl") in client.sandbox_calls  # type: ignore[attr-defined]

    changes_resp = client.get(f"/api/runs/{run_id}/changes")
    assert changes_resp.status_code == 200
    change = changes_resp.json()["changes"][0]
    change_id = change["change_id"]
    assert change["state"] == "checked"
    assert change["evidence_valid"] is True

    # Edit invalidates old evidence and triggers re-verification -> rechecked
    client.sandbox_calls.clear()  # type: ignore[attr-defined]
    edited_java = VALID_JAVA.replace('System.out.println("Y");', 'System.out.println("Y"); // edited')
    edit_resp = client.post(
        f"/api/runs/{run_id}/changes/{change_id}/review",
        json={"action": "edit", "edited_code": edited_java, "reason": "Clarified output"},
    )
    assert edit_resp.status_code == 200
    eb = edit_resp.json()
    assert eb["reverify_triggered"] is True
    assert eb["change"]["state"] == "rechecked"
    assert eb["change"]["evidence_valid"] is True
    assert eb["audit_event_count"] == 4
    # Both java and cobol (valengn_driver) were invoked during edit re-verification
    assert ("cobol", "run", "VALENGN_DRIVER.cbl") in client.sandbox_calls  # type: ignore[attr-defined]

    # Edit with failing compile transitions to rechecked with evidence_valid=False
    sandbox_state["compile_ok"] = False
    fail_edit = client.post(
        f"/api/runs/{run_id}/changes/{change_id}/review",
        json={"action": "edit", "edited_code": VALID_JAVA},
    )
    assert fail_edit.status_code == 200
    assert fail_edit.json()["change"]["state"] == "rechecked"
    assert fail_edit.json()["change"]["evidence_valid"] is False

    # Accepting unverified output without reason is blocked with 422 C9 ErrorEnvelope
    blocked_accept = client.post(
        f"/api/runs/{run_id}/changes/{change_id}/review",
        json={"action": "accept"},
    )
    assert blocked_accept.status_code == 422
    assert blocked_accept.json()["error"]["code"] == "REASON_REQUIRED_FOR_UNVERIFIED_ACCEPT"

    # Accepting unverified output WITH a typed reason succeeds
    allowed_accept = client.post(
        f"/api/runs/{run_id}/changes/{change_id}/review",
        json={"action": "accept", "reason": "Reviewed manually with SME signoff"},
    )
    assert allowed_accept.status_code == 200
    assert allowed_accept.json()["change"]["state"] == "accepted"

    # Reject action transitions to rejected and updates audit anchor
    rej = client.post(
        f"/api/runs/{run_id}/changes/{change_id}/review",
        json={"action": "reject", "reason": "Needs alternate rounding strategy"},
    )
    assert rej.status_code == 200
    rj = rej.json()
    assert rj["change"]["state"] == "rejected"
    head_hash = rj["audit_head_hash"]
    event_count = rj["audit_event_count"]

    # Audit endpoint validates against anchor
    audit = client.get(
        f"/api/runs/{run_id}/audit",
        params={"expected_head_hash": head_hash, "expected_count": event_count},
    )
    assert audit.status_code == 200
    assert audit.json()["verified"] is True
    assert audit.json()["event_count"] == event_count

    # OpenAPI exposes new Phase 2 and audit routes
    openapi = client.get("/openapi.json").json()
    assert "/api/runs/{run_id}/execute" in openapi["paths"]
    assert "/api/runs/{run_id}/changes" in openapi["paths"]
    assert "/api/runs/{run_id}/changes/{change_id}/review" in openapi["paths"]
    assert "/api/runs/{run_id}/audit" in openapi["paths"]
    assert "AuditTrailResponse" in openapi["components"]["schemas"]

    # Restart persistence: a fresh create_app() instance on the same DB retains runs, review state, and edit re-verification
    sandbox_state["compile_ok"] = True
    restarted_app = create_app(
        gemini_client=client.app.state if hasattr(client.app, "state") else None,  # type: ignore[arg-type]
        sandbox_client=SandboxClient(
            handler=lambda target, req: SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={"stdout": base64.b64encode(b"Y").decode("ascii")},
            )
        ),
    )
    restarted_client = TestClient(restarted_app)
    fetched = restarted_client.get(f"/api/runs/{run_id}")
    assert fetched.status_code == 200
    assert fetched.json()["changes"][0]["state"] == "rejected"
    assert fetched.json()["changes"][0]["review_reason"] == "Needs alternate rounding strategy"
    reedit = restarted_client.post(
        f"/api/runs/{run_id}/changes/{change_id}/review",
        json={"action": "edit", "edited_code": VALID_JAVA},
    )
    assert reedit.status_code == 200
    assert reedit.json()["reverify_triggered"] is True
    assert reedit.json()["change"]["state"] == "rechecked"
    assert reedit.json()["change"]["evidence_valid"] is True
