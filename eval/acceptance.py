"""Append-only human acceptance records tied to run_id and whole-Java SHA-256."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_human_acceptance(
    *,
    ledger_path: Path,
    run_id: str,
    java_path: Path,
    reviewer: str,
    unit_decisions: list[dict[str, Any]],
) -> dict[str, Any]:
    if not java_path.exists():
        raise FileNotFoundError(f"Java artifact not found: {java_path}")
    java_sha = sha256_text(java_path.read_text(encoding="utf-8"))
    record = {
        "run_id": run_id,
        "java_sha256": java_sha,
        "reviewer": reviewer.strip(),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "units": unit_decisions,
        "all_accepted": bool(unit_decisions) and all(u.get("decision") == "accepted" for u in unit_decisions),
    }
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return record


def verify_acceptance_record(record: dict[str, Any], java_path: Path) -> bool:
    if not java_path.exists():
        return False
    return record.get("java_sha256") == sha256_text(java_path.read_text(encoding="utf-8"))
