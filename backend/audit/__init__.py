"""CodeVouch tamper-evident audit ledger (C7/C8) and deterministic fault injection (C12)."""

from backend.audit.db import AuditBase, AuditEventRow, assert_not_pagila_url, get_engine, get_session
from backend.audit.faults import (
    BAD_JSON_FIXTURE,
    FAULT_HEADER_NAME,
    PROMPT_INJECTION_FIXTURE,
    FaultExecutionResult,
    FaultInjectionError,
    FaultInjectionMiddleware,
    execute_with_fault,
    get_active_fault,
    is_fault_injection_enabled,
)
from backend.audit.ledger import (
    GENESIS_PREV_HASH,
    append_event,
    canonical_json,
    compute_event_hash,
    get_run_audit_events,
    verify_audit_chain,
    verify_run_audit_rows,
)
from backend.audit.router import AuditTrailResponse, create_audit_app, register_audit_routes, router

__all__ = [
    "AuditBase",
    "AuditEventRow",
    "AuditTrailResponse",
    "BAD_JSON_FIXTURE",
    "FAULT_HEADER_NAME",
    "FaultExecutionResult",
    "FaultInjectionError",
    "FaultInjectionMiddleware",
    "GENESIS_PREV_HASH",
    "PROMPT_INJECTION_FIXTURE",
    "append_event",
    "assert_not_pagila_url",
    "canonical_json",
    "compute_event_hash",
    "create_audit_app",
    "execute_with_fault",
    "get_active_fault",
    "get_engine",
    "get_run_audit_events",
    "get_session",
    "is_fault_injection_enabled",
    "register_audit_routes",
    "router",
    "verify_audit_chain",
    "verify_run_audit_rows",
]
