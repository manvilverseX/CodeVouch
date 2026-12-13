"""Run status, failure evidence, restart behaviour and dependency health."""

from __future__ import annotations

import base64
import json
import threading
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from backend.audit.db import get_engine
from backend.core.app import create_app
from backend.core.contracts import SandboxRunRequest, SandboxRunResponse, SandboxStatus
from backend.core.gemini_client import GeminiClient, GeminiClientError
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.tests.test_changes_review import VALID_JAVA, _make_client, _setup_audit_db


@pytest.fixture()
def db_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("CODEVOUCH_ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    return _setup_audit_db(tmp_path, monkeypatch)


def _ok_sandbox(_target: str, req: SandboxRunRequest) -> SandboxRunResponse:
    return SandboxRunResponse(
        job_id=req.job_id,
        status=SandboxStatus.OK,
        exit_code=0,
        duration_ms=1,
        outputs={"stdout": base64.b64encode(b"Y").decode("ascii")},
    )


def _run(client: TestClient) -> str:
    return client.post("/api/runs", json={"module": "VALENGN"}).json()["run_id"]


def _completed_run(client: TestClient) -> tuple[str, str]:
    run_id = _run(client)
    executed = client.post(f"/api/runs/{run_id}/execute")
    assert executed.status_code == 200, executed.text
    return run_id, executed.json()["changes"][0]["change_id"]


def test_failed_run_is_saved_as_failed_and_can_be_executed_again(db_url: str) -> None:
    def broken_sdk(*_args: object) -> tuple[str, int, int]:
        raise RuntimeError("model offline")

    failing = TestClient(
        create_app(
            gemini_client=GeminiClient(sdk_caller=broken_sdk, sleep_fn=lambda _: None),
            sandbox_client=SandboxClient(handler=_ok_sandbox),
        )
    )
    run_id = _run(failing)
    assert failing.post(f"/api/runs/{run_id}/execute").status_code == 502

    # A different app instance sees the same state, so it was saved and not only held in memory.
    client, _ = _make_client()
    saved = client.get(f"/api/runs/{run_id}").json()
    assert saved["status"] == "failed"
    trail = client.get(f"/api/runs/{run_id}/audit").json()
    assert trail["verified"] is True
    assert [e["event_type"] for e in trail["events"]] == ["run_failed"]
    assert saved["audit_head_hash"] == trail["head_hash"]

    assert client.post(f"/api/runs/{run_id}/execute").status_code == 200
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "completed"


def test_failure_after_stage1_keeps_the_rules_and_token_usage(db_url: str, tmp_path: Path) -> None:
    good, _ = _make_client()
    rule = {
        "statement": "Dispatches by LS-FUNCTION-CODE.",
        "category": "validation",
        "lines": [{"file": "VALENGN.cbl", "start": 159, "end": 175}],
    }
    rules_reply = json.dumps({"rules": [rule]})
    calls: list[str] = []

    def fails_after_stage1(_model: str, prompt: str, *_rest: object) -> tuple[str, int, int]:
        calls.append(prompt)
        if len(calls) == 1:
            return rules_reply, 100, 20
        raise RuntimeError("model offline")

    app = create_app(
        gemini_client=GeminiClient(sdk_caller=fails_after_stage1, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=_ok_sandbox),
    )
    client = TestClient(app)
    run_id = _run(client)
    assert client.post(f"/api/runs/{run_id}/execute", json={"compare_legacy": False}).status_code == 502

    saved = good.get(f"/api/runs/{run_id}").json()
    assert saved["status"] == "failed"
    assert len(saved["rules"]) == 1
    assert [(e["stage"], e["prompt_tokens"]) for e in saved["token_ledger"]] == [("stage1", 100)]
    event = good.get(f"/api/runs/{run_id}/audit").json()["events"][-1]
    assert event["payload"]["token_ledger"][0]["completion_tokens"] == 20
    assert (tmp_path / "artifacts" / run_id / "stage1_rules.json").is_file()
    reply = tmp_path / "artifacts" / run_id / "model_replies" / "01_stage1.txt"
    assert reply.read_text(encoding="utf-8") == rules_reply


def test_completed_run_is_not_executed_again(db_url: str) -> None:
    client, _ = _make_client()
    run_id, _change_id = _completed_run(client)
    again = client.post(f"/api/runs/{run_id}/execute")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "RUN_ALREADY_COMPLETED"


def test_api_answers_while_a_run_executes_and_rejects_a_second_execution(db_url: str) -> None:
    started, release = threading.Event(), threading.Event()

    def slow_sdk(*_args: object) -> tuple[str, int, int]:
        started.set()
        release.wait(timeout=20)
        raise RuntimeError("stop here")

    app = create_app(
        gemini_client=GeminiClient(sdk_caller=slow_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=_ok_sandbox),
    )
    with TestClient(app) as client:
        run_id = _run(client)
        worker = threading.Thread(target=client.post, args=(f"/api/runs/{run_id}/execute",))
        worker.start()
        try:
            assert started.wait(timeout=10)
            assert client.get("/api/health").status_code == 200
            assert client.get(f"/api/runs/{run_id}").json()["status"] == "running"
            second = client.post(f"/api/runs/{run_id}/execute")
            assert second.status_code == 409
            assert second.json()["error"]["code"] == "RUN_IN_PROGRESS"
        finally:
            release.set()
            worker.join(timeout=20)


def test_run_cut_off_by_a_restart_is_marked_failed(db_url: str) -> None:
    client, _ = _make_client()
    run_id = _run(client)
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE run_snapshots SET run_json = replace(run_json, '\"pending\"', '\"running\"') WHERE run_id = :r"),
            {"r": run_id},
        )
    with TestClient(create_app(sandbox_client=SandboxClient(handler=_ok_sandbox))) as restarted:
        assert restarted.get(f"/api/runs/{run_id}").json()["status"] == "failed"
        events = restarted.get(f"/api/runs/{run_id}/audit").json()["events"]
        assert events[-1]["payload"]["error_code"] == "RUN_INTERRUPTED"


def test_edit_after_restart_uses_every_saved_input(db_url: str) -> None:
    client, _ = _make_client()
    run_id, change_id = _completed_run(client)
    before = client.get(f"/api/runs/{run_id}").json()["changes"][0]["parity_results"]

    restarted = TestClient(create_app(sandbox_client=SandboxClient(handler=_ok_sandbox)))
    edited = restarted.post(
        f"/api/runs/{run_id}/changes/{change_id}/review", json={"action": "edit", "edited_code": VALID_JAVA}
    )
    assert edited.status_code == 200
    after = edited.json()["change"]["parity_results"]
    assert len(before) > 1
    assert {p["case_id"] for p in after} == {p["case_id"] for p in before}


def test_edit_is_refused_when_the_original_inputs_are_unknown(db_url: str) -> None:
    client, _ = _make_client()
    run_id, change_id = _completed_run(client)
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE run_snapshots SET fixtures_json = '[]', run_json = replace(run_json, 'VALENGN-0', 'VALENGN-9')")
        )
    restarted = TestClient(create_app(sandbox_client=SandboxClient(handler=_ok_sandbox)))
    resp = restarted.post(
        f"/api/runs/{run_id}/changes/{change_id}/review", json={"action": "edit", "edited_code": VALID_JAVA}
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "FIXTURES_UNAVAILABLE"


def test_sandbox_outage_during_edit_keeps_the_saved_change(db_url: str) -> None:
    client, _ = _make_client()
    run_id, change_id = _completed_run(client)
    before = client.get(f"/api/runs/{run_id}").json()

    def down(_target: str, _req: SandboxRunRequest) -> SandboxRunResponse:
        raise SandboxClientError("SANDBOX_UNAVAILABLE", "connection refused", retryable=True)

    offline = TestClient(create_app(sandbox_client=SandboxClient(handler=down)))
    resp = offline.post(
        f"/api/runs/{run_id}/changes/{change_id}/review", json={"action": "edit", "edited_code": VALID_JAVA + "// x"}
    )
    assert resp.status_code == 502
    assert resp.json()["error"]["retryable"] is True
    assert offline.get(f"/api/runs/{run_id}").json() == before


def test_sandbox_outage_spends_no_repair_calls(db_url: str) -> None:
    model_calls: list[str] = []

    def sdk(_model: str, prompt: str, _temp: float, _seed: int) -> tuple[str, int, int]:
        model_calls.append("repair" if "Repair the Java translation" in prompt else "translate")
        return VALID_JAVA, 1, 1

    def java_down(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if target == "java":
            raise SandboxClientError("SANDBOX_UNAVAILABLE", "connection refused", retryable=True)
        return _ok_sandbox(target, req)

    from backend.stages.stage2_tests import load_module_cases
    from backend.stages.stage3_translate import translate_and_verify_detailed

    with pytest.raises(SandboxClientError):
        translate_and_verify_detailed(
            module="VALENGN",
            run_id="outage",
            rules=[],
            fixtures=load_module_cases("VALENGN", Path(__file__).resolve().parents[2] / "fixtures"),
            gemini_client=GeminiClient(sdk_caller=sdk, sleep_fn=lambda _: None),
            sandbox_client=SandboxClient(handler=java_down),
            enable_repair=True,
        )
    assert model_calls == ["translate"]


def test_repair_is_skipped_when_nothing_was_compared(db_url: str) -> None:
    from backend.stages.stage2_tests import load_module_cases
    from backend.stages.stage3_translate import translate_and_verify_detailed

    calls: list[int] = []
    outcome = translate_and_verify_detailed(
        module="VALENGN",
        run_id="no-oracle",
        rules=[],
        fixtures=load_module_cases("VALENGN", Path(__file__).resolve().parents[2] / "fixtures"),
        gemini_client=GeminiClient(sdk_caller=lambda *_: (calls.append(1), (VALID_JAVA, 1, 1))[1], sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=_ok_sandbox),
        compare_legacy=False,
        enable_repair=True,
    )
    assert len(calls) == 1
    assert outcome.repair_status == "not_repairable"
    assert outcome.changes[0].evidence_valid is False


def test_health_names_the_dependency_that_is_down(db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")
    sandbox = SandboxClient(cobol_url="http://127.0.0.1:9", java_url="http://127.0.0.1:9")
    body = TestClient(create_app(sandbox_client=sandbox)).get("/api/health").json()
    assert body["status"] == "degraded"
    assert body["services"]["database"] == "ok"
    assert body["services"]["sandbox_java"] == "unreachable"
    assert body["services"]["gemini"] == "not_configured"


def test_missing_api_key_is_reported_before_any_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_PROVIDER", "gemini_api")
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(GeminiClientError) as exc_info:
        GeminiClient().generate(run_id="r", feature="stage1", prompt="p")
    assert exc_info.value.code == "GEMINI_API_KEY_MISSING"
    assert exc_info.value.retryable is False


def test_hung_model_call_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real SDK against a local server that accepts the connection and never answers."""
    import socket

    genai = pytest.importorskip("google.genai", reason="google-genai is not installed")

    with socket.create_server(("127.0.0.1", 0)) as server:
        monkeypatch.setenv("GEMINI_TIMEOUT_S", "1")
        monkeypatch.setenv("APP_ENV", "dev")
        client = GeminiClient(sleep_fn=lambda _: None)
        client._client = genai.Client(
            api_key="unused", http_options={"base_url": f"http://127.0.0.1:{server.getsockname()[1]}"}
        )
        with pytest.raises(GeminiClientError) as exc_info:
            client.generate(run_id="r", feature="stage1", prompt="p")
    assert exc_info.value.code == "GEMINI_TIMEOUT"
    assert exc_info.value.retryable is True


def test_migration_keeps_a_run_snapshots_table_made_by_an_older_version(db_url: str, tmp_path: Path) -> None:
    from alembic.config import Config

    old_url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "backend" / "audit" / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "backend" / "audit" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", old_url)
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("APP_DATABASE_URL", old_url)
        command.upgrade(cfg, "0001_audit_events")
        engine = create_engine(old_url)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE run_snapshots (run_id VARCHAR(64) PRIMARY KEY, run_json TEXT NOT NULL, "
                    "fixtures_json TEXT NOT NULL, updated_at VARCHAR(64) NOT NULL)"
                )
            )
            conn.execute(text("INSERT INTO run_snapshots VALUES ('keep', '{}', '[]', 't')"))
        command.upgrade(cfg, "head")
    assert inspect(engine).has_table("run_snapshots")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT run_id FROM run_snapshots")).scalar_one() == "keep"
    engine.dispose()
