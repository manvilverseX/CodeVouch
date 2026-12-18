"""MODE B: isolated local subprocess runners for supported COBOL and Java batch programs."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Any

from codevouch.exceptions import ExecutionError, TimeoutExecutionError, UnsupportedProgramError

SUPPORTED_LANGUAGES = frozenset({"cobol", "java"})


def detect_local_runners() -> dict[str, str | None]:
    """Return absolute paths of locally installed compilers/runtimes, if any."""
    return {
        "cobc": shutil.which("cobc"),
        "javac": shutil.which("javac"),
        "java": shutil.which("java"),
        "docker": shutil.which("docker"),
        "git": shutil.which("git"),
    }


def _minimal_env() -> dict[str, str]:
    """Build a minimal subprocess environment without forwarding API keys or secrets."""
    env: dict[str, str] = {}
    for key in ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "LC_ALL", "LANG"):
        val = os.environ.get(key)
        if val is not None:
            env[key] = val
    return env


def _run_argv(
    argv: list[str],
    *,
    cwd: Path,
    stdin_text: str | None = None,
    timeout_s: int = 15,
) -> subprocess.CompletedProcess[str]:
    """Execute an explicit argv list with no shell interpolation and strict timeout."""
    try:
        return subprocess.run(
            argv,
            cwd=cwd,
            input=stdin_text,
            text=True,
            capture_output=True,
            env=_minimal_env(),
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutExecutionError(
            f"Execution timed out after {timeout_s}s: {argv[0]}",
            code="TIMEOUT",
        ) from exc
    except OSError as exc:
        raise ExecutionError(f"Failed to execute {argv[0]}: {exc}", code="EXECUTION_ERROR") from exc


def compile_cobol(
    source_path: Path,
    *,
    copybooks: list[Path] | None = None,
    timeout_s: int = 60,
    workdir: Path,
) -> Path:
    """Compile a single batch COBOL program using local GnuCOBOL (`cobc`)."""
    cobc = shutil.which("cobc")
    if not cobc:
        raise UnsupportedProgramError(
            "Local GnuCOBOL compiler ('cobc') is not installed on PATH. "
            "Use --mode offline or run inside the Docker sandbox.",
            code="COBC_MISSING",
        )
    copy_dirs: list[str] = []
    for cb in copybooks or []:
        parent = str(cb.resolve().parent)
        if parent not in copy_dirs:
            copy_dirs.append(parent)
    src_copy = workdir / source_path.name
    shutil.copy2(source_path, src_copy)
    exe_name = "prog.exe" if os.name == "nt" else "prog"
    exe_path = workdir / exe_name
    argv = [cobc, "-x", "-free"]
    for d in copy_dirs:
        argv.extend(["-I", d])
    argv.extend(["-o", str(exe_path), str(src_copy)])
    proc = _run_argv(argv, cwd=workdir, timeout_s=timeout_s)
    if proc.returncode != 0:
        # Retry fixed-format COBOL if free-format fails on column-6/7 layout.
        argv_fixed = [cobc, "-x"]
        for d in copy_dirs:
            argv_fixed.extend(["-I", d])
        argv_fixed.extend(["-o", str(exe_path), str(src_copy)])
        proc = _run_argv(argv_fixed, cwd=workdir, timeout_s=timeout_s)
    if proc.returncode != 0:
        raise ExecutionError(
            f"COBOL compilation failed (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:1200]}",
            code="COMPILATION_ERROR",
        )
    return exe_path


def compile_java(
    source_path: Path,
    *,
    timeout_s: int = 60,
    workdir: Path,
) -> str:
    """Compile a single Java source file into `workdir` and return its class name."""
    javac = shutil.which("javac")
    if not javac:
        raise UnsupportedProgramError(
            "Local Java compiler ('javac') is not installed on PATH. "
            "Use --mode offline or run inside the Docker sandbox.",
            code="JAVAC_MISSING",
        )
    dest = workdir / source_path.name
    shutil.copy2(source_path, dest)
    proc = _run_argv([javac, "-d", str(workdir), str(dest)], cwd=workdir, timeout_s=timeout_s)
    if proc.returncode != 0:
        raise ExecutionError(
            f"Java compilation failed (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:1200]}",
            code="COMPILATION_ERROR",
        )
    return source_path.stem


def run_cobol_case(exe_path: Path, stdin_text: str, *, timeout_s: int = 15) -> tuple[str, int]:
    t0 = time.perf_counter()
    proc = _run_argv([str(exe_path)], cwd=exe_path.parent, stdin_text=stdin_text, timeout_s=timeout_s)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    if proc.returncode != 0:
        raise ExecutionError(
            f"COBOL runtime error (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:800]}",
            code="EXECUTION_ERROR",
        )
    return proc.stdout, elapsed_ms


def run_java_case(workdir: Path, class_name: str, stdin_text: str, *, timeout_s: int = 15) -> tuple[str, int]:
    java = shutil.which("java")
    if not java:
        raise UnsupportedProgramError("Local Java runtime ('java') is not installed on PATH.", code="JAVA_MISSING")
    t0 = time.perf_counter()
    proc = _run_argv([java, "-cp", str(workdir), class_name], cwd=workdir, stdin_text=stdin_text, timeout_s=timeout_s)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    if proc.returncode != 0:
        raise ExecutionError(
            f"Java runtime error (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:800]}",
            code="EXECUTION_ERROR",
        )
    return proc.stdout, elapsed_ms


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
    """Compile and run a supported local COBOL/Java pair across stdin batch fixtures."""
    orig_lang = original_language.strip().lower()
    trans_lang = translated_language.strip().lower()
    if orig_lang not in SUPPORTED_LANGUAGES or trans_lang not in SUPPORTED_LANGUAGES:
        raise UnsupportedProgramError(
            f"Unsupported local execution language pair: {original_language} -> {translated_language}. "
            f"Supported: {sorted(SUPPORTED_LANGUAGES)}.",
            code="UNSUPPORTED_LANGUAGE",
        )

    with tempfile.TemporaryDirectory(prefix="codevouch_orig_") as orig_tmp, tempfile.TemporaryDirectory(
        prefix="codevouch_trans_"
    ) as trans_tmp:
        orig_dir = Path(orig_tmp)
        trans_dir = Path(trans_tmp)

        orig_exec: Path | str
        if orig_lang == "cobol":
            orig_exec = compile_cobol(original_source, copybooks=copybooks, timeout_s=compile_timeout_s, workdir=orig_dir)
        else:
            orig_exec = compile_java(original_source, timeout_s=compile_timeout_s, workdir=orig_dir)

        trans_exec: Path | str
        if trans_lang == "java":
            trans_exec = compile_java(translated_source, timeout_s=compile_timeout_s, workdir=trans_dir)
        else:
            trans_exec = compile_cobol(translated_source, copybooks=copybooks, timeout_s=compile_timeout_s, workdir=trans_dir)

        results: list[dict[str, Any]] = []
        for idx, case in enumerate(cases, start=1):
            cid = str(case.get("case_id") or f"case-{idx:03d}")
            stdin_val = case.get("stdin", "")
            stdin_text = stdin_val if isinstance(stdin_val, str) else str(stdin_val)
            if orig_lang == "cobol":
                exp_out, exp_ms = run_cobol_case(orig_exec, stdin_text, timeout_s=run_timeout_s)  # type: ignore[arg-type]
            else:
                exp_out, exp_ms = run_java_case(orig_dir, str(orig_exec), stdin_text, timeout_s=run_timeout_s)

            if trans_lang == "java":
                act_out, act_ms = run_java_case(trans_dir, str(trans_exec), stdin_text, timeout_s=run_timeout_s)
            else:
                act_out, act_ms = run_cobol_case(trans_exec, stdin_text, timeout_s=run_timeout_s)  # type: ignore[arg-type]

            results.append(
                {
                    "case_id": cid,
                    "expected": exp_out,
                    "actual": act_out,
                    "duration_ms": exp_ms + act_ms,
                }
            )
        return results
