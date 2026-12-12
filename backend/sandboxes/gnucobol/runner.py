"""Hardened GnuCOBOL HTTP sandbox runner implementing CodeVouch C1 contract."""

from __future__ import annotations

import base64
import binascii
import os
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import FastAPI, HTTPException

from backend.core.contracts import (
    SANDBOX_TIMEOUTS_S,
    SandboxKind,
    SandboxRunRequest,
    SandboxRunResponse,
    SandboxStatus,
)
from backend.sandboxes.clock_pinning import format_cob_current_date, validate_as_of_date

COBOL_EXTENSIONS = {".cbl", ".cob"}
MAX_OUTPUT_BYTES = 2 * 1024 * 1024
MAX_WORKDIR_BYTES = 16 * 1024 * 1024
MAX_WORKDIR_FILES = 256
DEFAULT_TRACE_FILENAME = ".cobol_trace.log"

app = FastAPI(
    title="CodeVouch GnuCOBOL Sandbox Runner",
    version="0.1.0",
)


def _tmp_base_dir() -> Path:
    """Return executable /work when available, then /tmp, or system temp dir."""
    for candidate in (Path("/work"), Path("/tmp")):
        if candidate.is_dir():
            return candidate
    return Path(tempfile.gettempdir())


def _safe_relative_path(raw_path: str) -> PurePosixPath:
    """Validate that a workdir-relative path cannot escape the sandbox directory."""
    if not raw_path or "\\" in raw_path or ":" in raw_path:
        raise HTTPException(status_code=400, detail=f"Invalid relative path: {raw_path!r}")
    posix_path = PurePosixPath(raw_path)
    if posix_path.is_absolute() or any(part in ("", ".", "..") for part in posix_path.parts):
        raise HTTPException(status_code=400, detail=f"Unsafe relative path: {raw_path!r}")
    return posix_path


def _is_dir_writable(path: Path) -> bool:
    """Verify the sandbox working directory base exists and accepts writes."""
    try:
        if not path.is_dir():
            return False
        with tempfile.TemporaryFile(dir=path):
            pass
        return True
    except OSError:
        return False


def _materialize_workdir(workdir: Path, workdir_files: dict[str, str]) -> None:
    """Decode base64 workdir_files into the isolated temporary directory within resource caps."""
    if len(workdir_files) > MAX_WORKDIR_FILES:
        raise HTTPException(
            status_code=413,
            detail=f"Workdir file count {len(workdir_files)} exceeds cap {MAX_WORKDIR_FILES}.",
        )
    resolved_root = workdir.resolve()
    total_bytes = 0
    for raw_path, encoded in workdir_files.items():
        rel_path = _safe_relative_path(raw_path)
        target = (workdir / Path(*rel_path.parts)).resolve()
        if not target.is_relative_to(resolved_root):
            raise HTTPException(status_code=400, detail=f"Path escapes workdir: {raw_path!r}")
        max_b64_len = ((MAX_WORKDIR_BYTES * 4) // 3) + 4
        if len(encoded) > max_b64_len:
            raise HTTPException(
                status_code=413,
                detail=f"Encoded workdir entry for {raw_path!r} exceeds MAX_WORKDIR_BYTES ({MAX_WORKDIR_BYTES}).",
            )
        try:
            content = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid base64 for {raw_path!r}") from exc
        total_bytes += len(content)
        if total_bytes > MAX_WORKDIR_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Decoded workdir payload exceeds MAX_WORKDIR_BYTES ({MAX_WORKDIR_BYTES}).",
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def _effective_timeout_s(req: SandboxRunRequest) -> int:
    """Enforce C1 per-kind timeout caps (compile=60s, run=15s, mutate=120s)."""
    kind_cap = SANDBOX_TIMEOUTS_S[req.kind.value]
    if "timeout_s" in req.model_fields_set:
        return min(req.timeout_s, kind_cap)
    return kind_cap


def _collect_include_dirs(workdir: Path) -> list[Path]:
    """Discover explicit -I include directories containing COBOL sources or copybooks."""
    include_dirs: set[Path] = {workdir}
    for path in workdir.rglob("*"):
        if path.is_file() and path.suffix.lower() in (COBOL_EXTENSIONS | {".cpy"}):
            include_dirs.add(path.parent)
    return sorted(include_dirs)


def _resolve_entry_source(workdir: Path, entrypoint: str) -> Path | None:
    """Resolve an entrypoint name to a COBOL source file inside workdir, if present."""
    rel = _safe_relative_path(entrypoint)
    direct = workdir / Path(*rel.parts)
    if direct.is_file() and direct.suffix.lower() in COBOL_EXTENSIONS:
        return direct
    for ext in sorted(COBOL_EXTENSIONS):
        candidate = workdir / Path(*rel.parts[:-1], f"{rel.name}{ext}")
        if candidate.is_file():
            return candidate
    return None


def _resolve_executable(workdir: Path, entrypoint: str) -> Path | None:
    """Resolve an existing non-source executable binary inside workdir."""
    rel = _safe_relative_path(entrypoint)
    direct = workdir / Path(*rel.parts)
    if direct.is_file() and direct.suffix.lower() not in COBOL_EXTENSIONS:
        return direct
    stem_bin = workdir / Path(*rel.parts[:-1], rel.stem)
    if stem_bin.is_file() and stem_bin.suffix.lower() not in COBOL_EXTENSIONS:
        return stem_bin
    return None


def _binary_output_path(workdir: Path, entrypoint: str) -> Path:
    """Compute the compiled executable path for a given entrypoint."""
    rel = _safe_relative_path(entrypoint)
    return workdir / Path(*rel.parts[:-1], rel.stem)


def _build_compile_command(
    workdir: Path,
    entry_src: Path,
    binary_path: Path,
    extra_args: list[str],
) -> list[str]:
    """Construct the direct cobc compilation command with -I paths and -ftrace."""
    extra_sources: list[Path] = []
    extra_flags: list[str] = []
    for arg in extra_args:
        if arg.lower().endswith(tuple(COBOL_EXTENSIONS)):
            candidate = workdir / Path(*_safe_relative_path(arg).parts)
            if candidate != entry_src and candidate not in extra_sources:
                extra_sources.append(candidate)
        else:
            extra_flags.append(arg)

    if not extra_sources:
        for path in sorted(workdir.rglob("*")):
            if path.is_file() and path.suffix.lower() in COBOL_EXTENSIONS and path != entry_src:
                extra_sources.append(path)

    mode_flag = "-m" if "-m" in extra_flags else "-x"
    extra_flags = [flag for flag in extra_flags if flag not in ("-x", "-m")]

    cmd = ["cobc", mode_flag, "-ftraceall"]
    for inc_dir in _collect_include_dirs(workdir):
        cmd.extend(["-I", str(inc_dir)])

    cmd.extend(extra_flags)
    cmd.extend(["-o", str(binary_path), str(entry_src)])
    cmd.extend(str(src) for src in extra_sources)
    return cmd


def _build_runtime_env(req_env: dict[str, str], trace_file: Path | None) -> dict[str, str]:
    """Build subprocess environment with AS_OF_DATE clock pinning and trace settings."""
    env = os.environ.copy()
    env.update(req_env)

    raw_as_of = req_env.get("AS_OF_DATE")
    if raw_as_of is not None and raw_as_of.strip():
        try:
            valid_as_of = validate_as_of_date(raw_as_of)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        env["AS_OF_DATE"] = valid_as_of
        if "COB_CURRENT_DATE" not in req_env:
            env["COB_CURRENT_DATE"] = format_cob_current_date(valid_as_of)

    if trace_file is not None:
        env.setdefault("COB_SET_TRACE", "1")
        env.setdefault("COB_TRACE_FILE", str(trace_file))
    return env


def _classify_exit(exit_code: int, phase: str) -> SandboxStatus:
    """Map subprocess exit codes to C1 SandboxStatus."""
    if exit_code == 0:
        return SandboxStatus.OK
    sigkill = getattr(signal, "SIGKILL", None)
    if exit_code == 137 or (sigkill is not None and exit_code == -sigkill):
        return SandboxStatus.OOM
    if phase == "compile":
        return SandboxStatus.COMPILE_ERROR
    return SandboxStatus.RUNTIME_ERROR


def _run_subprocess(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout_s: int,
    phase: str,
) -> tuple[SandboxStatus, int, bytes, bytes]:
    """Execute a subprocess with timeout handling and capture stdout/stderr bytes."""
    try:
        completed = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
        return (
            _classify_exit(completed.returncode, phase),
            completed.returncode,
            completed.stdout or b"",
            completed.stderr or b"",
        )
    except subprocess.TimeoutExpired as exc:
        stdout_bytes = exc.stdout if isinstance(exc.stdout, bytes) else (exc.stdout or "").encode("utf-8")
        stderr_bytes = exc.stderr if isinstance(exc.stderr, bytes) else (exc.stderr or "").encode("utf-8")
        return SandboxStatus.TIMEOUT, -1, stdout_bytes, stderr_bytes
    except OSError as exc:
        err_status = SandboxStatus.COMPILE_ERROR if phase == "compile" else SandboxStatus.RUNTIME_ERROR
        return err_status, 127, b"", str(exc).encode("utf-8")


def _encode_bounded(data: bytes) -> tuple[str, bool]:
    """Base64-encode bytes, enforcing MAX_OUTPUT_BYTES and reporting truncation."""
    truncated = len(data) > MAX_OUTPUT_BYTES
    bounded = data[:MAX_OUTPUT_BYTES] if truncated else data
    return base64.b64encode(bounded).decode("ascii"), truncated


def _collect_outputs(
    workdir: Path,
    collect_keys: list[str],
    stdout_bytes: bytes,
    stderr_bytes: bytes,
    trace_file: Path | None,
) -> tuple[dict[str, str], bool]:
    """Collect requested streams and workdir artifacts as base64 strings."""
    outputs: dict[str, str] = {}
    any_truncated = False
    resolved_root = workdir.resolve()

    for key in collect_keys:
        raw: bytes | None = None
        if key == "stdout":
            raw = stdout_bytes
        elif key == "stderr":
            raw = stderr_bytes
        elif key == "trace":
            raw = trace_file.read_bytes() if trace_file and trace_file.is_file() else b""
        else:
            rel = _safe_relative_path(key)
            candidate = (workdir / Path(*rel.parts)).resolve()
            if candidate.is_relative_to(resolved_root) and candidate.is_file():
                raw = candidate.read_bytes()

        if raw is not None:
            encoded, was_truncated = _encode_bounded(raw)
            outputs[key] = encoded
            any_truncated = any_truncated or was_truncated

    return outputs, any_truncated


@app.get("/health")
async def get_health() -> dict[str, Any]:
    """Report sandbox runner readiness and GnuCOBOL compiler availability."""
    cobc_ok = shutil.which("cobc") is not None
    tmp_base = _tmp_base_dir()
    writable = _is_dir_writable(tmp_base)
    return {
        "status": "ok" if (cobc_ok and writable) else "degraded",
        "service": "sandbox-cobol",
        "cobc_available": cobc_ok,
        "workdir": str(tmp_base),
        "workdir_writable": writable,
    }


@app.post("/run", response_model=SandboxRunResponse)
async def post_run(req: SandboxRunRequest) -> SandboxRunResponse:
    """Compile and/or execute COBOL artifacts inside an isolated /tmp directory."""
    if req.kind == SandboxKind.MUTATE:
        raise HTTPException(
            status_code=400,
            detail="SandboxKind.MUTATE is only supported by sandbox-java.",
        )
    start = time.monotonic()
    timeout_s = _effective_timeout_s(req)

    with tempfile.TemporaryDirectory(prefix="cv_gnucobol_", dir=_tmp_base_dir()) as tmp_dir:
        workdir = Path(tmp_dir)
        _materialize_workdir(workdir, req.workdir_files)

        trace_file = workdir / DEFAULT_TRACE_FILENAME if "trace" in req.collect else None
        base_env = _build_runtime_env(req.env, trace_file=None)
        run_env = _build_runtime_env(req.env, trace_file=trace_file) if req.kind == SandboxKind.RUN else base_env
        stdout_bytes = b""
        stderr_bytes = b""
        status = SandboxStatus.OK
        exit_code = 0

        entry_src = _resolve_entry_source(workdir, req.entrypoint)
        binary_path = _binary_output_path(workdir, req.entrypoint)

        if req.kind == SandboxKind.COMPILE:
            if entry_src is None:
                status = SandboxStatus.COMPILE_ERROR
                exit_code = 1
                stderr_bytes = f"COBOL entrypoint not found: {req.entrypoint}".encode("utf-8")
            else:
                compile_cmd = _build_compile_command(workdir, entry_src, binary_path, req.args)
                status, exit_code, stdout_bytes, stderr_bytes = _run_subprocess(
                    compile_cmd,
                    cwd=workdir,
                    env=base_env,
                    timeout_s=timeout_s,
                    phase="compile",
                )
        else:
            executable = _resolve_executable(workdir, req.entrypoint)
            if executable is None:
                if entry_src is None:
                    status = SandboxStatus.RUNTIME_ERROR
                    exit_code = 1
                    stderr_bytes = f"Entrypoint not found: {req.entrypoint}".encode("utf-8")
                else:
                    compile_cmd = _build_compile_command(workdir, entry_src, binary_path, [])
                    c_status, c_exit, c_out, c_err = _run_subprocess(
                        compile_cmd,
                        cwd=workdir,
                        env=base_env,
                        timeout_s=SANDBOX_TIMEOUTS_S[SandboxKind.COMPILE.value],
                        phase="compile",
                    )
                    stdout_bytes += c_out
                    stderr_bytes += c_err
                    if c_status != SandboxStatus.OK:
                        status = c_status
                        exit_code = c_exit
                    else:
                        executable = binary_path

            if status == SandboxStatus.OK and executable is not None:
                os.chmod(executable, 0o755)
                run_status, exit_code, r_out, r_err = _run_subprocess(
                    [str(executable), *req.args],
                    cwd=workdir,
                    env=run_env,
                    timeout_s=timeout_s,
                    phase="run",
                )
                status = run_status
                stdout_bytes += r_out
                stderr_bytes += r_err

        outputs, truncated = _collect_outputs(
            workdir=workdir,
            collect_keys=req.collect,
            stdout_bytes=stdout_bytes,
            stderr_bytes=stderr_bytes,
            trace_file=trace_file,
        )

    duration_ms = max(0, int((time.monotonic() - start) * 1000))
    return SandboxRunResponse(
        job_id=req.job_id,
        status=status,
        exit_code=exit_code,
        duration_ms=duration_ms,
        outputs=outputs,
        truncated=truncated,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=9001)
