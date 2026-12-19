"""Hardened ephemeral Docker sandbox runner for custom COBOL and Java batch programs.

Every compile and execute step runs inside a locked-down container:
  --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges
  --memory 512m --memory-swap 512m --pids-limit 128 --cpus 1 --user 999:999
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m
  --tmpfs /work:rw,exec,nosuid,nodev,size=128m
  -v <isolated_staging_dir>:/in:ro

Never falls back to executing arbitrary source programs on the host.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
from uuid import uuid4

from codevouch.config import MAX_SOURCE_BYTES, check_file_size
from codevouch.exceptions import ExecutionError, TimeoutExecutionError, UnsupportedProgramError

SUPPORTED_LANGUAGES = frozenset({"cobol", "java"})
DEFAULT_COBOL_IMAGE = os.getenv("CODEVOUCH_COBOL_IMAGE", "codevouch-sandbox-cobol:latest")
DEFAULT_JAVA_IMAGE = os.getenv("CODEVOUCH_JAVA_IMAGE", "codevouch-sandbox-java:latest")
DEFAULT_SANDBOX_USER = os.getenv("CODEVOUCH_SANDBOX_USER", "999:999")
MAX_OUTPUT_BYTES = 1_000_000

_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_CLASS_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Fixed read-only driver executed inside the isolated container (never interpolates user input into shell).
_CONTAINER_DRIVER = r"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

cfg = json.loads(Path("/in/job.json").read_text(encoding="utf-8"))
lang = cfg["language"]
src_name = cfg["source_name"]
compile_timeout = int(cfg["compile_timeout_s"])
run_timeout = int(cfg["run_timeout_s"])
max_out = int(cfg["max_output_bytes"])
work = Path("/work")
in_dir = Path("/in")

def emit(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    sys.stdout.flush()

def clip_diag(s):
    if len(s) > max_out:
        return s[:max_out] + "\n...[diagnostic truncated]"
    return s

def check_output_size(s, limit):
    return len(s.encode("utf-8")) <= limit

shutil.copy2(in_dir / src_name, work / src_name)
for cb in cfg.get("copybooks", []):
    shutil.copy2(in_dir / cb, work / cb)

if lang == "cobol":
    exe = work / "prog"
    copy_flags = ["-I", str(work)]
    proc = subprocess.run(
        ["cobc", "-x", "-free", *copy_flags, "-o", str(exe), str(work / src_name)],
        cwd=work, capture_output=True, text=True, timeout=compile_timeout, check=False,
    )
    if proc.returncode != 0:
        proc = subprocess.run(
            ["cobc", "-x", *copy_flags, "-o", str(exe), str(work / src_name)],
            cwd=work, capture_output=True, text=True, timeout=compile_timeout, check=False,
        )
    if proc.returncode != 0:
        emit({"ok": False, "phase": "compile", "error": clip_diag((proc.stderr or proc.stdout).strip())})
        sys.exit(0)
    cmd_base = [str(exe)]
elif lang == "java":
    class_name = cfg["class_name"]
    proc = subprocess.run(
        ["javac", "-d", str(work), str(work / src_name)],
        cwd=work, capture_output=True, text=True, timeout=compile_timeout, check=False,
    )
    if proc.returncode != 0:
        emit({"ok": False, "phase": "compile", "error": clip_diag((proc.stderr or proc.stdout).strip())})
        sys.exit(0)
    cmd_base = ["java", "-Xmx256m", "-cp", str(work), class_name]
else:
    emit({"ok": False, "phase": "unsupported", "error": f"Unsupported language: {lang}"})
    sys.exit(0)

results = []
for case in cfg["cases"]:
    cid = str(case["case_id"])
    stdin_text = str(case.get("stdin", ""))
    t0 = time.perf_counter()
    try:
        r = subprocess.run(
            cmd_base, cwd=work, input=stdin_text, capture_output=True, text=True,
            timeout=run_timeout, check=False,
        )
        ms = int((time.perf_counter() - t0) * 1000)
        if r.returncode != 0:
            results.append({
                "case_id": cid, "ok": False, "phase": "runtime",
                "error": clip_diag((r.stderr or r.stdout or f"exit {r.returncode}").strip()),
                "stdout": "", "duration_ms": ms,
            })
        elif not check_output_size(r.stdout, max_out):
            results.append({
                "case_id": cid, "ok": False, "phase": "output_too_large",
                "error": f"stdout exceeded {max_out} bytes limit; refusing to truncate and risk a false PASS.",
                "stdout": "", "duration_ms": ms,
            })
        else:
            results.append({
                "case_id": cid, "ok": True, "stdout": r.stdout, "duration_ms": ms,
            })
    except subprocess.TimeoutExpired:
        ms = int((time.perf_counter() - t0) * 1000)
        results.append({
            "case_id": cid, "ok": False, "phase": "timeout",
            "error": f"Case timed out after {run_timeout}s", "stdout": "", "duration_ms": ms,
        })

emit({"ok": True, "results": results})
"""


def _minimal_host_env() -> dict[str, str]:
    """Minimal environment for invoking the `docker` CLI itself (no API keys)."""
    env: dict[str, str] = {}
    for key in ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "HOME", "USERPROFILE", "DOCKER_HOST"):
        val = os.environ.get(key)
        if val is not None:
            env[key] = val
    return env


def check_docker_sandbox_status(
    *,
    cobol_image: str = DEFAULT_COBOL_IMAGE,
    java_image: str = DEFAULT_JAVA_IMAGE,
) -> dict[str, Any]:
    """Check whether Docker daemon and isolated sandbox images are available."""
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return {"docker_available": False, "cobol_image": False, "java_image": False, "reason": "docker not on PATH"}
    try:
        info = subprocess.run(
            [docker_bin, "info"],
            capture_output=True, text=True, timeout=10, env=_minimal_host_env(), check=False,
        )
        if info.returncode != 0:
            return {"docker_available": False, "cobol_image": False, "java_image": False, "reason": "docker daemon unavailable"}
        c_ok = subprocess.run(
            [docker_bin, "image", "inspect", cobol_image],
            capture_output=True, text=True, timeout=10, env=_minimal_host_env(), check=False,
        ).returncode == 0
        j_ok = subprocess.run(
            [docker_bin, "image", "inspect", java_image],
            capture_output=True, text=True, timeout=10, env=_minimal_host_env(), check=False,
        ).returncode == 0
        return {"docker_available": True, "cobol_image": c_ok, "java_image": j_ok, "reason": "ok"}
    except Exception as exc:
        return {"docker_available": False, "cobol_image": False, "java_image": False, "reason": type(exc).__name__}


def _validate_safe_filename(name: str, *, label: str) -> str:
    if not name or name.startswith("-") or not _SAFE_FILENAME_RE.match(name):
        raise ExecutionError(f"Unsafe {label} filename: {name!r}", code="UNSAFE_FILENAME")
    return name


def _run_language_in_container(
    *,
    language: str,
    source_path: Path,
    copybooks: list[Path],
    cases: list[dict[str, Any]],
    image: str,
    compile_timeout_s: int,
    run_timeout_s: int,
) -> list[dict[str, Any]]:
    docker_bin = shutil.which("docker")
    if not docker_bin:
        raise UnsupportedProgramError(
            "Docker is not installed on PATH. Refusing to execute custom source code on the host.",
            code="DOCKER_UNAVAILABLE",
        )

    check_file_size(source_path, max_bytes=MAX_SOURCE_BYTES, label=f"{language} source")
    src_name = _validate_safe_filename(source_path.name, label="source")
    cb_names: list[str] = []
    for cb in copybooks:
        check_file_size(cb, max_bytes=MAX_SOURCE_BYTES, label="copybook")
        cb_names.append(_validate_safe_filename(cb.name, label="copybook"))

    class_name = source_path.stem
    if language == "java" and not _SAFE_CLASS_RE.match(class_name):
        raise ExecutionError(f"Invalid Java public class filename stem: {class_name!r}", code="INVALID_CLASS_NAME")

    # Verify Docker daemon & required sandbox image before spawning.
    img_check = subprocess.run(
        [docker_bin, "image", "inspect", image],
        capture_output=True, text=True, timeout=15, env=_minimal_host_env(), check=False,
    )
    if img_check.returncode != 0:
        raise UnsupportedProgramError(
            f"Sandbox Docker image '{image}' is unavailable (or Docker daemon is stopped). "
            "Build it with `docker compose build sandbox-cobol sandbox-java`. "
            "Refusing to execute source code on the host.",
            code="SANDBOX_IMAGE_MISSING",
        )

    container_name = f"cv-sb-{language}-{uuid4().hex[:12]}"
    # Total wall deadline: compile + all cases + small container overhead.
    total_timeout_s = compile_timeout_s + max(1, len(cases)) * run_timeout_s + 20

    with tempfile.TemporaryDirectory(prefix=f"codevouch_sb_{language}_") as stage:
        stage_dir = Path(stage)
        # Nest payload_dir inside a private 0700 outer dir on POSIX so other host users cannot
        # list/browse staged files, while Docker still mounts payload_dir readable by UID 999.
        # Guard chmod to POSIX only: setting 0o444 on Windows triggers FILE_ATTRIBUTE_READONLY
        # which can cause TemporaryDirectory cleanup PermissionError ([WinError 5]).
        payload_dir = stage_dir / "payload"
        payload_dir.mkdir()
        shutil.copy2(source_path, payload_dir / src_name)
        for cb, cb_name in zip(copybooks, cb_names, strict=True):
            shutil.copy2(cb, payload_dir / cb_name)
        job_payload = {
            "language": language,
            "source_name": src_name,
            "class_name": class_name,
            "copybooks": cb_names,
            "compile_timeout_s": compile_timeout_s,
            "run_timeout_s": run_timeout_s,
            "max_output_bytes": MAX_OUTPUT_BYTES,
            "cases": [
                {"case_id": str(c.get("case_id") or f"case-{i:03d}"), "stdin": str(c.get("stdin", ""))}
                for i, c in enumerate(cases, start=1)
            ],
        }
        (payload_dir / "job.json").write_text(json.dumps(job_payload), encoding="utf-8")
        (payload_dir / "driver.py").write_text(_CONTAINER_DRIVER, encoding="utf-8")
        if os.name == "posix":
            try:
                os.chmod(stage_dir, 0o700)
                os.chmod(payload_dir, 0o755)
            except OSError:
                pass
            for item in payload_dir.iterdir():
                try:
                    os.chmod(item, 0o444)
                except OSError:
                    pass

        mount_spec = f"{payload_dir.resolve()}:/in:ro"
        argv = [
            docker_bin,
            "run",
            "--rm",
            "--name",
            container_name,
            "--network",
            "none",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--memory",
            "512m",
            "--memory-swap",
            "512m",
            "--pids-limit",
            "128",
            "--cpus",
            "1",
            "--user",
            DEFAULT_SANDBOX_USER,
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,nodev,size=64m",
            "--tmpfs",
            "/work:rw,exec,nosuid,nodev,size=128m",
            "-v",
            mount_spec,
            "--entrypoint",
            "python3",
            image,
            "/in/driver.py",
        ]
        try:
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=total_timeout_s,
                env=_minimal_host_env(),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            subprocess.run(
                [docker_bin, "rm", "-f", container_name],
                capture_output=True, timeout=10, env=_minimal_host_env(), check=False,
            )
            raise TimeoutExecutionError(
                f"Isolated {language} sandbox container timed out after {total_timeout_s}s.",
                code="TIMEOUT",
            ) from exc
        except OSError as exc:
            raise ExecutionError(
                f"Failed to start Docker sandbox container for {language}: {exc}",
                code="EXECUTION_ERROR",
            ) from exc

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:1200]
        raise ExecutionError(
            f"Isolated {language} sandbox container failed (exit {proc.returncode}): {detail}",
            code="EXECUTION_ERROR",
        )

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ExecutionError(
            f"Malformed JSON response from isolated {language} sandbox: {proc.stdout[:400]}",
            code="EXECUTION_ERROR",
        ) from exc

    if not payload.get("ok"):
        phase = payload.get("phase", "runtime")
        err_msg = str(payload.get("error", "Unknown sandbox error"))
        if phase == "compile":
            raise ExecutionError(f"{language.upper()} compilation failed in sandbox: {err_msg}", code="COMPILATION_ERROR")
        if phase == "unsupported":
            raise UnsupportedProgramError(err_msg, code="UNSUPPORTED_LANGUAGE")
        raise ExecutionError(f"{language.upper()} sandbox execution error: {err_msg}", code="EXECUTION_ERROR")

    return list(payload["results"])


def execute_pair_in_sandbox(
    *,
    original_language: str,
    original_source: Path,
    translated_language: str,
    translated_source: Path,
    cases: list[dict[str, Any]],
    copybooks: list[Path] | None = None,
    compile_timeout_s: int = 60,
    run_timeout_s: int = 15,
    cobol_image: str = DEFAULT_COBOL_IMAGE,
    java_image: str = DEFAULT_JAVA_IMAGE,
) -> list[dict[str, Any]]:
    """Compile and execute original + translated programs in separate hardened Docker containers."""
    orig_lang = original_language.strip().lower()
    trans_lang = translated_language.strip().lower()
    if orig_lang not in SUPPORTED_LANGUAGES or trans_lang not in SUPPORTED_LANGUAGES:
        raise UnsupportedProgramError(
            f"Unsupported sandbox language pair: {original_language} -> {translated_language}. "
            f"Supported: {sorted(SUPPORTED_LANGUAGES)}.",
            code="UNSUPPORTED_LANGUAGE",
        )

    orig_img = cobol_image if orig_lang == "cobol" else java_image
    trans_img = cobol_image if trans_lang == "cobol" else java_image

    orig_results = _run_language_in_container(
        language=orig_lang,
        source_path=original_source,
        copybooks=copybooks if orig_lang == "cobol" else [],
        cases=cases,
        image=orig_img,
        compile_timeout_s=compile_timeout_s,
        run_timeout_s=run_timeout_s,
    )
    trans_results = _run_language_in_container(
        language=trans_lang,
        source_path=translated_source,
        copybooks=copybooks if trans_lang == "cobol" else [],
        cases=cases,
        image=trans_img,
        compile_timeout_s=compile_timeout_s,
        run_timeout_s=run_timeout_s,
    )

    paired: list[dict[str, Any]] = []
    for o, t in zip(orig_results, trans_results, strict=True):
        paired.append(
            {
                "case_id": o["case_id"],
                "expected": o.get("stdout", ""),
                "actual": t.get("stdout", ""),
                "orig_ok": bool(o.get("ok")),
                "orig_phase": o.get("phase"),
                "orig_error": o.get("error"),
                "trans_ok": bool(t.get("ok")),
                "trans_phase": t.get("phase"),
                "trans_error": t.get("error"),
                "duration_ms": int(o.get("duration_ms", 0)) + int(t.get("duration_ms", 0)),
            }
        )
    return paired
