"""R3 AS_OF_DATE clock-pinning helpers for deterministic GnuCOBOL execution."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Mapping

_YYYYMMDD_RE = re.compile(r"^\d{8}$")


def validate_as_of_date(as_of_date: str) -> str:
    """Validate an 8-digit YYYYMMDD calendar date string and return it normalized."""
    cleaned = as_of_date.strip()
    if not _YYYYMMDD_RE.match(cleaned):
        raise ValueError(f"Invalid AS_OF_DATE {as_of_date!r}: expected 8-digit YYYYMMDD string.")
    try:
        datetime.strptime(cleaned, "%Y%m%d")
    except ValueError as exc:
        raise ValueError(f"Invalid AS_OF_DATE calendar date {cleaned!r}: {exc}") from exc
    return cleaned


def format_cob_current_date(as_of_date: str) -> str:
    """Convert validated YYYYMMDD into GnuCOBOL COB_CURRENT_DATE format (YYYY/MM/DD 00:00:00)."""
    valid = validate_as_of_date(as_of_date)
    return f"{valid[0:4]}/{valid[4:6]}/{valid[6:8]} 00:00:00"


def resolve_cobol_clock_env(
    base_env: Mapping[str, str] | None = None,
    *,
    as_of_date: str | None = None,
) -> dict[str, str]:
    """Build deterministic runtime env with R3 AS_OF_DATE pinning.

    - When an explicit `as_of_date` (or `base_env["AS_OF_DATE"]`) is supplied, validate it
      and pin `AS_OF_DATE` + `COB_CURRENT_DATE` so host clock/env cannot leak through.
    - When no override is supplied, preserve `base_env` without adding overrides.
    """
    env = dict(base_env or {})
    raw_override = as_of_date if as_of_date is not None else env.get("AS_OF_DATE")
    if raw_override is None or not str(raw_override).strip():
        return env

    valid_date = validate_as_of_date(str(raw_override))
    env["AS_OF_DATE"] = valid_date
    env["COB_CURRENT_DATE"] = format_cob_current_date(valid_date)
    return env
