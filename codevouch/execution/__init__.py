"""Execution backends: offline recorded comparison (Mode A) and Docker sandbox runner (Mode B)."""

from codevouch.execution.docker_runner import check_docker_sandbox_status, execute_pair_in_sandbox
from codevouch.execution.local_runner import detect_local_runners, execute_pair_locally
from codevouch.execution.offline import load_json_or_text, normalize_case_outputs

__all__ = [
    "check_docker_sandbox_status",
    "detect_local_runners",
    "execute_pair_in_sandbox",
    "execute_pair_locally",
    "load_json_or_text",
    "normalize_case_outputs",
]
