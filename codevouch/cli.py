"""Command-line interface for CodeVouch behavioural verification."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import platform
import sys
from typing import Any

from codevouch.config import load_config
from codevouch.evaluation.capabilities import CAPABILITY_MATRIX, format_capabilities_text
from codevouch.evaluation.replay import replay_benchmark
from codevouch.exceptions import CodeVouchError, ConfigurationError, ExitCode
from codevouch.execution.docker_runner import check_docker_sandbox_status
from codevouch.execution.local_runner import detect_local_runners
from codevouch.models import VerificationResult
from codevouch.reporting.renderers import render_report
from codevouch.verification.engine import ENGINE_VERSION, compare_outputs, verify_from_config


def _emit_error(message: str, *, code: str, exit_code: ExitCode, fmt: str) -> int:
    if fmt == "json":
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": {"code": code, "message": message, "exit_code": int(exit_code)},
                },
                indent=2,
            )
        )
    else:
        print(f"error [{code}]: {message}", file=sys.stderr)
    return int(exit_code)


def _write_or_print(content: str, output_path: Path | None) -> None:
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8", newline="\n")
    else:
        print(content, end="" if content.endswith("\n") else "\n")


def _module_installed(mod_name: str) -> bool:
    try:
        return importlib.util.find_spec(mod_name) is not None
    except (ModuleNotFoundError, ValueError):
        return False


def _cmd_doctor(args: argparse.Namespace) -> int:
    runners = detect_local_runners()
    sb_status = check_docker_sandbox_status()
    info: dict[str, Any] = {
        "ok": True,
        "engine_version": ENGINE_VERSION,
        "python": platform.python_version(),
        "os": platform.platform(),
        "mode_a_offline_ready": _module_installed("pydantic") and _module_installed("yaml"),
        "mode_b_sandbox_ready": bool(sb_status["docker_available"] and sb_status["cobol_image"] and sb_status["java_image"]),
        "sandbox_status": sb_status,
        "docker_available": bool(runners["docker"]),
        "runners": runners,
        "optional_providers": {
            "gemini_sdk": _module_installed("google.genai"),
            "openai_sdk": _module_installed("openai"),
            "anthropic_sdk": _module_installed("anthropic"),
        },
        "notes": [
            "Mode A (offline output comparison) requires no compilers, Docker, or AI API keys.",
            "Mode B (isolated execution) runs custom COBOL/Java strictly inside hardened Docker containers (never on the host).",
            "Mode C (AI generation) is optional and never invoked automatically.",
        ],
    }
    if args.format == "json":
        print(json.dumps(info, indent=2))
    else:
        print(f"CodeVouch Doctor (v{ENGINE_VERSION})")
        print(f"  Python:            {info['python']} ({info['os']})")
        print(f"  Mode A (offline):  {'READY' if info['mode_a_offline_ready'] else 'MISSING DEPS'}")
        print(
            "  Mode B (sandbox):  "
            f"{'READY' if info['mode_b_sandbox_ready'] else 'UNAVAILABLE'} "
            f"(docker={sb_status['docker_available']}, cobol_img={sb_status['cobol_image']}, java_img={sb_status['java_image']})"
        )
        print(
            "  Optional AI SDKs:  "
            f"gemini={info['optional_providers']['gemini_sdk']} "
            f"openai={info['optional_providers']['openai_sdk']} "
            f"anthropic={info['optional_providers']['anthropic_sdk']}"
        )
    return int(ExitCode.SUCCESS)


def _cmd_capabilities(args: argparse.Namespace) -> int:
    if args.format == "json":
        print(json.dumps(CAPABILITY_MATRIX, indent=2))
    else:
        print(format_capabilities_text(), end="")
    return int(ExitCode.SUCCESS)


def _cmd_validate_config(args: argparse.Namespace) -> int:
    cfg, base_dir = load_config(args.config)
    payload = {
        "ok": True,
        "config": str(Path(args.config)),
        "base_dir": str(base_dir),
        "version": cfg.version,
        "mode": cfg.mode,
        "policy": cfg.comparison.name,
    }
    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(f"VALID: {args.config} (mode={cfg.mode}, policy={cfg.comparison.name})")
    return int(ExitCode.SUCCESS)


def _cmd_compare(args: argparse.Namespace) -> int:
    result = compare_outputs(
        args.expected,
        args.actual,
        name=args.name or f"{Path(args.expected).stem}-vs-{Path(args.actual).stem}",
        policy=args.policy,
    )
    rendered = render_report(result, args.format)
    _write_or_print(rendered, args.output)
    return int(result.exit_code)


def _cmd_verify(args: argparse.Namespace) -> int:
    result = verify_from_config(
        args.config,
        mode_override=args.mode,
        policy_override=args.policy,
    )
    rendered = render_report(result, args.format)
    _write_or_print(rendered, args.output)
    return int(result.exit_code)


def _cmd_benchmark(args: argparse.Namespace) -> int:
    if not args.replay:
        raise ConfigurationError(
            "Only --replay is supported in the zero-cost CLI. Live AI runs remain explicit opt-in via eval.run_benchmark --live.",
            code="REPLAY_FLAG_REQUIRED",
        )
    data = replay_benchmark(args.runs_dir)
    if args.format == "json":
        _write_or_print(json.dumps(data, indent=2), args.output)
    else:
        _write_or_print(data["markdown"], args.output)
    return int(ExitCode.SUCCESS)


def _cmd_report(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    if not input_path.is_file():
        raise ConfigurationError(f"Result JSON file not found: {input_path}", code="FILE_NOT_FOUND")
    raw = json.loads(input_path.read_text(encoding="utf-8"))
    result = VerificationResult.model_validate(raw)
    rendered = render_report(result, args.format)
    _write_or_print(rendered, args.output)
    return int(ExitCode.SUCCESS)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codevouch",
        description="Behavioural verification framework for AI-generated legacy software modernisation.",
    )
    parser.add_argument("--version", action="version", version=f"codevouch {ENGINE_VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check local environment readiness for Modes A, B, and C.")
    p_doc.add_argument("--format", choices=["text", "json"], default="text")
    p_doc.set_defaults(func=_cmd_doctor)

    p_cap = sub.add_parser("capabilities", help="Display supported and unsupported language/dialect matrix.")
    p_cap.add_argument("--format", choices=["text", "json"], default="text")
    p_cap.set_defaults(func=_cmd_capabilities)

    p_val = sub.add_parser("validate-config", help="Validate a declarative codevouch.yaml file.")
    p_val.add_argument("config", type=Path)
    p_val.add_argument("--format", choices=["text", "json"], default="text")
    p_val.set_defaults(func=_cmd_validate_config)

    p_cmp = sub.add_parser("compare", help="Compare recorded expected vs actual outputs offline (Mode A).")
    p_cmp.add_argument("--expected", required=True, type=Path)
    p_cmp.add_argument("--actual", required=True, type=Path)
    p_cmp.add_argument("--policy", default="strict-v2", help="Comparison policy: strict-v2, decimal-normalized, legacy-v1")
    p_cmp.add_argument("--name", default=None)
    p_cmp.add_argument("--format", choices=["text", "json", "markdown", "html"], default="text")
    p_cmp.add_argument("--output", type=Path, default=None)
    p_cmp.set_defaults(func=_cmd_compare)

    p_ver = sub.add_parser("verify", help="Verify a program pair declared in codevouch.yaml.")
    p_ver.add_argument("--config", required=True, type=Path)
    p_ver.add_argument("--mode", choices=["offline", "sandbox", "local"], default=None)
    p_ver.add_argument("--policy", default=None)
    p_ver.add_argument("--format", choices=["text", "json", "markdown", "html"], default="text")
    p_ver.add_argument("--output", type=Path, default=None)
    p_ver.set_defaults(func=_cmd_verify)

    p_bm = sub.add_parser("benchmark", help="Replay recorded benchmark JSONL files offline.")
    p_bm.add_argument("--replay", action="store_true", help="Recompute benchmark summary from recorded JSONL files.")
    p_bm.add_argument("--runs-dir", type=Path, default=Path("reports/runs/final_remediation"))
    p_bm.add_argument("--format", choices=["text", "json", "markdown"], default="markdown")
    p_bm.add_argument("--output", type=Path, default=None)
    p_bm.set_defaults(func=_cmd_benchmark)

    p_rep = sub.add_parser("report", help="Render JSON, Markdown, or HTML report from a result JSON file.")
    p_rep.add_argument("--input", required=True, type=Path)
    p_rep.add_argument("--format", choices=["text", "json", "markdown", "html"], default="html")
    p_rep.add_argument("--output", type=Path, default=None)
    p_rep.set_defaults(func=_cmd_report)

    return parser


def _detect_requested_format(argv: list[str] | None) -> str:
    tokens = argv if argv is not None else sys.argv[1:]
    for idx, tok in enumerate(tokens):
        if tok == "--format" and idx + 1 < len(tokens):
            return tokens[idx + 1].strip().lower()
        if tok.startswith("--format="):
            return tok.split("=", 1)[1].strip().lower()
    return "text"


def main(argv: list[str] | None = None) -> int:
    fmt = _detect_requested_format(argv)
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = int(exc.code) if isinstance(exc.code, int) else 2
        if code == 0:
            return 0
        return _emit_error("Invalid CLI arguments. Run `codevouch --help` for usage.", code="INVALID_ARGUMENTS", exit_code=ExitCode.INVALID_CONFIG, fmt=fmt)

    try:
        return int(args.func(args))
    except CodeVouchError as exc:
        return _emit_error(exc.message, code=exc.code, exit_code=exc.exit_code, fmt=fmt)
    except Exception as exc:
        return _emit_error(f"Unexpected internal error ({type(exc).__name__}): {exc}", code="INTERNAL_ERROR", exit_code=ExitCode.INTERNAL_ERROR, fmt=fmt)


if __name__ == "__main__":
    raise SystemExit(main())
