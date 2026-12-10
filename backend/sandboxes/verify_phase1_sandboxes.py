"""Phase 1 static & contract verification for GnuCOBOL and Java JaCoCo sandboxes."""

from __future__ import annotations

import ast
import base64
import importlib.util
from pathlib import Path
from unittest.mock import patch

from backend.core.contracts import (
    SANDBOX_TIMEOUT_COMPILE_S,
    SANDBOX_TIMEOUT_MUTATE_S,
    SANDBOX_TIMEOUT_RUN_S,
    SANDBOX_TIMEOUTS_S,
    SandboxKind,
    SandboxRunRequest,
)
from backend.sandboxes.gnucobol.valengn_driver import (
    SAMPLES_REL_INCLUDE,
    build_valengn_compile_request,
    build_valengn_run_request,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
GNUCOBOL_RUNNER = REPO_ROOT / "backend" / "sandboxes" / "gnucobol" / "runner.py"
JAVA_RUNNER = REPO_ROOT / "backend" / "sandboxes" / "java_jacoco" / "runner.py"


def _verify_runner_ast(path: Path, expected_port: int) -> None:
    """Parse and compile runner source to verify syntax, C1 imports, and endpoints."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    compile(tree, str(path), "exec")

    imported_from_contracts: set[str] = set()
    defined_funcs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "backend.core.contracts":
            imported_from_contracts.update(alias.name for alias in node.names)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defined_funcs.add(node.name)

    required_imports = {
        "SANDBOX_TIMEOUTS_S",
        "SandboxKind",
        "SandboxRunRequest",
        "SandboxRunResponse",
        "SandboxStatus",
    }
    missing = required_imports - imported_from_contracts
    assert not missing, f"{path} missing C1 imports from backend.core.contracts: {sorted(missing)}"
    assert "get_health" in defined_funcs, f"{path} missing /health handler"
    assert "post_run" in defined_funcs, f"{path} missing /run handler"
    assert "_effective_timeout_s" in defined_funcs, f"{path} missing _effective_timeout_s helper"
    timeout_fn_node = next(
        n for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef) and n.name == "_effective_timeout_s"
    )
    timeout_names = {n.id for n in ast.walk(timeout_fn_node) if isinstance(n, ast.Name)}
    assert "SANDBOX_TIMEOUTS_S" in timeout_names, f"{path} _effective_timeout_s must use SANDBOX_TIMEOUTS_S"
    assert f"port={expected_port}" in source, f"{path} does not configure port {expected_port}"

    if path == GNUCOBOL_RUNNER:
        assert '"-ftrace"' in source, "gnucobol runner must pass -ftrace"
        assert '"-I"' in source, "gnucobol runner must pass explicit -I include flags"
        assert '"make"' not in source.lower(), "gnucobol runner must never invoke make"


def _verify_c1_timeouts() -> None:
    """Verify C1 timeout caps (compile=60s, run=15s, mutate=120s) and runner enforcement."""
    assert SANDBOX_TIMEOUT_COMPILE_S == 60
    assert SANDBOX_TIMEOUT_RUN_S == 15
    assert SANDBOX_TIMEOUT_MUTATE_S == 120
    assert SANDBOX_TIMEOUTS_S == {"compile": 60, "run": 15, "mutate": 120}

    for kind, expected_cap in (
        (SandboxKind.COMPILE, 60),
        (SandboxKind.RUN, 15),
        (SandboxKind.MUTATE, 120),
    ):
        req_default = SandboxRunRequest(job_id="t-def", kind=kind, entrypoint="INTCALC")
        assert SANDBOX_TIMEOUTS_S[req_default.kind.value] == expected_cap

    if importlib.util.find_spec("fastapi") is not None:
        from backend.sandboxes.gnucobol.runner import _effective_timeout_s as cobol_timeout
        from backend.sandboxes.java_jacoco.runner import _effective_timeout_s as java_timeout

        for fn in (cobol_timeout, java_timeout):
            assert fn(SandboxRunRequest(job_id="c", kind=SandboxKind.COMPILE, entrypoint="X")) == 60
            assert fn(SandboxRunRequest(job_id="r", kind=SandboxKind.RUN, entrypoint="X")) == 15
            assert fn(SandboxRunRequest(job_id="m", kind=SandboxKind.MUTATE, entrypoint="X")) == 120
            assert fn(SandboxRunRequest(job_id="r2", kind=SandboxKind.RUN, entrypoint="X", timeout_s=90)) == 15
            assert fn(SandboxRunRequest(job_id="c2", kind=SandboxKind.COMPILE, entrypoint="X", timeout_s=120)) == 60


def _verify_valengn_driver_clock_determinism() -> None:
    """Verify VALENGN driver produces identical AS_OF_DATE payloads across system clocks."""
    case_payload = {
        "case_id": "VALENGN-0001",
        "module": "VALENGN",
        "split": "repair",
        "as_of_date": "20260329",
        "origin": "manual",
        "inputs": {
            "function_code": "VDAT",
            "input_data": "20260228",
        },
    }

    with patch("time.time", return_value=1700000000.0), patch.dict("os.environ", {"TZ": "UTC"}, clear=False):
        run_a = build_valengn_run_request(case_payload)
        compile_a = build_valengn_compile_request(case_payload)

    with patch("time.time", return_value=1893456000.0), patch.dict("os.environ", {"TZ": "Asia/Kolkata"}, clear=False):
        run_b = build_valengn_run_request(case_payload)
        compile_b = build_valengn_compile_request(case_payload)

    assert run_a.model_dump() == run_b.model_dump(), "Run payload varied with system clock"
    assert compile_a.model_dump() == compile_b.model_dump(), "Compile payload varied with system clock"
    assert run_a.env["AS_OF_DATE"] == "20260329"
    assert compile_a.env["AS_OF_DATE"] == "20260329"
    assert compile_a.timeout_s == 60
    assert run_a.timeout_s == 15
    assert "-I" in compile_a.args and SAMPLES_REL_INCLUDE in compile_a.args
    assert "Makefile" not in compile_a.workdir_files
    assert f"{SAMPLES_REL_INCLUDE}/VALENGN.cbl" in run_a.workdir_files
    assert f"{SAMPLES_REL_INCLUDE}/ERRCODES.cpy" in run_a.workdir_files

    decoded_input = base64.b64decode(run_a.workdir_files["valengn_input.txt"]).decode("utf-8").rstrip("\n")
    assert len(decoded_input) == 84
    assert decoded_input[:4] == "VDAT"
    assert decoded_input[4:].startswith("20260228")


def main() -> int:
    """Run all Phase 1 sandbox static and determinism checks."""
    _verify_runner_ast(GNUCOBOL_RUNNER, expected_port=9001)
    print(f"PASS: AST/syntax check -> {GNUCOBOL_RUNNER.relative_to(REPO_ROOT)}")

    _verify_runner_ast(JAVA_RUNNER, expected_port=9002)
    print(f"PASS: AST/syntax check -> {JAVA_RUNNER.relative_to(REPO_ROOT)}")

    _verify_c1_timeouts()
    print("PASS: C1 timeout caps verified (compile=60s, run=15s, mutate=120s)")

    _verify_valengn_driver_clock_determinism()
    print("PASS: VALENGN driver AS_OF_DATE determinism and -I include paths verified")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
