"""SQLAlchemy database configuration and audit_events table for CodeVouch (C7)."""

from __future__ import annotations

import os
from functools import lru_cache
from urllib.parse import urlparse

from sqlalchemy import Engine, Index, Integer, String, Text, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

DEFAULT_SQLITE_URL = "sqlite:///./codevouch_audit.db"


def assert_not_pagila_url(db_url: str) -> str:
    """Enforce C7: pagila_sandbox must never be migrated or written by the app."""
    parsed = urlparse(db_url)
    db_name = (parsed.path or "").rsplit("/", 1)[-1].lower()
    if "pagila" in db_name or "pagila_sandbox" in db_url.lower():
        raise RuntimeError("C7 violation: backend/audit must never touch or migrate pagila_sandbox.")
    return db_url


def resolve_database_url(explicit_url: str | None = None) -> str:
    """Resolve APP_DATABASE_URL, strictly rejecting pagila_sandbox and local SQLite fallback outside dev."""
    raw = (explicit_url or os.getenv("APP_DATABASE_URL", "")).strip()
    if not raw:
        app_env = os.getenv("APP_ENV", "").strip().lower()
        if app_env not in {"", "dev"}:
            raise RuntimeError("APP_DATABASE_URL must be explicitly set when APP_ENV is not dev.")
        raw = DEFAULT_SQLITE_URL
    return assert_not_pagila_url(raw)


class AuditBase(DeclarativeBase):
    """Declarative base owned exclusively by backend/audit migrations (C7)."""


class AuditEventRow(AuditBase):
    """Append-only tamper-evident audit event record (C8)."""

    __tablename__ = "audit_events"
    __table_args__ = (
        UniqueConstraint("run_id", "seq", name="uq_audit_events_run_seq"),
        Index("ix_audit_events_run_seq", "run_id", "seq"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(128), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    timestamp_iso: Mapped[str] = mapped_column(String(64), nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class RunSnapshotRow(AuditBase):
    """Latest saved state of one run and the exact fixtures it was verified against."""

    __tablename__ = "run_snapshots"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_json: Mapped[str] = mapped_column(Text, nullable=False)
    fixtures_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)


@lru_cache(maxsize=8)
def get_engine(db_url: str | None = None) -> Engine:
    """Return a cached SQLAlchemy Engine for the given (non-pagila) database URL."""
    url = resolve_database_url(db_url)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, future=True, pool_pre_ping=True, connect_args=connect_args)


def get_session(db_url: str | None = None) -> Session:
    """Create a new SQLAlchemy Session against the audit database."""
    factory = sessionmaker(bind=get_engine(db_url), autoflush=False, autocommit=False, expire_on_commit=False)
    return factory()
