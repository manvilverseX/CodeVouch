"""FastAPI endpoints for audit trail verification (C8) and fault-injection probes (C12)."""

from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.responses import JSONResponse

from backend.audit._contracts import AuditEvent, ContractModel, ErrorDetail, ErrorEnvelope
from backend.audit.faults import (
    FaultInjectionError,
    FaultInjectionMiddleware,
    execute_with_fault,
    is_fault_injection_enabled,
)
from backend.audit.ledger import (
    GENESIS_PREV_HASH,
    append_event,
    verify_run_audit_rows,
)


class AuditTrailResponse(ContractModel):
    """Response schema for GET /api/runs/{run_id}/audit."""

    run_id: str
    verified: bool
    event_count: int
    head_hash: str
    tamper_detail: str | None = None
    events: list[AuditEvent]


class BenchmarkRunRequest(ContractModel):
    """Request schema for POST /api/benchmarks/run."""

    arm: Literal["B0", "B1"]
    module: str = "VALENGN"
    run_id: str | None = None
    cases: list[dict[str, Any]] | None = None


router = APIRouter(prefix="/api", tags=["audit"])


def _error_response(status_code: int, code: str, message: str, *, retryable: bool = False) -> JSONResponse:
    env = ErrorEnvelope(error=ErrorDetail(code=code, message=message, retryable=retryable, attempt=1))
    return JSONResponse(status_code=status_code, content=env.model_dump(mode="json"))


@router.get("/runs/{run_id}/audit", response_model=AuditTrailResponse)
def get_run_audit(
    run_id: str,
    limit: int = Query(default=500, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    expected_head_hash: str | None = Query(default=None),
    expected_count: int | None = Query(default=None, ge=0),
) -> AuditTrailResponse | JSONResponse:
    """Return the verified audit chain for run_id (404 when unknown; safe on tampered rows)."""
    clean_id = run_id.strip()
    if not clean_id or len(clean_id) > 128:
        return _error_response(400, "INVALID_RUN_ID", "run_id must be 1..128 non-whitespace characters.")

    events, verified, tamper_detail = verify_run_audit_rows(
        clean_id,
        expected_head_hash=expected_head_hash,
        expected_count=expected_count,
    )
    if not events and tamper_detail is None:
        return _error_response(404, "RUN_NOT_FOUND", f"No audit events found for run_id '{clean_id}'.")

    head_hash = events[-1].event_hash if events else GENESIS_PREV_HASH
    paged_events = events[offset : offset + limit]
    return AuditTrailResponse(
        run_id=clean_id,
        verified=verified,
        event_count=len(events),
        head_hash=head_hash,
        tamper_detail=tamper_detail,
        events=paged_events,
    )


@router.post("/runs/{run_id}/fault-probe", response_model=None)
def probe_fault_recovery(run_id: str) -> dict[str, object] | JSONResponse:
    """Exercise C12 fault injection in APP_ENV=dev|demo only; refuses to pollute real non-probe runs."""
    if not is_fault_injection_enabled():
        return _error_response(404, "NOT_FOUND", "Fault probe is disabled outside APP_ENV=dev|demo.")

    clean_id = run_id.strip()
    if not clean_id or len(clean_id) > 128:
        return _error_response(400, "INVALID_RUN_ID", "run_id must be 1..128 non-whitespace characters.")

    existing, _, _ = verify_run_audit_rows(clean_id)
    if any(ev.event_type != "fault_probe_completed" for ev in existing):
        return _error_response(
            409,
            "REAL_RUN_PROTECTED",
            f"Refusing to append fault-probe event to real run '{clean_id}'.",
        )

    result = execute_with_fault(lambda: {"status": "recovered"}, sleep_fn=lambda _: None)
    ev = append_event(
        run_id=clean_id,
        event_type="fault_probe_completed",
        payload={
            "active_fault": result.active_fault.value if result.active_fault else "none",
            "attempts": result.attempts,
            "retries": result.retries,
            "prompt_injection_flagged": result.prompt_injection_payload is not None,
        },
    )
    return {
        "run_id": clean_id,
        "result": result.value,
        "attempts": result.attempts,
        "retries": result.retries,
        "active_fault": result.active_fault.value if result.active_fault else None,
        "prompt_injection_flagged": result.prompt_injection_payload is not None,
        "audit_event_hash": ev.event_hash,
    }


@router.post("/benchmarks/run", response_model=None)
def run_benchmark_endpoint(req: BenchmarkRunRequest) -> dict[str, object] | JSONResponse:
    """Execute a B0/B1 baseline run, write reports/runs/<run_id>.jsonl, and record an audit event."""
    from eval.baselines import run_baseline

    run_id = (req.run_id or f"bench-{req.arm.lower()}-{req.module.lower()}-{uuid4().hex[:8]}").strip()
    if not run_id or len(run_id) > 128:
        return _error_response(400, "INVALID_RUN_ID", "run_id must be 1..128 non-whitespace characters.")

    try:
        manifest = run_baseline(arm=req.arm, module=req.module, run_id=run_id, cases=req.cases)
    except FileNotFoundError as exc:
        return _error_response(404, "MODULE_NOT_FOUND", str(exc))
    except RuntimeError as exc:
        return _error_response(503, "GEMINI_CLIENT_UNAVAILABLE", str(exc), retryable=False)

    ev = append_event(
        run_id=run_id,
        event_type="benchmark_run_completed",
        payload={
            "arm": manifest["arm"],
            "module": manifest["module"],
            "status": manifest["status"],
            "retry_count": manifest["retry_count"],
            "cost_usd": manifest["cost_usd"],
        },
    )
    return {**manifest, "audit_event_hash": ev.event_hash}


def register_audit_routes(app: FastAPI) -> None:
    """Attach FaultInjectionMiddleware, C9 exception handler, and audit routes onto a FastAPI app."""
    app.add_middleware(FaultInjectionMiddleware)

    @app.exception_handler(FaultInjectionError)
    async def _handle_fault_error(_request: Request, exc: FaultInjectionError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_envelope().model_dump(mode="json"))

    app.include_router(router)


def create_audit_app() -> FastAPI:
    """Create a standalone FastAPI instance for audit & fault-injection testing."""
    app = FastAPI(title="CodeVouch Audit & Fault Service", version="0.1.0")
    register_audit_routes(app)
    return app
