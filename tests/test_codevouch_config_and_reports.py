"""Tests for declarative config safety, float rejection, and XSS-safe report generation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from codevouch import (
    CaseResult,
    ComparisonStatus,
    ConfigurationError,
    ExitCode,
    FieldDifference,
    VerificationResult,
    compare_outputs,
    load_config,
    render_report,
)
from codevouch.verification.engine import build_summary

pytestmark = pytest.mark.offline


def test_config_rejects_shell_command_keys(tmp_path: Path) -> None:
    cfg_file = tmp_path / "codevouch.yaml"
    cfg_file.write_text(
        "version: 1\n"
        "original:\n  language: cobol\n  source: a.cbl\n"
        "translated:\n  language: java\n  source: B.java\n  command: rm -rf /\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError) as exc:
        load_config(cfg_file)
    assert exc.value.code == "FORBIDDEN_CONFIG_KEY"


def test_config_rejects_path_traversal(tmp_path: Path) -> None:
    from codevouch.config import resolve_declared_path

    sub = tmp_path / "proj"
    sub.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")

    # Relative traversal rejected.
    with pytest.raises(ConfigurationError) as exc_rel:
        resolve_declared_path(sub, "../outside.txt")
    assert exc_rel.value.code == "PATH_TRAVERSAL_REJECTED"

    # Absolute path outside base_dir MUST also be rejected.
    with pytest.raises(ConfigurationError) as exc_abs:
        resolve_declared_path(sub, str(outside.resolve()))
    assert exc_abs.value.code == "PATH_TRAVERSAL_REJECTED"

    # Absolute path INSIDE base_dir is allowed.
    inside = sub / "ok.cbl"
    inside.write_text("DISPLAY 1", encoding="utf-8")
    assert resolve_declared_path(sub, str(inside.resolve())) == inside.resolve()

    # Null byte and blank paths rejected.
    with pytest.raises(ConfigurationError) as exc_nul:
        resolve_declared_path(sub, "ok.cbl\x00.txt")
    assert exc_nul.value.code == "INVALID_CONFIG_PATH"

    # Symlink escape rejected (when OS permits creating symlinks without elevation).
    link = sub / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pass
    else:
        with pytest.raises(ConfigurationError) as exc_sym:
            resolve_declared_path(sub, "link.txt")
        assert exc_sym.value.code == "PATH_TRAVERSAL_REJECTED"


def test_file_size_limits_enforced(tmp_path: Path) -> None:
    from codevouch.config import MAX_CONFIG_BYTES, MAX_SOURCE_BYTES, check_file_size

    big_src = tmp_path / "big.cbl"
    big_src.write_bytes(b"A" * (MAX_SOURCE_BYTES + 1))
    with pytest.raises(ConfigurationError) as exc_src:
        check_file_size(big_src, max_bytes=MAX_SOURCE_BYTES, label="Original source")
    assert exc_src.value.code == "FILE_TOO_LARGE"

    big_cfg = tmp_path / "codevouch.yaml"
    big_cfg.write_bytes(b"a: 1\n" * ((MAX_CONFIG_BYTES // 5) + 5))
    with pytest.raises(ConfigurationError) as exc_cfg:
        load_config(big_cfg)
    assert exc_cfg.value.code == "CONFIG_TOO_LARGE"


def test_docker_sandbox_fails_safely_when_unavailable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from codevouch.exceptions import UnsupportedProgramError
    from codevouch.execution import docker_runner

    src = tmp_path / "a.cbl"
    src.write_text("STOP RUN.", encoding="utf-8")
    java = tmp_path / "A.java"
    java.write_text("public class A { public static void main(String[] a) {} }", encoding="utf-8")

    # Simulate Docker missing from PATH -> must fail safely, NEVER execute on host.
    monkeypatch.setattr(docker_runner.shutil, "which", lambda _name: None)
    with pytest.raises(UnsupportedProgramError) as exc:
        docker_runner.execute_pair_in_sandbox(
            original_language="cobol",
            original_source=src,
            translated_language="java",
            translated_source=java,
            cases=[{"case_id": "C1", "stdin": ""}],
        )
    assert exc.value.code == "DOCKER_UNAVAILABLE"


def test_oversized_execution_output_never_produces_pass() -> None:
    from codevouch.verification.engine import _paired_items_to_case_results

    executed = [
        {
            "case_id": "BIG-1",
            "expected": "0.01\n",
            "actual": "",
            "orig_ok": True,
            "trans_ok": False,
            "trans_phase": "output_too_large",
            "trans_error": "stdout exceeded 1000000 bytes limit; refusing to truncate and risk a false PASS.",
            "duration_ms": 12,
        }
    ]
    cases = _paired_items_to_case_results(executed, resolve_policy_strict())
    assert len(cases) == 1
    assert cases[0].status == ComparisonStatus.EXECUTION_ERROR
    summary = build_summary(cases)
    assert summary.verdict == "ERROR"
    assert summary.exit_code == int(ExitCode.EXECUTION_ERROR)


def resolve_policy_strict():
    from codevouch import resolve_policy

    return resolve_policy("strict-v2")


def test_container_driver_rejects_oversized_stdout_without_truncating() -> None:
    from codevouch.execution.docker_runner import _CONTAINER_DRIVER

    assert "output_too_large" in _CONTAINER_DRIVER
    assert "check_output_size" in _CONTAINER_DRIVER
    assert "stdout\": clip(" not in _CONTAINER_DRIVER


def test_docker_runner_sets_linux_nonroot_staging_dir_mode() -> None:
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "codevouch" / "execution" / "docker_runner.py"
    text = src.read_text(encoding="utf-8")
    assert 'if os.name == "posix":' in text
    assert "os.chmod(stage_dir, 0o700)" in text
    assert "os.chmod(payload_dir, 0o755)" in text
    assert "os.chmod(item, 0o444)" in text


def test_duplicate_json_keys_and_duplicate_case_ids_rejected(tmp_path: Path) -> None:
    from codevouch.execution.offline import load_json_or_text, normalize_case_outputs

    dup_json = tmp_path / "dup.json"
    dup_json.write_text('{"C1": "bad", "C1": "good"}', encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_key:
        load_json_or_text(dup_json)
    assert exc_key.value.code == "DUPLICATE_JSON_KEY"

    with pytest.raises(ConfigurationError) as exc_cid:
        normalize_case_outputs(
            [{"case_id": "C1", "output": "0.00"}, {"case_id": "C1", "output": "0.01"}],
            label="actual",
        )
    assert exc_cid.value.code == "DUPLICATE_CASE_ID"


def test_json_decimal_precision_preserved_and_floats_rejected(tmp_path: Path) -> None:
    from codevouch.execution.offline import load_json_or_text

    exp = tmp_path / "exp.json"
    act = tmp_path / "act.json"
    exp.write_text('{"C1": {"amt": 12345678901234567890.01}}', encoding="utf-8")
    act.write_text('{"C1": {"amt": 12345678901234567890.02}}', encoding="utf-8")

    # Under reject_floats=False, exact Decimal digits are preserved (no binary float collapse).
    res = compare_outputs(exp, act, policy="strict-v2")
    assert res.passed is False
    assert res.cases[0].status == ComparisonStatus.VALUE_MISMATCH

    # Under reject_floats=True, raw JSON float values are rejected.
    with pytest.raises(ConfigurationError) as exc:
        load_json_or_text(exp, reject_floats=True)
    assert exc.value.code == "FLOAT_NOT_ALLOWED"


def test_config_rejects_missing_and_malformed_files(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        load_config(tmp_path / "missing.yaml")

    bad = tmp_path / "bad.yaml"
    bad.write_text(":::not-yaml:::\n  [", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(bad)


def test_compare_outputs_empty_suite_rejected(tmp_path: Path) -> None:
    exp = tmp_path / "exp.json"
    act = tmp_path / "act.json"
    exp.write_text("{}", encoding="utf-8")
    act.write_text("{}", encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc:
        compare_outputs(exp, act)
    assert exc.value.code == "EMPTY_TEST_SUITE"


def test_compare_outputs_handles_paths_with_spaces(tmp_path: Path) -> None:
    spaced = tmp_path / "dir with spaces"
    spaced.mkdir()
    exp = spaced / "expected out.json"
    act = spaced / "actual out.json"
    exp.write_text(json.dumps({"C1": {"amt": "10.00"}}), encoding="utf-8")
    act.write_text(json.dumps({"C1": {"amt": "10.00"}}), encoding="utf-8")
    res = compare_outputs(exp, act)
    assert res.passed is True
    assert res.exit_code == ExitCode.SUCCESS


def test_summary_never_passes_on_empty_error_or_inconclusive() -> None:
    assert build_summary([]).verdict == "INCONCLUSIVE"
    assert build_summary([]).exit_code == int(ExitCode.INVALID_CONFIG)

    err = build_summary([CaseResult(case_id="E1", status=ComparisonStatus.COMPILATION_ERROR, error_message="bad")])
    assert err.verdict == "ERROR"
    assert err.exit_code == int(ExitCode.EXECUTION_ERROR)

    to = build_summary([CaseResult(case_id="T1", status=ComparisonStatus.TIMEOUT, error_message="timeout")])
    assert to.verdict == "ERROR"
    assert to.exit_code == int(ExitCode.EXECUTION_ERROR)

    inc = build_summary([CaseResult(case_id="I1", status=ComparisonStatus.INCONCLUSIVE)])
    assert inc.verdict == "INCONCLUSIVE"
    assert inc.exit_code == int(ExitCode.MISMATCH)


def test_html_report_escapes_untrusted_content() -> None:
    xss = "<script>alert('xss')</script>"
    diff = FieldDifference(
        record=1,
        field=xss,
        status=ComparisonStatus.VALUE_MISMATCH,
        expected="1.00",
        actual=xss,
        note=xss,
    )
    case = CaseResult(case_id=xss, status=ComparisonStatus.VALUE_MISMATCH, differences=[diff])
    result = VerificationResult(name=xss, cases=[case], summary=build_summary([case]))

    html_out = render_report(result, "html")
    assert "<script>" not in html_out
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_out

    md_out = render_report(result, "markdown")
    assert "FAIL" in md_out

    json_out = render_report(result, "json")
    parsed = json.loads(json_out)
    assert parsed["summary"]["verdict"] == "FAIL"

    text_out = render_report(result, "text")
    assert "Verdict: FAIL" in text_out


def test_render_report_rejects_unknown_format() -> None:
    res = VerificationResult()
    with pytest.raises(ConfigurationError):
        render_report(res, "pdf")
