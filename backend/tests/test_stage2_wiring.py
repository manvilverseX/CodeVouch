"""Tests verifying Stage 1 -> Stage 2 (canonical fixtures) -> Stage 3 wiring in app.py."""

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

VALID_VALENGN_JAVA = """package com.codevouch.gen.valengn;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class ValengnTranslation {
    public static void main(String[] args) {
        Clock clock = Clock.fixed(Instant.parse("2026-03-29T00:00:00Z"), ZoneOffset.UTC);
        BigDecimal amt = BigDecimal.ZERO;
        System.out.println("RESULT=Y");
    }
}
"""


def _setup_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_url = f"sqlite:///{(tmp_path / 'stage2_wire.db').as_posix()}"
    monkeypatch.setenv("APP_DATABASE_URL", db_url)
    monkeypatch.setenv("APP_ENV", "dev")
    get_engine.cache_clear()
    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "backend" / "audit" / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "backend" / "audit" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")


def test_execute_valengn_runs_stage1_stage2_canonical_fixtures_and_stage3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _setup_db(tmp_path, monkeypatch)

    cobol_cases_seen: list[str] = []

    def fake_sdk(_model: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        if "Extract business rules" in prompt:
            return (
                json.dumps(
                    {
                        "rules": [
                            {
                                "statement": "Dispatches LS-FUNCTION-CODE.",
                                "category": "validation",
                                "lines": [{"file": "VALENGN.cbl", "start": 159, "end": 175}],
                                "risk_flags": [],
                                "comment_claims": [],
                            }
                        ]
                    }
                ),
                400,
                100,
            )
        if "predicting expected COBOL" in prompt:
            preds = [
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
            return json.dumps({"predictions": preds}), 500, 150
        return VALID_VALENGN_JAVA, 600, 200

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "cobol":
            case_raw = req.workdir_files.get("case.json", "")
            if case_raw:
                case_obj = json.loads(base64.b64decode(case_raw).decode("utf-8"))
                cobol_cases_seen.append(case_obj["case_id"])
            out = (
                "RESULT=Y\n"
                "ERROR_CODE=    \n"
                "ERROR_MESSAGE=" + (" " * 80) + "\n"
                "AS_OF_DATE=20260329\n"
            )
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={"stdout": base64.b64encode(out.encode("utf-8")).decode("ascii")},
            )
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"stdout": base64.b64encode(b"RESULT=Y").decode("ascii")},
        )

    client = TestClient(
        create_app(
            gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
            sandbox_client=SandboxClient(handler=fake_sandbox),
        )
    )

    created = client.post("/api/runs", json={"module": "VALENGN"})
    assert created.status_code == 201
    run_id = created.json()["run_id"]

    executed = client.post(f"/api/runs/{run_id}/execute", json={"compare_legacy": True})
    assert executed.status_code == 200, executed.text
    body = executed.json()
    assert body["run"]["status"] == "completed"
    # Stage 3 ran against all 9 canonical fixtures/VALENGN cases
    assert len(body["changes"][0]["parity_results"]) == 9
    assert "VALENGN-0001" in cobol_cases_seen and "VALENGN-0009" in cobol_cases_seen
    assert [e["stage"] for e in body["run"]["token_ledger"]] == ["stage1", "stage2", "stage3"]

    audit = client.get(f"/api/runs/{run_id}/audit")
    assert audit.status_code == 200
    audit_body = audit.json()
    assert audit_body["verified"] is True
    assert [ev["event_type"] for ev in audit_body["events"]] == [
        "stage1_completed",
        "stage2_completed",
        "stage3_completed",
    ]
    s2_payload = audit_body["events"][1]["payload"]
    # C15: Stage 2 characterizes the 7 repair cases; held-out VALENGN-0007/0009 never reach its prompt.
    assert s2_payload["fixture_count"] == 7
    assert "VALENGN-0007" not in s2_payload["case_ids"] and "VALENGN-0009" not in s2_payload["case_ids"]

    # C8 evidence digests recompute from the returned artifacts.
    from backend.core.evidence import parity_digest, rules_digest, sha256_text
    from backend.core.contracts import ExtractedRule, ParityResult

    s3_payload = audit_body["events"][2]["payload"]
    rules = [ExtractedRule.model_validate(r) for r in body["rules"]]
    assert s3_payload["rules_sha256"] == rules_digest(rules)
    assert s3_payload["heldout_case_ids"] == ["VALENGN-0007", "VALENGN-0009"]
    assert s3_payload["split_manifest_sha256"] == "4f5428b9b4230935b9a118b20d56d94d982d7168f4fa80f25bd63e68068a573d"
    change = body["changes"][0]
    assert s3_payload["changes"][0]["java_sha256"] == sha256_text(change["java_code"])
    assert s3_payload["changes"][0]["parity_sha256"] == parity_digest(
        [ParityResult.model_validate(p) for p in change["parity_results"]]
    )
    assert "pass_rate" in s2_payload
    assert "statement_coverage" in s2_payload
    assert "mismatch_flags" in s2_payload
    assert "unverified_rule_ids" in s2_payload


def test_execute_intcalc_wires_stage2_repair_telemetry_and_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _setup_db(tmp_path, monkeypatch)
    art_dir = tmp_path / "artifacts"
    monkeypatch.setenv("CODEVOUCH_ARTIFACTS_DIR", str(art_dir))

    valid_intcalc = """package com.codevouch.gen.intcalc;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public class IntcalcTranslation {
    public static void main(String[] args) {
        Clock clock = Clock.fixed(Instant.parse("2026-03-29T00:00:00Z"), ZoneOffset.UTC);
        BigDecimal amt = BigDecimal.ZERO;
        System.out.println("VALID");
    }
}
"""
    stage3_calls = {"n": 0}

    def fake_sdk(_model: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        if "Extract business rules" in prompt:
            return (
                json.dumps(
                    {
                        "rules": [
                            {
                                "statement": "Computes daily interest with ROUNDED half-away-from-zero.",
                                "category": "rounding",
                                "lines": [{"file": "INTCALC.cbl", "start": 565, "end": 580}],
                                "risk_flags": [],
                                "comment_claims": [],
                            }
                        ]
                    }
                ),
                400,
                100,
            )
        if "predicting expected COBOL" in prompt:
            preds = [
                {
                    "case_id": f"INTCALC-{i:04d}",
                    "rule_ids": ["R-INTCALC-001"],
                    "expected_linkage": {},
                    "expected_stdout": "REPORT=OK",
                }
                for i in range(1, 11)
            ]
            return json.dumps({"predictions": preds}), 450, 120
        stage3_calls["n"] += 1
        if "Repair the Java translation" in prompt:
            return valid_intcalc, 500, 150
        return valid_intcalc.replace("VALID", "BAD"), 500, 150

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "cobol":
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                duration_ms=10,
                outputs={
                    "INTEREST.RPT": base64.b64encode(b"REPORT=OK\n").decode("ascii"),
                    "stdout": base64.b64encode(b"INTEREST.RPT=OK\n").decode("ascii"),
                    "trace": base64.b64encode(b"INTCALC.cbl:571: INTCALC 3100-CALC-ACCOUNT-INTEREST\n").decode("ascii"),
                },
            )
        out = "REPORT=OK\n" if "repair" in req.job_id or stage3_calls["n"] >= 2 else "REPORT=BAD\n"
        return SandboxRunResponse(
            job_id=req.job_id,
            status=SandboxStatus.OK,
            exit_code=0,
            duration_ms=10,
            outputs={"out/INTEREST.RPT": base64.b64encode(out.encode("utf-8")).decode("ascii")},
        )

    client = TestClient(
        create_app(
            gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
            sandbox_client=SandboxClient(handler=fake_sandbox),
        )
    )
    run_id = client.post("/api/runs", json={"module": "INTCALC"}).json()["run_id"]
    executed = client.post(
        f"/api/runs/{run_id}/execute",
        json={"compare_legacy": True, "enable_repair": True},
    )
    assert executed.status_code == 200, executed.text
    body = executed.json()
    assert body["run"]["repair_attempts"] == 1
    assert [e["stage"] for e in body["run"]["token_ledger"]] == ["stage1", "stage2", "stage3", "repair"]

    run_art = art_dir / run_id
    assert (run_art / "manifest.json").is_file()
    assert (run_art / "stage1_rules.json").is_file()
    assert (run_art / "stage2_outcome.json").is_file()
    assert (run_art / "repair_history.json").is_file()
    assert (run_art / "final_translation.java").is_file()
    assert json.loads((run_art / "manifest.json").read_text(encoding="utf-8"))["repair_attempts"] == 1


def test_live_execute_invokes_stage2_pic_and_gemini_generators_with_c15(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _setup_db(tmp_path, monkeypatch)
    prompts_seen: list[str] = []
    cobol_cases_seen: list[str] = []

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        prompts_seen.append(prompt)
        if "RULE_ID_REGEX" in prompt or "business rules" in prompt.lower():
            return json.dumps({
                "rules": [{
                    "rule_id": "R-VALENGN-001",
                    "module": "VALENGN",
                    "statement": "Validate bank code.",
                    "category": "validation",
                    "lines": [{"file": "VALENGN.cbl", "start": 188, "end": 192}],
                    "risk_flags": [],
                    "comment_claims": [],
                    "verified_symbols": ["WS-VALID-BANK-CODES"],
                    "static_verified": True,
                }]
            }), 400, 120
        if "boundary/edge-case test fixtures" in prompt:
            return json.dumps({
                "cases": [
                    {
                        "as_of_date": "20260329",
                        "inputs": {"function_code": "VACT", "input_data": ("BNKB000200000022" + " " * 64)},
                    },
                    {
                        "as_of_date": "20260329",
                        "inputs": {"function_code": "VAMT", "input_data": ("000000000000100" + " " * 65)},
                    },
                ]
            }), 300, 110
        if "predicting expected" in prompt.lower():
            import re as _re
            case_ids = _re.findall(r'"case_id":\s*"([^"]+)"', prompt)
            preds = [
                {
                    "case_id": cid,
                    "rule_ids": ["R-VALENGN-001"],
                    "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                    "expected_stdout": "",
                }
                for cid in case_ids
            ]
            return json.dumps({"predictions": preds}), 350, 140
        return VALID_VALENGN_JAVA, 600, 200

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "cobol":
            case_raw = req.workdir_files.get("case.json", "")
            if case_raw:
                cobol_cases_seen.append(json.loads(base64.b64decode(case_raw).decode("utf-8"))["case_id"])
            out = "RESULT=Y\nERROR_CODE=    \nERROR_MESSAGE=" + (" " * 80) + "\nAS_OF_DATE=20260329\n"
            return SandboxRunResponse(
                job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10,
                outputs={"stdout": base64.b64encode(out.encode("utf-8")).decode("ascii")},
            )
        return SandboxRunResponse(
            job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10,
            outputs={"stdout": base64.b64encode(b"RESULT=Y").decode("ascii")},
        )

    client = TestClient(create_app(
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    ))
    run_id = client.post("/api/runs", json={"module": "VALENGN"}).json()["run_id"]
    resp = client.post(
        f"/api/runs/{run_id}/execute",
        json={"compare_legacy": True, "enable_repair": True, "generate_stage2_inputs": True},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    stages = [e["stage"] for e in body["run"]["token_ledger"]]
    assert "stage2_gen" in stages
    assert "stage2" in stages

    audit_events = client.get(f"/api/runs/{run_id}/audit").json()["events"]
    s2 = next(e["payload"] for e in audit_events if e["event_type"] == "stage2_completed")
    assert s2["generated_fixture_count"] >= 2
    assert set(s2["generated_origins"]) == {"boundary", "gemini"}
    # C15: Only repair-split generated cases enter Stage 2 prediction; generated held-out cases stay isolated
    pred_prompt = next(p for p in prompts_seen if "predicting expected" in p.lower())
    s3_payload = next(e["payload"] for e in audit_events if e["event_type"] == "stage3_completed")
    for hid in s3_payload["heldout_case_ids"]:
        assert hid not in pred_prompt


def test_intcalc_stage2_prediction_prompt_includes_ws_rpt_format() -> None:
    from backend.stages.stage2_tests import _load_copybook_reference_text

    repo_root = Path(__file__).resolve().parents[2]
    ref = _load_copybook_reference_text(
        "INTCALC", repo_root / "samples" / "cobol-banking-masterclass"
    )
    assert "WS-RPT-HEADER-1" in ref
    assert "WS-RPT-DETAIL" in ref
    assert "WS-RPT-TOTAL-LINE" in ref


def test_ps01_3_traceability_coverage_report_and_raw_traces(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_db(tmp_path, monkeypatch)
    art_dir = tmp_path / "artifacts_ps013"
    monkeypatch.setenv("CODEVOUCH_ARTIFACTS_DIR", str(art_dir))

    def fake_sdk(model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int]:
        if "RULE_ID_REGEX" in prompt or "business rules" in prompt.lower():
            return json.dumps({
                "rules": [
                    {
                        "rule_id": "R-VALENGN-001",
                        "module": "VALENGN",
                        "statement": "Validate bank code.",
                        "category": "validation",
                        "lines": [{"file": "VALENGN.cbl", "start": 188, "end": 192}],
                        "risk_flags": [],
                        "comment_claims": [],
                        "verified_symbols": ["WS-VALID-BANK-CODES"],
                        "static_verified": True,
                    },
                    {
                        "rule_id": "R-VALENGN-002",
                        "module": "VALENGN",
                        "statement": "Copybook error constants.",
                        "category": "io",
                        "lines": [{"file": "ERRCODES.cpy", "start": 10, "end": 20}],
                        "risk_flags": [],
                        "comment_claims": [],
                        "verified_symbols": ["ERR-INVALID-ACCT-NUM"],
                        "static_verified": True,
                    },
                ]
            }), 400, 120
        if "predicting expected" in prompt.lower():
            import re as _re
            cids = _re.findall(r'"case_id":\s*"([^"]+)"', prompt)
            return json.dumps({
                "predictions": [
                    {
                        "case_id": cid,
                        "rule_ids": ["R-VALENGN-001"],
                        "expected_linkage": {"LS-RESULT-CODE": "Y", "LS-ERROR-CODE": "", "LS-ERROR-MESSAGE": ""},
                        "expected_stdout": "",
                    }
                    for cid in cids
                ]
            }), 350, 140
        return VALID_VALENGN_JAVA, 600, 200

    def fake_sandbox(target: str, req: SandboxRunRequest) -> SandboxRunResponse:
        if req.kind == SandboxKind.COMPILE:
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10)
        if target == "cobol":
            out = "RESULT=Y\nERROR_CODE=    \nERROR_MESSAGE=" + (" " * 80) + "\nAS_OF_DATE=20260329\n"
            raw_trace = "VALENGN.cbl:188: VALENGN 1000-VALIDATE-ACCOUNT-NUMBER\nVALENGN.cbl:190: VALENGN 1000-VALIDATE-ACCOUNT-NUMBER\n"
            return SandboxRunResponse(
                job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10,
                outputs={
                    "stdout": base64.b64encode(out.encode("utf-8")).decode("ascii"),
                    "trace": base64.b64encode(raw_trace.encode("utf-8")).decode("ascii"),
                },
            )
        return SandboxRunResponse(
            job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, duration_ms=10,
            outputs={"stdout": base64.b64encode(b"RESULT=Y").decode("ascii")},
        )

    client = TestClient(create_app(
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=SandboxClient(handler=fake_sandbox),
    ))
    run_id = client.post("/api/runs", json={"module": "VALENGN"}).json()["run_id"]
    resp = client.post(f"/api/runs/{run_id}/execute", json={"compare_legacy": True})
    assert resp.status_code == 200

    run_dir = art_dir / run_id
    assert (run_dir / "stage2_raw_traces.json").is_file()
    assert (run_dir / "stage2_trace.jsonl").is_file()
    cov = json.loads((run_dir / "traceability_report.json").read_text(encoding="utf-8"))
    assert cov["rules"]["total"] == 2
    assert cov["rules"]["static_valid"] == 2
    assert cov["rules"]["dynamic_traced"] == 1
    assert cov["rules"]["details"] == [{"rule_id": "R-VALENGN-002", "reason": "copybook_declaration_only"}]
    assert cov["tests"]["with_raw_trace"] == 7
    assert cov["tests"]["with_normalized_trace"] == 7
    assert cov["changes"]["java_to_cobol_lines_inferred"] is False
    assert cov["trace_artifacts"]["raw_trace_retained"] is True
    assert cov["trace_artifacts"]["normalized_trace_retained"] is True


