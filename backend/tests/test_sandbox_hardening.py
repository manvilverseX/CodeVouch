"""Focused regression tests for Objective B: Sandbox health, resource caps, hardening, and Stage 2 integration."""

from __future__ import annotations

import base64
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from backend.core.contracts import (
    CanonicalFixture,
    FixtureOrigin,
    FixtureSplit,
    RuleCategory,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
    SourceLineRange,
    ExtractedRule,
)
from backend.core.sandbox_client import SandboxClient
from backend.sandboxes.gnucobol import runner as cobol_runner
from backend.sandboxes.java_jacoco import runner as java_runner
from backend.stages.stage2_tests import RulePrediction, Stage2Error, validate_rules_against_cobol

REPO_ROOT = Path(__file__).resolve().parents[2]


def _b64(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return base64.b64encode(raw).decode("ascii")


def test_sandbox_health_reports_degraded_when_compiler_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    cobol_client = TestClient(cobol_runner.app)
    java_client = TestClient(java_runner.app)

    monkeypatch.setattr(cobol_runner.shutil, "which", lambda _cmd: None)
    resp_c = cobol_client.get("/health")
    assert resp_c.status_code == 200
    body_c = resp_c.json()
    assert body_c["cobc_available"] is False
    assert body_c["status"] == "degraded"
    assert body_c["workdir_writable"] is True

    monkeypatch.setattr(java_runner.shutil, "which", lambda _cmd: None)
    resp_j = java_client.get("/health")
    assert resp_j.status_code == 200
    body_j = resp_j.json()
    assert body_j["javac_available"] is False
    assert body_j["status"] == "degraded"
    assert body_j["workdir_writable"] is True


def test_sandbox_missing_compiler_returns_c1_error_not_500(monkeypatch: pytest.MonkeyPatch) -> None:
    cobol_client = TestClient(cobol_runner.app)
    java_client = TestClient(java_runner.app)

    def raise_not_found(*_args, **_kwargs):
        raise FileNotFoundError("compiler missing")

    monkeypatch.setattr(cobol_runner.subprocess, "run", raise_not_found)
    req_c = SandboxRunRequest(
        job_id="missing-cobc",
        kind=SandboxKind.COMPILE,
        workdir_files={"MAIN.cbl": _b64("       IDENTIFICATION DIVISION.")},
        entrypoint="MAIN.cbl",
    )
    resp_c = cobol_client.post("/run", json=req_c.model_dump(mode="json"))
    assert resp_c.status_code == 200
    parsed_c = SandboxRunResponse.model_validate(resp_c.json())
    assert parsed_c.status == SandboxStatus.COMPILE_ERROR
    assert parsed_c.exit_code != 0

    monkeypatch.setattr(java_runner.subprocess, "run", raise_not_found)
    req_j = SandboxRunRequest(
        job_id="missing-javac",
        kind=SandboxKind.COMPILE,
        workdir_files={"Main.java": _b64("public class Main {}")},
        entrypoint="Main",
    )
    resp_j = java_client.post("/run", json=req_j.model_dump(mode="json"))
    assert resp_j.status_code == 200
    parsed_j = SandboxRunResponse.model_validate(resp_j.json())
    assert parsed_j.status == SandboxStatus.COMPILE_ERROR
    assert parsed_j.exit_code != 0


def test_sandbox_rejects_oversized_workdir_and_unsupported_mutate_and_bad_date() -> None:
    cobol_client = TestClient(cobol_runner.app)
    java_client = TestClient(java_runner.app)

    # Oversized payload exceeding MAX_WORKDIR_BYTES must be rejected cleanly with HTTP 413
    oversized = b"A" * (cobol_runner.MAX_WORKDIR_BYTES + 1024)
    req_big = SandboxRunRequest(
        job_id="too-big",
        kind=SandboxKind.RUN,
        workdir_files={"big.txt": _b64(oversized)},
        entrypoint="MAIN.cbl",
    )
    resp_big = cobol_client.post("/run", json=req_big.model_dump(mode="json"))
    assert resp_big.status_code == 413

    # sandbox-cobol rejects SandboxKind.MUTATE (PIT mutation belongs only to sandbox-java)
    req_mut = SandboxRunRequest(
        job_id="bad-kind",
        kind=SandboxKind.MUTATE,
        workdir_files={"MAIN.cbl": _b64("       IDENTIFICATION DIVISION.")},
        entrypoint="MAIN.cbl",
    )
    resp_mut = cobol_client.post("/run", json=req_mut.model_dump(mode="json"))
    assert resp_mut.status_code == 400

    # sandbox-java rejects invalid AS_OF_DATE just like sandbox-cobol
    req_bad_date = SandboxRunRequest(
        job_id="bad-date-java",
        kind=SandboxKind.RUN,
        workdir_files={"Main.java": _b64("public class Main {}")},
        entrypoint="Main",
        env={"AS_OF_DATE": "20260230"},
    )
    resp_bad_date = java_client.post("/run", json=req_bad_date.model_dump(mode="json"))
    assert resp_bad_date.status_code == 400


def test_sandbox_timeout_oom_truncation_and_path_traversal(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    cobol_client = TestClient(cobol_runner.app)

    # Path traversal rejected
    req_trav = SandboxRunRequest(
        job_id="trav",
        kind=SandboxKind.RUN,
        workdir_files={"../escape.txt": _b64("x")},
        entrypoint="MAIN.cbl",
    )
    assert cobol_client.post("/run", json=req_trav.model_dump(mode="json")).status_code == 400

    # Timeout mapped to SandboxStatus.TIMEOUT
    def fake_timeout(*_args, **_kwargs):
        raise subprocess.TimeoutExpired(cmd=["cobc"], timeout=15, output=b"partial", stderr=b"timed out")

    monkeypatch.setattr(cobol_runner.subprocess, "run", fake_timeout)
    req_t = SandboxRunRequest(
        job_id="timeout-1",
        kind=SandboxKind.COMPILE,
        workdir_files={"MAIN.cbl": _b64("       IDENTIFICATION DIVISION.")},
        entrypoint="MAIN.cbl",
    )
    resp_t = SandboxRunResponse.model_validate(
        cobol_client.post("/run", json=req_t.model_dump(mode="json")).json()
    )
    assert resp_t.status == SandboxStatus.TIMEOUT

    # Exit code 137 mapped to SandboxStatus.OOM + MAX_OUTPUT_BYTES truncation reported
    huge_stdout = b"X" * (cobol_runner.MAX_OUTPUT_BYTES + 500)
    monkeypatch.setattr(
        cobol_runner.subprocess,
        "run",
        lambda *_a, **_kw: subprocess.CompletedProcess(args=["bin"], returncode=137, stdout=huge_stdout, stderr=b"Killed"),
    )
    req_oom = SandboxRunRequest(
        job_id="oom-1",
        kind=SandboxKind.COMPILE,
        workdir_files={"MAIN.cbl": _b64("       IDENTIFICATION DIVISION.")},
        entrypoint="MAIN.cbl",
    )
    resp_oom = SandboxRunResponse.model_validate(
        cobol_client.post("/run", json=req_oom.model_dump(mode="json")).json()
    )
    assert resp_oom.status == SandboxStatus.OOM
    assert resp_oom.truncated is True
    assert len(base64.b64decode(resp_oom.outputs["stdout"])) == cobol_runner.MAX_OUTPUT_BYTES


def test_docker_compose_and_dockerfiles_enforce_hardening_caps() -> None:
    compose = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]

    for svc_name in ("sandbox-cobol", "sandbox-java"):
        svc = services[svc_name]
        assert svc["read_only"] is True
        assert svc["mem_limit"] == "512m"
        assert svc["pids_limit"] == 128
        assert "no-new-privileges:true" in svc["security_opt"]
        assert svc["networks"] == ["sandbox-net"]
        assert any(str(t).startswith("/tmp") for t in svc["tmpfs"])

    assert any(str(t).startswith("/work:") and "exec" in str(t) for t in services["sandbox-cobol"]["tmpfs"])
    assert compose["networks"]["sandbox-net"]["internal"] is True
    assert "docker.sock" not in (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    cobol_df = (REPO_ROOT / "backend" / "sandboxes" / "gnucobol" / "Dockerfile").read_text(encoding="utf-8")
    java_df = (REPO_ROOT / "backend" / "sandboxes" / "java_jacoco" / "Dockerfile").read_text(encoding="utf-8")
    assert "USER sandbox" in cobol_df
    assert "USER sandbox" in java_df
    assert "clock_pinning.py" in cobol_df
    assert "clock_pinning.py" in java_df


def test_stage2_rejects_mismatched_fixture_module_and_wraps_rounding_failure() -> None:
    dummy_sandbox = SandboxClient(
        handler=lambda _t, r: SandboxRunResponse(
            job_id=r.job_id,
            status=SandboxStatus.TIMEOUT,
            exit_code=-1,
            duration_ms=15000,
            outputs={"stderr": _b64("timed out")},
        )
    )

    valengn_fx = CanonicalFixture(
        case_id="VALENGN-0001",
        module="VALENGN",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={"function_code": "VDAT", "input_data": "20240229"},
    )
    with pytest.raises(Stage2Error) as mm_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=[],
            fixtures=[valengn_fx],
            predictions=[RulePrediction(test_id="T-INTCALC-0001", case_id="VALENGN-0001")],
            sandbox_client=dummy_sandbox,
        )
    assert mm_exc.value.code == "INVALID_FIXTURE"

    # When verify_rounding=True hits a sandbox failure, Stage2Error is raised consistently
    intcalc_fx = CanonicalFixture(
        case_id="INTCALC-0001",
        module="INTCALC",
        split=FixtureSplit.REPAIR,
        as_of_date="20260329",
        origin=FixtureOrigin.MANUAL,
        inputs={
            "accounts": [
                {
                    "ACCT-NUMBER": "BNKA000100000001",
                    "ACCT-TYPE": "SV",
                    "ACCT-STATUS": "A",
                    "ACCT-CURRENT-BAL": "1000.00",
                    "ACCT-INTEREST-RATE": "0.020000",
                    "ACCT-OPEN-DATE": "20240101",
                    "ACCT-LAST-STMT-DATE": "20260228",
                }
            ]
        },
    )
    with pytest.raises(Stage2Error) as r4_exc:
        validate_rules_against_cobol(
            module="INTCALC",
            rules=[
                ExtractedRule(
                    rule_id="R-INTCALC-001",
                    module="INTCALC",
                    statement="Computes interest.",
                    category=RuleCategory.ROUNDING,
                    lines=[SourceLineRange(file="INTCALC.cbl", start=571, end=575)],
                    static_verified=True,
                )
            ],
            fixtures=[intcalc_fx],
            predictions=[RulePrediction(test_id="T-INTCALC-0001", case_id="INTCALC-0001", rule_ids=["R-INTCALC-001"])],
            sandbox_client=dummy_sandbox,
            verify_rounding=True,
        )
    assert r4_exc.value.code == "ROUNDING_VERIFICATION_FAILED"
