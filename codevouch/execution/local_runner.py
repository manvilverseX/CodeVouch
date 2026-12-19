"""Runner discovery & sandbox delegation (host source execution is intentionally disabled)."""

from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

from codevouch.execution.docker_runner import (
    SUPPORTED_LANGUAGES,
    check_docker_sandbox_status,
    execute_pair_in_sandbox,
)


def detect_local_runners() -> dict[str, str | None]:
    """Report tool paths found on PATH (for doctor diagnostics only; never executes user code on host)."""
    return {
        "cobc": shutil.which("cobc"),
        "javac": shutil.which("javac"),
        "java": shutil.which("java"),
        "docker": shutil.which("docker"),
        "git": shutil.which("git"),
    }


def execute_pair_locally(
    *,
    original_language: str,
    original_source: Path,
    translated_language: str,
    translated_source: Path,
    cases: list[dict[str, Any]],
    copybooks: list[Path] | None = None,
    compile_timeout_s: int = 60,
    run_timeout_s: int = 15,
) -> list[dict[str, Any]]:
    """Delegate strictly to the hardened Docker sandbox runner (never runs source code on host)."""
    return execute_pair_in_sandbox(
        original_language=original_language,
        original_source=original_source,
        translated_language=translated_language,
        translated_source=translated_source,
        cases=cases,
        copybooks=copybooks,
        compile_timeout_s=compile_timeout_s,
        run_timeout_s=run_timeout_s,
    )


__all__ = [
    "SUPPORTED_LANGUAGES",
    "check_docker_sandbox_status",
    "detect_local_runners",
    "execute_pair_in_sandbox",
    "execute_pair_locally",
]
