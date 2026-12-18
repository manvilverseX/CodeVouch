"""Safe declarative YAML/JSON configuration loading for CodeVouch."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError
import yaml

from codevouch.comparison.policies import NAMED_POLICIES, resolve_policy
from codevouch.exceptions import ConfigurationError
from codevouch.models import CodeVouchConfig, ComparisonPolicy

MAX_CONFIG_BYTES = 1_000_000
_FORBIDDEN_KEYS = frozenset({"command", "cmd", "shell", "exec", "script", "run"})


def _reject_forbidden_keys(data: Any, path: str = "config") -> None:
    """Declarative configs must never specify arbitrary shell commands."""
    if isinstance(data, dict):
        for key, val in data.items():
            key_str = str(key).strip().lower()
            if key_str in _FORBIDDEN_KEYS:
                raise ConfigurationError(
                    f"Forbidden executable key {key!r} at {path}. "
                    "CodeVouch configuration files are declarative data only.",
                    code="FORBIDDEN_CONFIG_KEY",
                )
            _reject_forbidden_keys(val, f"{path}.{key}")
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            _reject_forbidden_keys(item, f"{path}[{idx}]")


def resolve_declared_path(
    base_dir: Path,
    raw_path: str,
    *,
    allow_outside_base: bool = False,
) -> Path:
    """Resolve a path from config safely, rejecting path traversal by default."""
    candidate = Path(raw_path)
    resolved_base = base_dir.resolve()
    resolved = candidate.resolve() if candidate.is_absolute() else (resolved_base / candidate).resolve()
    if not allow_outside_base and not candidate.is_absolute():
        try:
            resolved.relative_to(resolved_base)
        except ValueError as exc:
            raise ConfigurationError(
                f"Configured path {raw_path!r} escapes config directory {resolved_base}.",
                code="PATH_TRAVERSAL_REJECTED",
            ) from exc
    return resolved


def load_config(config_path: str | Path) -> tuple[CodeVouchConfig, Path]:
    """Load and validate a YAML or JSON `codevouch.yaml` file.

    Returns the validated config and its parent directory (`base_dir`).
    """
    path = Path(config_path)
    if not path.is_file():
        raise ConfigurationError(f"Configuration file not found: {path}", code="CONFIG_NOT_FOUND")
    if path.stat().st_size > MAX_CONFIG_BYTES:
        raise ConfigurationError(
            f"Configuration file exceeds {MAX_CONFIG_BYTES} bytes limit: {path}",
            code="CONFIG_TOO_LARGE",
        )

    raw_text = path.read_text(encoding="utf-8")
    try:
        if path.suffix.lower() == ".json":
            raw_data = json.loads(raw_text)
        else:
            raw_data = yaml.safe_load(raw_text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ConfigurationError(f"Failed to parse configuration {path}: {exc}", code="CONFIG_PARSE_ERROR") from exc

    if not isinstance(raw_data, dict):
        raise ConfigurationError("Configuration root must be a mapping/object.", code="CONFIG_INVALID_ROOT")

    _reject_forbidden_keys(raw_data)

    # Support shorthand comparison: "strict-v2" or comparison.policy: "legacy-v1"
    comp = raw_data.get("comparison")
    if isinstance(comp, str):
        raw_data = dict(raw_data)
        raw_data["comparison"] = resolve_policy(comp).model_dump(mode="python")
    elif isinstance(comp, dict) and "policy" in comp and len(comp) == 1:
        raw_data = dict(raw_data)
        raw_data["comparison"] = resolve_policy(str(comp["policy"])).model_dump(mode="python")
    elif isinstance(comp, dict) and "name" in comp and comp["name"] in NAMED_POLICIES and len(comp) == 1:
        raw_data = dict(raw_data)
        raw_data["comparison"] = resolve_policy(str(comp["name"])).model_dump(mode="python")
    elif isinstance(comp, dict):
        # Allow partial override on top of strict-v2 defaults without silent omission.
        merged = resolve_policy("strict-v2").model_dump(mode="python")
        merged.update(comp)
        if "name" not in comp and comp:
            merged["name"] = "custom"
        raw_data = dict(raw_data)
        raw_data["comparison"] = ComparisonPolicy.model_validate(merged).model_dump(mode="python")

    try:
        cfg = CodeVouchConfig.model_validate(raw_data)
    except ValidationError as exc:
        raise ConfigurationError(f"Invalid configuration schema: {exc}", code="CONFIG_VALIDATION_ERROR") from exc

    return cfg, path.resolve().parent
