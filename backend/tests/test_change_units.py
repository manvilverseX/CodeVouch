"""Tests for method-level ChangeUnit splitting, COBOL paragraph links, multi-unit review API, and v2 fixtures."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.audit.db import get_engine
from backend.core.app import create_app
from backend.core.contracts import (
    ChangeReviewState,
    ChangeUnit,
    DiffKind,
    FieldDiff,
    OutputChannel,
    ParityResult,
    ParityVerdict,
    SandboxKind,
    SandboxRunResponse,
    SandboxStatus,
    SourceLineRange,
    SourceLocation,
)
from backend.core.gemini_client import GeminiClient
from backend.core.sample_runs import load_runs
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.sandboxes.fixture_split import load_split_manifest
from backend.stages.change_units import (
    assign_java_line_ranges,
    build_change_units,
    link_diff_to_java_unit,
    recompute_units_after_edit,
    split_java_methods,
)
from backend.stages.stage3_translate import c16_translation_spec
from eval.baselines import load_canonical_cases


def _valengn_three_unit_java() -> str:
    return (
        "package com.codevouch.gen.valengn;\n"
        "import java.math.BigDecimal;\n"
        "import java.time.Clock;\n"
        "public class ValengnTranslation {\n"
        "    // @cobol 0000-MAIN\n"
        "    public static void main(String[] args) {\n"
        "        Clock clock = Clock.systemUTC();\n"
        "        System.out.println(BigDecimal.ZERO + \"|\" + clock.instant());\n"
        "    }\n"
        "    // @cobol 1000-VALIDATE-ACCOUNT-NUMBER\n"
        "    private static void validateAcct() {\n"
        "        System.out.println(\"OK\");\n"
        "    }\n"
        "    // @cobol 2000-VALIDATE-DATE\n"
        "    private static void validateDate() {\n"
        "        System.out.println(\"OK\");\n"
        "    }\n"
        "}"
    )


def test_assign_java_line_ranges_exact_18_line_three_method_file() -> None:
    java = _valengn_three_unit_java()
    assert len(java.splitlines()) == 18
    slices = split_java_methods(java)
    assert len(slices) == 3
    ranges = assign_java_line_ranges(java, slices, "ValengnTranslation.java")
    assert [(r.start, r.end) for r in ranges] == [(1, 9), (10, 13), (14, 18)]
    assert ranges[-1].end == 18


def test_lossless_split_with_braces_in_strings_comments_and_nested_class() -> None:
    java = (
        "package com.codevouch.gen.valengn;\n\n"
        "import java.util.function.Supplier;\n\n"
        "public class ValengnTranslation {\n"
        "    private String note = \"} { // @cobol FAKE \\\"str\\\"\";\n"
        "    private Supplier<String> fn = () -> { return \"ok\"; };\n"
        "    static { String s = \"{}\"; }\n"
        "    public ValengnTranslation() {}\n"
        "    enum Mode { A, B }\n"
        "    record Pair(int a, int b) {}\n\n"
        "    // @cobol 0000-MAIN\n"
        "    public static void main(String[] args) {\n"
        "        /* } { comment */\n"
        "        String tb = \"\"\"\n"
        "        // @cobol NOT-A-MARKER\n"
        "        { not a brace }\n"
        "        \"\"\";\n"
        "        char c = '}';\n"
        "        helperOne();\n"
        "    }\n\n"
        "    private static void helperOne() {}\n"
        "    private static void helperTwo() {}\n\n"
        "    static class Nested {\n"
        "        // @cobol 1000-VALIDATE-ACCOUNT-NUMBER\n"
        "        void check() {}\n"
        "    }\n"
        "}\n"
    )
    slices = split_java_methods(java)
    assert "".join(s.java_code for s in slices) == java
    assert len(slices) == 4
    assert slices[1].cobol_markers == ["0000-MAIN"]
    assert slices[2].title == "Shared helper code"
    assert slices[2].cobol_markers == []
    assert slices[3].cobol_markers == ["1000-VALIDATE-ACCOUNT-NUMBER"]
    all_markers = [m for s in slices for m in s.cobol_markers]
    assert "FAKE" not in all_markers
    assert "NOT-A-MARKER" not in all_markers


def test_lossless_split_on_saved_remediation_java_with_markers() -> None:
    repo = Path(__file__).resolve().parents[2]
    for mod in ("VALENGN", "INTCALC"):
        candidates = sorted((repo / "reports" / "artifacts" / "remediation").glob(f"*{mod.lower()}*/final_translation.java"))
        if not candidates:
            continue
        src = candidates[0].read_text(encoding="utf-8")
        # Inject two @cobol markers before static/public methods to exercise real file splitting
        marked = src.replace("public static void main", "// @cobol 0000-MAIN\n    public static void main", 1)
        marked = marked.replace("private static ", "// @cobol HELPER-PARA\n    private static ", 1)
        slices = split_java_methods(marked)
        assert "".join(s.java_code for s in slices) == marked
        if "// @cobol HELPER-PARA" in marked:
            assert len(slices) >= 2


def test_missing_and_unknown_markers() -> None:
    cobol = (
        "       IDENTIFICATION DIVISION.\n"
        "       PROCEDURE DIVISION.\n"
        "       0000-MAIN.\n"
        "           STOP RUN.\n"
    )
    java_unknown = (
        "public class A {\n"
        "    // @cobol 0000-MAIN\n"
        "    void m1() {}\n"
        "    // @cobol DOES-NOT-EXIST\n"
        "    void m2() {}\n"
        "}\n"
    )
    units, _ = build_change_units(
        run_id="11111111-1111-1111-1111-111111111111",
        module="VALENGN",
        java_package="com.codevouch.gen.valengn",
        java_class="ValengnTranslation",
        java_code=java_unknown,
        cobol_source=cobol,
        cobol_file="VALENGN.cbl",
        rules=[],
        parity_results=[],
        evidence_valid=True,
        updated_at="2026-12-14T00:00:00Z",
    )
    assert len(units) == 2
    assert units[0].mapping_basis == "translator_named_paragraph"
    assert units[0].cobol_paragraphs == ["0000-MAIN"]
    assert units[1].mapping_basis == "unmapped"
    assert units[1].unresolved_paragraphs == ["DOES-NOT-EXIST"]


def test_multi_unit_api_accept_edit_reject_outage_and_compile_fail(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "multi_unit.db"
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_engine.cache_clear()

    java_src = _valengn_three_unit_java()
    sandbox_mode = {"mode": "pass", "seen_java": "", "call_count": 0}

    def fake_sdk(_model: str, prompt: str, _t: float, _s: int) -> tuple[str, int, int]:
        if "predicting expected COBOL" in prompt:
            return json.dumps({"predictions": []}), 100, 50
        if "Extract business rules" in prompt:
            return json.dumps([
                {
                    "rule_id": "R-VALENGN-001",
                    "statement": "Validate bank code.",
                    "category": "validation",
                    "lines": [{"file": "VALENGN.cbl", "start": 188, "end": 195}],
                    "risk_flags": [],
                    "comment_claims": [],
                    "verified_symbols": ["WS-AV-BANK-CODE"],
                }
            ]), 100, 50
        return java_src, 200, 100

    class FakeSandbox(SandboxClient):
        def __init__(self) -> None:
            pass

        def run_cobol(self, req):
            return SandboxRunResponse(
                job_id=req.job_id,
                status=SandboxStatus.OK,
                exit_code=0,
                outputs={"stdout": "RESULT=Y\nERROR_CODE=0000\nERROR_MESSAGE=\nAS_OF_DATE=20260329\n"},
                duration_ms=5,
            )

        def run_java(self, req):
            sandbox_mode["call_count"] += 1
            for k, v in req.workdir_files.items():
                if k.endswith("ValengnTranslation.java"):
                    sandbox_mode["seen_java"] = base64.b64decode(v).decode("utf-8")
            if sandbox_mode["mode"] == "outage":
                raise SandboxClientError("SANDBOX_DOWN", "java sandbox down", retryable=True)
            if req.kind == SandboxKind.COMPILE and sandbox_mode["mode"] == "compile_fail":
                return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.COMPILE_ERROR, exit_code=1, outputs={"stderr": "compile error"}, duration_ms=5)
            out = "RESULT=N\nERROR_CODE=9999\nERROR_MESSAGE=diff\nAS_OF_DATE=20260329\n" if sandbox_mode["mode"] == "mismatch" else "RESULT=Y\nERROR_CODE=0000\nERROR_MESSAGE=\nAS_OF_DATE=20260329\n"
            return SandboxRunResponse(job_id=req.job_id, status=SandboxStatus.OK, exit_code=0, outputs={"stdout": out}, duration_ms=5)

    app = create_app(
        gemini_client=GeminiClient(sdk_caller=fake_sdk, sleep_fn=lambda _: None),
        sandbox_client=FakeSandbox(),
    )
    client = TestClient(app)

    run_id = client.post("/api/runs", json={"module": "VALENGN", "baseline": "B2"}).json()["run_id"]
    exec_res = client.post(f"/api/runs/{run_id}/execute", json={"enable_repair": False, "compare_legacy": True})
    assert exec_res.status_code == 200
    body = exec_res.json()
    assert len(body["changes"]) == 3
    # Parity results counted once across 3 units (9 VALENGN fixtures, NOT 27)
    assert len(body["run"]["parity_results"]) == 9
    assert body["run"]["total_change_count"] == 3
    assert body["run"]["accepted_change_count"] == 0
    assert body["run"]["human_accepted"] is False

    audit_before = client.get(f"/api/runs/{run_id}/audit").json()
    assert audit_before["events"][-1]["payload"]["whole_java_sha256"]

    c1, c2, c3 = [u["change_id"] for u in body["changes"]]

    # Accept C1 -> program not yet accepted (1 of 3)
    r_acc = client.post(f"/api/runs/{run_id}/changes/{c1}/review", json={"action": "accept"}).json()
    assert r_acc["accepted_change_count"] == 1
    assert r_acc["human_accepted"] is False
    assert r_acc["changes"][0]["state"] == "accepted"

    # Reject C3
    r_rej = client.post(f"/api/runs/{run_id}/changes/{c3}/review", json={"action": "reject", "reason": "Wrong date check"}).json()
    assert r_rej["changes"][2]["state"] == "rejected"

    # Sandbox outage on Edit C2 -> 502 and leaves state and ledger untouched
    audit_pre_outage = client.get(f"/api/runs/{run_id}/audit").json()
    sandbox_mode["mode"] = "outage"
    r_outage = client.post(f"/api/runs/{run_id}/changes/{c2}/review", json={"action": "edit", "edited_code": "    // @cobol 1000-VALIDATE-ACCOUNT-NUMBER\n    private static void validateAcct() { int x = 1; }\n"})
    assert r_outage.status_code == 502
    assert client.get(f"/api/runs/{run_id}/audit").json()["head_hash"] == audit_pre_outage["head_hash"]

    # Edit C2 with longer slice -> rebuilds full file, moves C1 to rechecked, keeps C3 rejected, updates post-edit java_lines & diff links
    sandbox_mode["mode"] = "mismatch"
    edited_c2 = (
        "    // @cobol 1000-VALIDATE-ACCOUNT-NUMBER\n"
        "    private static void validateAcct() {\n"
        "        // extra line 1\n"
        "        // extra line 2\n"
        "        System.out.println(\"OK\");\n"
        "    }\n"
    )
    r_edit = client.post(f"/api/runs/{run_id}/changes/{c2}/review", json={"action": "edit", "edited_code": edited_c2}).json()
    assert "extra line 1" in sandbox_mode["seen_java"]
    assert "validateDate" in sandbox_mode["seen_java"]
    assert r_edit["changes"][0]["state"] == "rechecked"
    assert r_edit["changes"][1]["state"] == "rechecked"
    assert r_edit["changes"][2]["state"] == "rejected"
    assert r_edit["accepted_change_count"] == 0
    assert r_edit["human_accepted"] is False
    total_lines = len(r_edit["java_code"].splitlines())
    ranges = [(u["java_lines"]["start"], u["java_lines"]["end"]) for u in r_edit["changes"]]
    assert ranges[0][0] == 1 and ranges[-1][1] == total_lines
    assert ranges[0][1] + 1 == ranges[1][0] and ranges[1][1] + 1 == ranges[2][0]

    # Compile failure on edit -> evidence_valid=False, accepting requires typed reason
    sandbox_mode["mode"] = "compile_fail"
    r_cf = client.post(f"/api/runs/{run_id}/changes/{c2}/review", json={"action": "edit", "edited_code": edited_c2.replace("extra line 1", "broken line")}).json()
    assert r_cf["change"]["evidence_valid"] is False
    assert client.post(f"/api/runs/{run_id}/changes/{c2}/review", json={"action": "accept"}).status_code == 422

    # Accepting all 3 with reason sets human_accepted=True
    assert client.post(f"/api/runs/{run_id}/changes/{c1}/review", json={"action": "accept", "reason": "Reviewed override"}).status_code == 200
    assert client.post(f"/api/runs/{run_id}/changes/{c2}/review", json={"action": "accept", "reason": "Reviewed override"}).status_code == 200
    r_final = client.post(f"/api/runs/{run_id}/changes/{c3}/review", json={"action": "accept", "reason": "Reviewed override"}).json()
    assert r_final["accepted_change_count"] == 3
    assert r_final["human_accepted"] is True


def test_old_sample_runs_load_review_and_ledger_verifies(tmp_path: Path, monkeypatch) -> None:
    repo = Path(__file__).resolve().parents[2]
    sample_path = repo / "deploy" / "sample_runs.json"
    if not sample_path.exists():
        return
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite:///{(tmp_path / 'sample.db').as_posix()}")
    get_engine.cache_clear()
    app = create_app()
    client = TestClient(app)
    client.get("/api/runs")
    load_runs(json.loads(sample_path.read_text(encoding="utf-8")))
    runs = client.get("/api/runs").json()
    assert len(runs) >= 1
    first = runs[0]
    rid = first["run_id"]
    audit = client.get(f"/api/runs/{rid}/audit").json()
    assert audit["verified"] is True
    changes = client.get(f"/api/runs/{rid}/changes").json()["changes"]
    assert len(changes) == 1
    cid = changes[0]["change_id"]
    rev = client.post(f"/api/runs/{rid}/changes/{cid}/review", json={"action": "accept", "reason": "Old run review test"})
    assert rev.status_code == 200
    reloaded = client.get(f"/api/runs/{rid}").json()
    assert reloaded["accepted_change_count"] == 1
    assert reloaded["total_change_count"] == 1
    assert reloaded["human_accepted"] is True
    listed = next(r for r in client.get("/api/runs").json() if r["run_id"] == rid)
    assert listed["accepted_change_count"] == 1
    assert listed["total_change_count"] == 1
    assert listed["human_accepted"] is True

    # Simulate pre-change saved DB snapshot lacking stored counts even though unit is accepted
    from sqlalchemy import update as sql_update
    from backend.audit.db import RunSnapshotRow

    raw_zeroed = {**reloaded, "accepted_change_count": 0, "total_change_count": 0, "human_accepted": False}
    with get_engine().begin() as conn:
        conn.execute(sql_update(RunSnapshotRow).where(RunSnapshotRow.run_id == rid).values(run_json=json.dumps(raw_zeroed)))
    app2 = create_app()
    client2 = TestClient(app2)
    old_get = client2.get(f"/api/runs/{rid}").json()
    old_list = next(r for r in client2.get("/api/runs").json() if r["run_id"] == rid)
    assert old_get["accepted_change_count"] == 1 and old_get["total_change_count"] == 1 and old_get["human_accepted"] is True
    assert old_list["accepted_change_count"] == 1 and old_list["total_change_count"] == 1 and old_list["human_accepted"] is True


def test_fixtures_v2_and_c16_edited_pic_sign_rule() -> None:
    repo = Path(__file__).resolve().parents[2]
    v2 = repo / "fixtures_v2"
    for mod in ("VALENGN", "INTCALC"):
        cases, split_sha = load_canonical_cases(mod, v2)
        manifest = load_split_manifest(v2 / mod / "split.json")
        assert split_sha == manifest.integrity_sha256
        assert len([c for c in cases if c["split"] == "repair"]) == 10
        assert len([c for c in cases if c["split"] == "heldout"]) == 10
        assert manifest.total_cases == 20

    spec = c16_translation_spec("INTCALC")
    assert "edited picture without `+`, `-`, `CR`, or `DB`" in spec
    assert "WS-RD-DAYS" not in spec
    assert "WS-DAYS-IN-PERIOD" not in spec
