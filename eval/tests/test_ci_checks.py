"""Unit and repository-level verification tests for eval/ci_checks.py."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

from eval.ci_checks import (
    check_banned_words,
    check_samples_integrity,
    check_secrets,
    run_all_checks,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_live_repository_passes_all_ci_checks() -> None:
    assert run_all_checks(REPO_ROOT) == 0


def test_banned_words_detector_flags_all_four_patterns(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    # Assemble strings dynamically so this test file itself stays 100% clean.
    samples = [
        "This output is " + "cer" + "tified ready.",
        "We " + "gua" + "rantee zero bugs.",
        "The Java module is " + "pro" + "ven equivalent to COBOL.",
        "Our tool " + "pro" + "ves equivalence formally.",
    ]
    readme.write_text("\n".join(samples) + "\n", encoding="utf-8")

    findings = check_banned_words(tmp_path)
    assert len(findings) == 4


def test_samples_sha256_check_detects_tampering_and_extra_files(tmp_path: Path) -> None:
    target_samples = tmp_path / "samples" / "cobol-banking-masterclass"
    shutil.copytree(REPO_ROOT / "samples" / "cobol-banking-masterclass", target_samples)
    eval_dir = tmp_path / "eval"
    eval_dir.mkdir()
    shutil.copy2(REPO_ROOT / "eval" / "samples_sha256.json", eval_dir / "samples_sha256.json")

    assert check_samples_integrity(tmp_path) == []

    # Flip one character in VALENGN.cbl and add an unexpected file.
    valengn = target_samples / "VALENGN.cbl"
    valengn.write_text(valengn.read_text(encoding="utf-8") + "\n* TAMPER\n", encoding="utf-8")
    (target_samples / "EXTRA.cbl").write_text("       IDENTIFICATION DIVISION.\n", encoding="utf-8")

    findings = check_samples_integrity(tmp_path)
    assert any("SHA-256 mismatch" in f and "VALENGN.cbl" in f for f in findings)
    assert any("Unexpected unpinned file" in f and "EXTRA.cbl" in f for f in findings)


def test_secret_scanner_detects_env_files_and_api_keys(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("GEMINI_API_KEY=placeholder\n", encoding="utf-8")
    fake_google_key = "AIza" + ("X" * 35)
    (tmp_path / "leak.py").write_text(f'KEY = "{fake_google_key}"\n', encoding="utf-8")

    findings = check_secrets(tmp_path)
    assert any(".env" in f for f in findings)
    assert any("Google API key" in f for f in findings)


def test_pricing_json_uses_decimal_strings_and_has_checked_date() -> None:
    pricing = json.loads((REPO_ROOT / "eval" / "pricing.json").read_text(encoding="utf-8"))
    assert pricing["checked"] == "2026-12-08"
    for model_id, rates in pricing["models"].items():
        assert isinstance(rates["input_per_1m_usd"], str), model_id
        assert isinstance(rates["output_per_1m_usd"], str), model_id


def test_secret_scan_accepts_an_empty_key_but_not_a_real_one(tmp_path: Path) -> None:
    env = tmp_path / ".env.example"
    env.write_text("GEMINI_API_KEY=\nGEMINI_PROVIDER=gemini_api\n", encoding="utf-8")
    assert check_secrets(tmp_path) == []
    env.write_text("GEMINI_API_KEY=" + "abc123" + "\nGEMINI_PROVIDER=gemini_api\n", encoding="utf-8")
    assert len(check_secrets(tmp_path)) == 1


def test_banned_word_scan_ignores_files_git_does_not_track(tmp_path: Path) -> None:
    term = "gua" + "ranteed"
    (tmp_path / "shown.md").write_text(term, encoding="utf-8")
    (tmp_path / "private.md").write_text(term, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "shown.md"], cwd=tmp_path, check=True)
    assert [f.split(":")[0] for f in check_banned_words(tmp_path)] == ["shown.md"]
