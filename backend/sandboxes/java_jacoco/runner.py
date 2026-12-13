"""Hardened Java + JaCoCo + PITest HTTP sandbox runner implementing CodeVouch C1 contract."""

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
from backend.sandboxes.clock_pinning import validate_as_of_date

MAX_OUTPUT_BYTES = 2 * 1024 * 1024
MAX_WORKDIR_BYTES = 16 * 1024 * 1024
MAX_WORKDIR_FILES = 256
DEFAULT_JUNIT_JAR = Path(os.getenv("JUNIT_CONSOLE_JAR", "/opt/sandbox-jars/junit/junit-platform-console-standalone-1.11.4.jar"))
DEFAULT_JACOCO_AGENT_JAR = Path(os.getenv("JACOCO_AGENT_JAR", "/opt/sandbox-jars/jacoco/org.jacoco.agent-0.8.12-runtime.jar"))
DEFAULT_JACOCO_CLI_JAR = Path(os.getenv("JACOCO_CLI_JAR", "/opt/sandbox-jars/jacoco/org.jacoco.cli-0.8.12-nodeps.jar"))
DEFAULT_PIT_JARS_DIR = Path(os.getenv("PIT_JARS_DIR", "/opt/sandbox-jars/pit"))
# Set on a public host, where visitors' Java runs and no internal Docker network keeps it offline.
JAVA_POLICY = os.getenv("SANDBOX_JAVA_POLICY", "").strip()

app = FastAPI(
    title="CodeVouch Java + JaCoCo Sandbox Runner",
    version="0.1.0",
)


def _tmp_base_dir() -> Path:
    """Return /tmp on POSIX systems, falling back to system temp dir elsewhere."""
    posix_tmp = Path("/tmp")
    return posix_tmp if posix_tmp.is_dir() else Path(tempfile.gettempdir())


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


def _build_runtime_env(req_env: dict[str, str]) -> dict[str, str]:
    """Merge request environment variables (including validated AS_OF_DATE) into subprocess env."""
    env = os.environ.copy()
    env.update(req_env)
    raw_as_of = req_env.get("AS_OF_DATE")
    if raw_as_of is not None and raw_as_of.strip():
        try:
            env["AS_OF_DATE"] = validate_as_of_date(raw_as_of)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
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


def _discover_classpath(workdir: Path, classes_dir: Path, include_pit: bool = False) -> str:
    """Build an offline Java classpath from workdir classes/jars and baked sandbox jars."""
    entries: list[str] = []
    if classes_dir.is_dir():
        entries.append(str(classes_dir))
    entries.append(str(workdir))
    for jar in sorted(workdir.rglob("*.jar")):
        entries.append(str(jar))
    if DEFAULT_JUNIT_JAR.is_file():
        entries.append(str(DEFAULT_JUNIT_JAR))
    if include_pit and DEFAULT_PIT_JARS_DIR.is_dir():
        for jar in sorted(DEFAULT_PIT_JARS_DIR.glob("*.jar")):
            entries.append(str(jar))
    return os.pathsep.join(entries)


def _compile_java(
    workdir: Path,
    classes_dir: Path,
    extra_args: list[str],
    env: dict[str, str],
    timeout_s: int,
) -> tuple[SandboxStatus, int, bytes, bytes]:
    """Compile .java sources in workdir offline using javac."""
    java_files = sorted(workdir.rglob("*.java"))
    if not java_files:
        return SandboxStatus.COMPILE_ERROR, 1, b"", b"No .java files found in workdir."

    classes_dir.mkdir(parents=True, exist_ok=True)
    cp = _discover_classpath(workdir, classes_dir)
    cmd = ["javac", "-encoding", "UTF-8", "-d", str(classes_dir), "-cp", cp]
    cmd.extend(extra_args)
    cmd.extend(str(jf) for jf in java_files)
    return _run_subprocess(cmd, cwd=workdir, env=env, timeout_s=timeout_s, phase="compile")


def _java_sysprops(req_env: dict[str, str]) -> list[str]:
    """Pass AS_OF_DATE as a JVM system property alongside env var for Clock helpers."""
    props = ["-Xmx256m"]
    as_of_date = req_env.get("AS_OF_DATE", "").strip()
    if as_of_date:
        props.append(f"-DAS_OF_DATE={as_of_date}")
    return props


def _execute_java(
    req: SandboxRunRequest,
    workdir: Path,
    classes_dir: Path,
    env: dict[str, str],
    timeout_s: int,
) -> tuple[SandboxStatus, int, bytes, bytes]:
    """Run compiled Java entrypoint or JUnit Console offline with optional JaCoCo coverage."""
    cp = _discover_classpath(workdir, classes_dir)
    want_jacoco = any(k in req.collect for k in ("jacoco.exec", "jacoco.xml", "coverage"))
    jacoco_exec = workdir / "jacoco.exec"

    cmd = ["java", *_java_sysprops(env)]
    if JAVA_POLICY:
        # "==" replaces the JVM's default policy instead of adding to it.
        cmd += ["-Djava.security.manager", f"-Djava.security.policy=={JAVA_POLICY}", f"-Dcodevouch.workdir={workdir}"]
    if want_jacoco and DEFAULT_JACOCO_AGENT_JAR.is_file():
        cmd.append(f"-javaagent:{DEFAULT_JACOCO_AGENT_JAR}=destfile={jacoco_exec}")
    cmd.extend(["-cp", cp])

    if req.entrypoint in ("junit", "org.junit.platform.console.ConsoleLauncher"):
        cmd.append("org.junit.platform.console.ConsoleLauncher")
        if req.args:
            cmd.extend(req.args)
        else:
            cmd.extend(["execute", "--scan-classpath", str(classes_dir)])
    else:
        cmd.append(req.entrypoint)
        cmd.extend(req.args)

    status, exit_code, out, err = _run_subprocess(
        cmd,
        cwd=workdir,
        env=env,
        timeout_s=timeout_s,
        phase="run",
    )

    if status == SandboxStatus.OK and "jacoco.xml" in req.collect and jacoco_exec.is_file() and DEFAULT_JACOCO_CLI_JAR.is_file():
        report_cmd = [
            "java",
            "-Xmx128m",
            "-jar",
            str(DEFAULT_JACOCO_CLI_JAR),
            "report",
            str(jacoco_exec),
            "--classfiles",
            str(classes_dir if classes_dir.is_dir() else workdir),
            "--sourcefiles",
            str(workdir),
            "--xml",
            str(workdir / "jacoco.xml"),
        ]
        _, _, r_out, r_err = _run_subprocess(
            report_cmd,
            cwd=workdir,
            env=env,
            timeout_s=timeout_s,
            phase="run",
        )
        out += r_out
        err += r_err

    return status, exit_code, out, err


def _execute_pit(
    req: SandboxRunRequest,
    workdir: Path,
    classes_dir: Path,
    env: dict[str, str],
    timeout_s: int,
) -> tuple[SandboxStatus, int, bytes, bytes]:
    """Run offline PITest mutation testing via MutationCoverageReport."""
    cp = _discover_classpath(workdir, classes_dir, include_pit=True)
    report_dir = workdir / "pit-report"
    report_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "java",
        "-Xmx192m",
        *_java_sysprops(env)[1:],
        "-cp",
        cp,
        "org.pitest.mutationtest.commandline.MutationCoverageReport",
    ]

    args = list(req.args)
    if "--reportDir" not in args:
        args.extend(["--reportDir", str(report_dir)])
    if "--sourceDirs" not in args:
        args.extend(["--sourceDirs", str(workdir)])
    if "--targetClasses" not in args:
        target_classes = f"{req.entrypoint}*" if req.entrypoint else "com.codevouch.gen.*"
        args.extend(["--targetClasses", target_classes])
    if "--targetTests" not in args:
        args.extend(["--targetTests", "*Test*"])
    if "--outputFormats" not in args:
        args.extend(["--outputFormats", "XML,HTML"])
    if "--timestampedReports" not in args:
        args.extend(["--timestampedReports", "false"])
    if "--threads" not in args:
        args.extend(["--threads", "1"])
    if "--jvmArgs" not in args:
        args.extend(["--jvmArgs", "-Xmx192m"])

    cmd.extend(args)
    return _run_subprocess(cmd, cwd=workdir, env=env, timeout_s=timeout_s, phase="mutate")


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
) -> tuple[dict[str, str], bool]:
    """Collect requested streams and workdir files as base64 strings."""
    outputs: dict[str, str] = {}
    any_truncated = False
    resolved_root = workdir.resolve()

    for key in collect_keys:
        raw: bytes | None = None
        if key == "stdout":
            raw = stdout_bytes
        elif key == "stderr":
            raw = stderr_bytes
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
    """Report sandbox runner readiness and baked Java/JUnit/JaCoCo/PIT tools."""
    javac_ok = shutil.which("javac") is not None
    java_ok = shutil.which("java") is not None
    tmp_base = _tmp_base_dir()
    writable = _is_dir_writable(tmp_base)
    return {
        "status": "ok" if (javac_ok and java_ok and writable) else "degraded",
        "service": "sandbox-java",
        "javac_available": javac_ok,
        "java_available": java_ok,
        "workdir": str(tmp_base),
        "workdir_writable": writable,
        "junit_jar_present": DEFAULT_JUNIT_JAR.is_file(),
        "jacoco_agent_present": DEFAULT_JACOCO_AGENT_JAR.is_file(),
        "pit_jars_present": DEFAULT_PIT_JARS_DIR.is_dir() and any(DEFAULT_PIT_JARS_DIR.glob("pitest-command-line-*.jar")),
    }


@app.post("/run", response_model=SandboxRunResponse)
async def post_run(req: SandboxRunRequest) -> SandboxRunResponse:
    """Compile, run, or mutate Java artifacts inside an isolated /tmp directory."""
    start = time.monotonic()
    timeout_s = _effective_timeout_s(req)

    with tempfile.TemporaryDirectory(prefix="cv_java_", dir=_tmp_base_dir()) as tmp_dir:
        workdir = Path(tmp_dir)
        _materialize_workdir(workdir, req.workdir_files)

        classes_dir = workdir / "classes"
        env = _build_runtime_env(req.env)
        stdout_bytes = b""
        stderr_bytes = b""
        status = SandboxStatus.OK
        exit_code = 0

        if req.kind == SandboxKind.COMPILE:
            status, exit_code, stdout_bytes, stderr_bytes = _compile_java(
                workdir=workdir,
                classes_dir=classes_dir,
                extra_args=req.args,
                env=env,
                timeout_s=timeout_s,
            )
        else:
            has_java = any(workdir.rglob("*.java"))
            has_class = any(workdir.rglob("*.class"))
            if has_java and not has_class:
                c_status, c_exit, c_out, c_err = _compile_java(
                    workdir=workdir,
                    classes_dir=classes_dir,
                    extra_args=[],
                    env=env,
                    timeout_s=SANDBOX_TIMEOUTS_S[SandboxKind.COMPILE.value],
                )
                stdout_bytes += c_out
                stderr_bytes += c_err
                if c_status != SandboxStatus.OK:
                    status = c_status
                    exit_code = c_exit

            if status == SandboxStatus.OK:
                if req.kind == SandboxKind.RUN:
                    status, exit_code, r_out, r_err = _execute_java(
                        req=req,
                        workdir=workdir,
                        classes_dir=classes_dir,
                        env=env,
                        timeout_s=timeout_s,
                    )
                else:
                    status, exit_code, r_out, r_err = _execute_pit(
                        req=req,
                        workdir=workdir,
                        classes_dir=classes_dir,
                        env=env,
                        timeout_s=timeout_s,
                    )
                stdout_bytes += r_out
                stderr_bytes += r_err

        outputs, truncated = _collect_outputs(
            workdir=workdir,
            collect_keys=req.collect,
            stdout_bytes=stdout_bytes,
            stderr_bytes=stderr_bytes,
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

    uvicorn.run(app, host="0.0.0.0", port=9002)
