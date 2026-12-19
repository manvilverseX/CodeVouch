"""Core verification API uniting configuration, execution, and deterministic comparison."""

from codevouch.verification.engine import (
    ENGINE_VERSION,
    build_summary,
    compare_outputs,
    sha256_file,
    verify,
    verify_from_config,
)

__all__ = [
    "ENGINE_VERSION",
    "build_summary",
    "compare_outputs",
    "sha256_file",
    "verify",
    "verify_from_config",
]
