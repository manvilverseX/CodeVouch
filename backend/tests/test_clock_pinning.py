"""Focused tests for R3 AS_OF_DATE clock pinning (backend.sandboxes.clock_pinning)."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi import HTTPException

from backend.sandboxes.clock_pinning import (
    format_cob_current_date,
    resolve_cobol_clock_env,
    validate_as_of_date,
)
from backend.sandboxes.gnucobol.runner import _build_runtime_env


def test_validate_and_format_as_of_date() -> None:
    assert validate_as_of_date("20260329") == "20260329"
    assert validate_as_of_date(" 20240229 ") == "20240229"
    assert format_cob_current_date("20260329") == "2026/03/29 00:00:00"

    for bad in ("", "2026-03-29", "20260230", "20230229", "20261301", "abcdefgh", "2026032"):
        with pytest.raises(ValueError):
            validate_as_of_date(bad)


def test_clock_pinning_ignores_host_clock_and_host_cob_current_date() -> None:
    with patch("time.time", return_value=1700000000.0), patch.dict("os.environ", {"TZ": "UTC"}, clear=False):
        env_a = resolve_cobol_clock_env(
            base_env={"COB_CURRENT_DATE": "2020/01/01 12:00:00"},
            as_of_date="20260329",
        )

    with patch("time.time", return_value=1893456000.0), patch.dict("os.environ", {"TZ": "Asia/Kolkata"}, clear=False):
        env_b = resolve_cobol_clock_env(
            base_env={"COB_CURRENT_DATE": "2035/12/31 23:59:59"},
            as_of_date="20260329",
        )

    assert env_a["AS_OF_DATE"] == "20260329"
    assert env_b["AS_OF_DATE"] == "20260329"
    assert env_a["COB_CURRENT_DATE"] == "2026/03/29 00:00:00"
    assert env_b["COB_CURRENT_DATE"] == "2026/03/29 00:00:00"


def test_different_pinned_dates_produce_distinct_overrides() -> None:
    env_1 = resolve_cobol_clock_env(as_of_date="20260310")
    env_2 = resolve_cobol_clock_env(as_of_date="20260331")
    assert env_1["COB_CURRENT_DATE"] == "2026/03/10 00:00:00"
    assert env_2["COB_CURRENT_DATE"] == "2026/03/31 00:00:00"
    assert env_1["COB_CURRENT_DATE"] != env_2["COB_CURRENT_DATE"]


def test_preserves_existing_behavior_when_no_override_supplied() -> None:
    # No AS_OF_DATE override: leaves COB_CURRENT_DATE unset or untouched.
    no_override = resolve_cobol_clock_env(base_env={"PATH": "/usr/bin"})
    assert "AS_OF_DATE" not in no_override
    assert "COB_CURRENT_DATE" not in no_override

    runtime_no_override = _build_runtime_env({}, trace_file=None)
    assert "AS_OF_DATE" not in runtime_no_override

    # Runner overrides host COB_CURRENT_DATE when request supplies AS_OF_DATE.
    with patch.dict("os.environ", {"COB_CURRENT_DATE": "2030/01/01 00:00:00"}, clear=False):
        runtime_pinned = _build_runtime_env({"AS_OF_DATE": "20260329"}, trace_file=None)
    assert runtime_pinned["COB_CURRENT_DATE"] == "2026/03/29 00:00:00"

    # Runner rejects invalid non-empty AS_OF_DATE clearly.
    with pytest.raises(HTTPException) as exc_info:
        _build_runtime_env({"AS_OF_DATE": "20260230"}, trace_file=None)
    assert exc_info.value.status_code == 400
