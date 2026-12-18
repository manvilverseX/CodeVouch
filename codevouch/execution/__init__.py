"""Execution backends for offline comparison (Mode A) and local compilation (Mode B)."""

from codevouch.execution.local_runner import detect_local_runners, execute_pair_locally
from codevouch.execution.offline import load_json_or_text, normalize_case_outputs

__all__ = [
    "detect_local_runners",
    "execute_pair_locally",
    "load_json_or_text",
    "normalize_case_outputs",
]
