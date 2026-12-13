"""Copy finished runs into a new database, so a public site does not start empty.

The runs are real ones made earlier. Their audit events are copied unchanged, so each chain still verifies.

    python -m backend.core.sample_runs export RUN_ID... > deploy/sample_runs.json
    python -m backend.core.sample_runs load deploy/sample_runs.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import insert, select

from backend.audit.db import AuditEventRow, RunSnapshotRow, get_engine

_RUN_COLUMNS = ("run_id", "run_json", "fixtures_json", "updated_at")
_EVENT_COLUMNS = ("run_id", "seq", "event_type", "timestamp_iso", "prev_hash", "event_hash", "payload_json")


def _rows(conn: Any, table: Any, columns: tuple[str, ...], run_id: str) -> list[dict[str, Any]]:
    stmt = select(*(getattr(table, name) for name in columns)).where(table.run_id == run_id)
    return [dict(row) for row in conn.execute(stmt).mappings()]


def export_runs(run_ids: list[str]) -> list[dict[str, Any]]:
    samples = []
    with get_engine().connect() as conn:
        for run_id in run_ids:
            runs = _rows(conn, RunSnapshotRow, _RUN_COLUMNS, run_id)
            if not runs:
                raise SystemExit(f"Run {run_id} is not in the database.")
            events = sorted(_rows(conn, AuditEventRow, _EVENT_COLUMNS, run_id), key=lambda e: e["seq"])
            samples.append({"run": runs[0], "events": events})
    return samples


def load_runs(samples: list[dict[str, Any]]) -> int:
    """Add the runs that are missing. A run that is already there is never changed."""
    added = 0
    with get_engine().begin() as conn:
        for sample in samples:
            if _rows(conn, RunSnapshotRow, ("run_id",), sample["run"]["run_id"]):
                continue
            conn.execute(insert(RunSnapshotRow).values(**sample["run"]))
            conn.execute(insert(AuditEventRow), sample["events"])
            added += 1
    return added


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "export":
        print(json.dumps(export_runs(sys.argv[2:]), ensure_ascii=True, indent=1))
    elif len(sys.argv) == 3 and sys.argv[1] == "load":
        print(f"Sample runs added: {load_runs(json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')))}")
    else:
        raise SystemExit(__doc__)
