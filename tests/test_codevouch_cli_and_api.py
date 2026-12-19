"""Integration tests for codevouch CLI, public API, offline examples, and B0/B1 API honesty."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

from codevouch import ExitCode, verify, verify_from_config
from codevouch.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = REPO_ROOT / "examples"

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    "config_rel,expected_exit",
    [
        ("rounding-half-up-vs-bankers/codevouch.yaml", ExitCode.SUCCESS),
        ("rounding-half-up-vs-bankers/codevouch-buggy.yaml", ExitCode.MISMATCH),
        ("interest-calculation/codevouch.yaml", ExitCode.SUCCESS),
        ("interest-calculation/codevouch-buggy.yaml", ExitCode.MISMATCH),
        ("salary-calculation/codevouch.yaml", ExitCode.SUCCESS),
        ("salary-calculation/codevouch-buggy.yaml", ExitCode.MISMATCH),
        ("invoice-totals/codevouch-percent.yaml", ExitCode.MISMATCH),
        ("fixed-width-account-record/codevouch.yaml", ExitCode.SUCCESS),
        ("fixed-width-account-record/codevouch-buggy.yaml", ExitCode.MISMATCH),
    ],
)
def test_all_offline_examples_produce_expected_verdicts(config_rel: str, expected_exit: ExitCode) -> None:
    cfg_path = EXAMPLES / config_rel
    result = verify_from_config(cfg_path)
    assert result.exit_code == expected_exit
    assert result.source_hashes
    assert result.input_hashes


def test_invoice_percent_example_switches_policy_explicitly() -> None:
    cfg = EXAMPLES / "invoice-totals" / "codevouch-percent.yaml"
    strict_res = verify_from_config(cfg, policy_override="strict-v2")
    legacy_res = verify_from_config(cfg, policy_override="legacy-v1")
    assert strict_res.exit_code == ExitCode.MISMATCH
    assert legacy_res.exit_code == ExitCode.SUCCESS


def test_public_verify_api_offline_mode() -> None:
    ex = EXAMPLES / "rounding-half-up-vs-bankers"
    res = verify(
        original=ex / "original.cbl",
        translated=ex / "Buggy.java",
        expected_outputs=ex / "expected.json",
        actual_outputs=ex / "actual_buggy.json",
    )
    assert not res.passed
    assert res.summary.matched == 1
    assert res.summary.value_mismatches == 2


def test_public_verify_api_rejects_unsupported_mode() -> None:
    ex = EXAMPLES / "rounding-half-up-vs-bankers"
    rc = cli_main(["verify", "--config", str(ex / "codevouch.yaml"), "--mode", "quantum", "--format", "json"])
    assert rc == int(ExitCode.INVALID_CONFIG)


def test_cli_doctor_capabilities_validate_and_benchmark_replay(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["doctor", "--format", "json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["ok"] is True
    assert doc["mode_a_offline_ready"] is True

    assert cli_main(["capabilities", "--format", "json"]) == 0
    cap = json.loads(capsys.readouterr().out)
    assert "cobol" in cap["languages"]["original"]

    cfg = str(EXAMPLES / "rounding-half-up-vs-bankers" / "codevouch.yaml")
    assert cli_main(["validate-config", cfg, "--format", "json"]) == 0
    val = json.loads(capsys.readouterr().out)
    assert val["ok"] is True

    runs_dir = str(REPO_ROOT / "reports" / "runs" / "final_remediation")
    assert cli_main(["benchmark", "--replay", "--runs-dir", runs_dir, "--format", "json"]) == 0
    bm = json.loads(capsys.readouterr().out)
    assert bm["mode"] == "replay_only"
    assert bm["summary"]["scored_runs"] == 30


def test_cli_compare_json_errors_remain_parseable(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(
        [
            "compare",
            "--expected",
            str(tmp_path / "does-not-exist.json"),
            "--actual",
            str(tmp_path / "also-missing.json"),
            "--format",
            "json",
        ]
    )
    assert rc == int(ExitCode.INVALID_CONFIG)
    err = json.loads(capsys.readouterr().out)
    assert err["ok"] is False
    assert err["error"]["code"] == "FILE_NOT_FOUND"


def test_cli_report_roundtrip_html(tmp_path: Path) -> None:
    cfg = EXAMPLES / "rounding-half-up-vs-bankers" / "codevouch-buggy.yaml"
    res_json = tmp_path / "result.json"
    out_html = tmp_path / "report.html"
    assert cli_main(["verify", "--config", str(cfg), "--format", "json", "--output", str(res_json)]) == int(
        ExitCode.MISMATCH
    )
    assert cli_main(["report", "--input", str(res_json), "--format", "html", "--output", str(out_html)]) == 0
    html_text = out_html.read_text(encoding="utf-8")
    assert "CodeVouch Verification Report" in html_text
    assert "ROUND-001" in html_text


def test_cli_version_and_unsupported_language(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["--version"]) == 0
    assert "codevouch" in capsys.readouterr().out.lower()

    (tmp_path / "a.rpg").write_text("C TEST", encoding="utf-8")
    (tmp_path / "b.rs").write_text("fn main() {}", encoding="utf-8")
    cfg = tmp_path / "rpg.yaml"
    cfg.write_text(
        "version: 1\n"
        "mode: offline\n"
        "original:\n  language: rpg\n  source: a.rpg\n"
        "translated:\n  language: rust\n  source: b.rs\n",
        encoding="utf-8",
    )
    rc = cli_main(["verify", "--config", str(cfg), "--format", "json"])
    assert rc == int(ExitCode.UNSUPPORTED)
    err = json.loads(capsys.readouterr().out)
    assert err["error"]["code"] == "UNSUPPORTED_LANGUAGE"


def test_backend_rejects_non_b2_live_arm_labels() -> None:
    from backend.core.app import create_app

    client = TestClient(create_app())
    for arm in ("B0", "B1"):
        resp = client.post("/api/runs", json={"module": "VALENGN", "baseline": arm})
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "UNSUPPORTED_BASELINE_ARM"

    assert sys.version_info >= (3, 11)
