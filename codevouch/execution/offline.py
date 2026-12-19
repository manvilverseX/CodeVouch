"""MODE A: zero-cost offline fixture and recorded-output loaders."""

from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
from typing import Any

from codevouch.exceptions import ConfigurationError

MAX_DATA_BYTES = 10_000_000


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """object_pairs_hook that refuses duplicate keys in JSON objects instead of silently overwriting."""
    out: dict[str, Any] = {}
    for key, val in pairs:
        if key in out:
            raise ConfigurationError(
                f"Duplicate JSON key {key!r} detected; refusing to silently overwrite previous value.",
                code="DUPLICATE_JSON_KEY",
            )
        out[key] = val
    return out


def _assert_no_floats(value: Any, path: str = "data") -> None:
    """Reject raw JSON floats (binary float or Decimal) in fixtures so money stays exact strings."""
    if isinstance(value, (float, Decimal)):
        raise ConfigurationError(
            f"Numeric float value {value!r} at {path} is not permitted; use a decimal string instead.",
            code="FLOAT_NOT_ALLOWED",
        )
    if isinstance(value, dict):
        for k, v in value.items():
            _assert_no_floats(v, f"{path}.{k}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _assert_no_floats(item, f"{path}[{idx}]")


def load_json_or_text(path: str | Path, *, reject_floats: bool = False) -> Any:
    """Load JSON (rejecting duplicate keys and preserving exact Decimal precision) or plain text."""
    file_path = Path(path)
    if not file_path.is_file():
        raise ConfigurationError(f"Input file not found: {file_path}", code="FILE_NOT_FOUND")
    if file_path.stat().st_size > MAX_DATA_BYTES:
        raise ConfigurationError(
            f"Input file exceeds {MAX_DATA_BYTES} bytes limit: {file_path}",
            code="FILE_TOO_LARGE",
        )
    text = file_path.read_text(encoding="utf-8")
    if file_path.suffix.lower() == ".json":
        try:
            data = json.loads(
                text,
                parse_float=Decimal,
                object_pairs_hook=_reject_duplicate_json_keys,
            )
        except json.JSONDecodeError as exc:
            raise ConfigurationError(f"Malformed JSON in {file_path}: {exc}", code="INVALID_JSON") from exc
        if reject_floats:
            _assert_no_floats(data, path=str(file_path.name))
        return data
    return text


def normalize_case_outputs(data: Any, *, label: str) -> dict[str, Any]:
    """Normalize expected/actual outputs into `{case_id: payload}` mapping, rejecting duplicates.

    Supported shapes:
    - `dict` mapping `case_id -> output` (or `{"cases": [...]}`)
    - `list` of `{"case_id": ..., "output": ...}` objects
    - `str` treated as a single case `"case-001"`
    """
    if isinstance(data, str):
        return {"case-001": data}

    if isinstance(data, dict):
        if "cases" in data and isinstance(data["cases"], list) and set(data.keys()) <= {"cases", "module", "version", "description"}:
            return normalize_case_outputs(data["cases"], label=label)
        if not data:
            return {}
        out: dict[str, Any] = {}
        for k, v in data.items():
            key = str(k)
            if key in out:
                raise ConfigurationError(
                    f"Duplicate case_id {key!r} in {label} outputs.",
                    code="DUPLICATE_CASE_ID",
                )
            out[key] = v
        return out

    if isinstance(data, list):
        out = {}
        for idx, item in enumerate(data, start=1):
            if not isinstance(item, dict):
                raise ConfigurationError(
                    f"Entry #{idx} in {label} must be an object with 'case_id' and 'output'.",
                    code="INVALID_OUTPUT_FORMAT",
                )
            cid = str(item.get("case_id") or f"case-{idx:03d}")
            if cid in out:
                raise ConfigurationError(
                    f"Duplicate case_id {cid!r} in {label} outputs; refusing to silently overwrite previous entry.",
                    code="DUPLICATE_CASE_ID",
                )
            if "output" in item:
                out[cid] = item["output"]
            elif "expected" in item and label == "expected":
                out[cid] = item["expected"]
            elif "actual" in item and label == "actual":
                out[cid] = item["actual"]
            else:
                out[cid] = {k: v for k, v in item.items() if k != "case_id"}
        return out

    raise ConfigurationError(f"Unsupported {label} output structure: {type(data).__name__}", code="INVALID_OUTPUT_FORMAT")
