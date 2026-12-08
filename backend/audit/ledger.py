"""SHA-256 canonical JSON hash-chained audit ledger for CodeVouch (C8)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.audit._contracts import AuditEvent
from backend.audit.db import AuditEventRow, get_session

GENESIS_PREV_HASH = "0" * 64
MAX_APPEND_RETRIES = 3


def _normalize_canonical(value: Any, path: str = "event") -> Any:
    """Normalize values for C8 canonical JSON (UTF-8, decimals as strings, no floats)."""
    if isinstance(value, float):
        raise ValueError(f"C8 violation at {path}: float is not allowed; use Decimal or decimal string.")
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return _normalize_canonical(value.value, path)
    if isinstance(value, datetime):
        dt = value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.isoformat()
    if isinstance(value, dict):
        return {str(k): _normalize_canonical(v, f"{path}.{k}") for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_canonical(item, f"{path}[{idx}]") for idx, item in enumerate(value)]
    raise TypeError(f"Unsupported type in canonical_json at {path}: {type(value).__name__}")


def canonical_json(data: Any) -> str:
    """Serialize data into C8 canonical JSON (sorted keys, no whitespace, UTF-8, decimals as strings)."""
    normalized = _normalize_canonical(data)
    return json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _format_utc_iso(ts: datetime | None) -> str:
    now = ts or datetime.now(timezone.utc)
    utc_dt = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)
    return utc_dt.isoformat()


def _build_hashable_body(
    *,
    seq: int,
    run_id: str,
    event_type: str,
    timestamp_iso: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    return {
        "seq": seq,
        "run_id": run_id,
        "event_type": event_type,
        "timestamp": timestamp_iso,
        "payload": _normalize_canonical(payload, "payload"),
    }


def compute_event_hash(prev_hash: str, event_body: dict[str, Any]) -> str:
    """Compute C8 SHA-256 chain hash: sha256(prev_hash + canonical_json(event))."""
    digest_input = (prev_hash + canonical_json(event_body)).encode("utf-8")
    return hashlib.sha256(digest_input).hexdigest()


def _row_to_event(row: AuditEventRow) -> AuditEvent:
    return AuditEvent(
        seq=row.seq,
        run_id=row.run_id,
        event_type=row.event_type,
        timestamp=datetime.fromisoformat(row.timestamp_iso),
        prev_hash=row.prev_hash,
        event_hash=row.event_hash,
        payload=json.loads(row.payload_json),
    )


def append_event(
    run_id: str,
    event_type: str,
    payload: dict[str, Any] | None = None,
    *,
    timestamp: datetime | None = None,
    session: Session | None = None,
    db_url: str | None = None,
) -> AuditEvent:
    """Append one hash-chained audit event for run_id (shared C8 writer)."""
    clean_run_id = run_id.strip()
    clean_type = event_type.strip()
    if not clean_run_id:
        raise ValueError("run_id must be non-empty.")
    if len(clean_run_id) > 128:
        raise ValueError("run_id must be at most 128 characters.")
    if not clean_type:
        raise ValueError("event_type must be non-empty.")

    normalized_payload = _normalize_canonical(payload or {}, "payload")
    ts_iso = _format_utc_iso(timestamp)

    owns_session = session is None
    attempts = MAX_APPEND_RETRIES if owns_session else 1

    for attempt in range(attempts):
        db = session if session is not None else get_session(db_url)
        try:
            stmt = (
                select(AuditEventRow)
                .where(AuditEventRow.run_id == clean_run_id)
                .order_by(AuditEventRow.seq.desc())
                .limit(1)
            )
            last_row = db.execute(stmt).scalar_one_or_none()
            seq = 0 if last_row is None else last_row.seq + 1
            prev_hash = GENESIS_PREV_HASH if last_row is None else last_row.event_hash

            body = _build_hashable_body(
                seq=seq,
                run_id=clean_run_id,
                event_type=clean_type,
                timestamp_iso=ts_iso,
                payload=normalized_payload,
            )
            event_hash = compute_event_hash(prev_hash, body)

            row = AuditEventRow(
                run_id=clean_run_id,
                seq=seq,
                event_type=clean_type,
                timestamp_iso=ts_iso,
                prev_hash=prev_hash,
                event_hash=event_hash,
                payload_json=canonical_json(normalized_payload),
            )
            db.add(row)
            if owns_session:
                db.commit()
            else:
                db.flush()
            return AuditEvent(
                seq=seq,
                run_id=clean_run_id,
                event_type=clean_type,
                timestamp=datetime.fromisoformat(ts_iso),
                prev_hash=prev_hash,
                event_hash=event_hash,
                payload=normalized_payload,
            )
        except IntegrityError:
            if owns_session:
                db.rollback()
                if attempt + 1 < attempts:
                    continue
            raise
        except Exception:
            if owns_session:
                db.rollback()
            raise
        finally:
            if owns_session:
                db.close()

    raise RuntimeError("Failed to append audit event after retries.")


def get_run_audit_events(
    run_id: str,
    *,
    session: Session | None = None,
    db_url: str | None = None,
) -> list[AuditEvent]:
    """Fetch ordered audit events for run_id."""
    owns_session = session is None
    db = session if session is not None else get_session(db_url)
    try:
        stmt = (
            select(AuditEventRow)
            .where(AuditEventRow.run_id == run_id)
            .order_by(AuditEventRow.seq.asc())
        )
        rows = db.execute(stmt).scalars().all()
        return [_row_to_event(r) for r in rows]
    finally:
        if owns_session:
            db.close()


def verify_audit_chain(
    events: list[AuditEvent],
    *,
    expected_head_hash: str | None = None,
    expected_count: int | None = None,
) -> tuple[bool, str | None]:
    """Verify seq continuity, prev_hash links, SHA-256 event_hash integrity, and optional external anchor."""
    expected_prev = GENESIS_PREV_HASH
    for expected_seq, ev in enumerate(events):
        if ev.seq != expected_seq:
            return False, f"Sequence gap at index {expected_seq}: got seq={ev.seq}."
        if ev.prev_hash != expected_prev:
            return False, f"prev_hash mismatch at seq={expected_seq}."
        try:
            ts_iso = _format_utc_iso(ev.timestamp)
            body = _build_hashable_body(
                seq=expected_seq,
                run_id=ev.run_id or "",
                event_type=ev.event_type,
                timestamp_iso=ts_iso,
                payload=ev.payload,
            )
            recomputed = compute_event_hash(ev.prev_hash, body)
        except (ValueError, TypeError) as exc:
            return False, f"Invalid event data at seq={expected_seq}: {exc}"
        if recomputed != ev.event_hash:
            return False, f"event_hash tamper detected at seq={expected_seq}."
        expected_prev = ev.event_hash

    if expected_count is not None and len(events) != expected_count:
        return False, f"Event count mismatch (tail truncation): expected {expected_count}, got {len(events)}."
    if expected_head_hash is not None and expected_prev != expected_head_hash:
        return False, "Head hash mismatch against external anchor."
    return True, None


def verify_run_audit_rows(
    run_id: str,
    *,
    expected_head_hash: str | None = None,
    expected_count: int | None = None,
    session: Session | None = None,
    db_url: str | None = None,
) -> tuple[list[AuditEvent], bool, str | None]:
    """Load and verify raw DB rows safely without crashing on malformed/tampered JSON or floats."""
    owns_session = session is None
    db = session if session is not None else get_session(db_url)
    try:
        stmt = (
            select(AuditEventRow)
            .where(AuditEventRow.run_id == run_id)
            .order_by(AuditEventRow.seq.asc())
        )
        rows = db.execute(stmt).scalars().all()
    finally:
        if owns_session:
            db.close()

    events: list[AuditEvent] = []
    for idx, row in enumerate(rows):
        try:
            ev = _row_to_event(row)
        except Exception as exc:
            return events, False, f"Unreadable or tampered row at seq={row.seq} (index {idx}): {exc}"
        events.append(ev)

    verified, tamper_detail = verify_audit_chain(
        events,
        expected_head_hash=expected_head_hash,
        expected_count=expected_count,
    )
    return events, verified, tamper_detail
