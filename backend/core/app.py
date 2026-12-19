"""FastAPI application entrypoint for CodeVouch."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from fastapi import Body, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import delete, insert, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

from backend.audit.db import AuditBase, RunSnapshotRow, get_engine, resolve_database_url
from backend.audit.ledger import append_event
from backend.audit.router import register_audit_routes
from backend.core.contracts import (
    AppEnv,
    CanonicalFixture,
    ChangeListResponse,
    ChangeReviewRequest,
    ChangeReviewResponse,
    ChangeReviewState,
    ChangeUnit,
    CreateRunRequest,
    ErrorDetail,
    ErrorEnvelope,
    FixtureSplit,
    HealthResponse,
    KeyCheckResponse,
    ReviewAction,
    RunExecuteRequest,
    RunExecuteResponse,
    RunResponse,
    RunStatus,
    SourceLineRange,
)
from backend.core.evidence import (
    EVIDENCE_HASH_ALGORITHM,
    change_evidence,
    dedupe_parity_results,
    fixture_evidence,
    module_source_digest,
    persist_run_artifacts,
    persist_stage_evidence,
    rules_digest,
    save_model_reply,
    served_models,
    sha256_canonical,
    sha256_text,
)
from backend.core.gemini_client import GeminiClient, GeminiClientError, gemini_configured, user_key_required
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.stages.stage1_rules import Stage1Error, extract_rules_detailed
from backend.stages.stage2_tests import (
    Stage2Error,
    Stage2Outcome,
    format_stage2_counterexamples,
    load_module_cases,
    validate_rules_against_cobol,
)
from backend.stages.change_units import link_diff_to_java_unit, recompute_units_after_edit
from backend.stages.stage3_translate import Stage3Error, reverify_change, translate_and_verify_detailed

logging.basicConfig(level=logging.INFO)  # includes one line per Gemini request, with model and HTTP status
logger = logging.getLogger("codevouch.api")

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
FIXTURES_DIR = REPO_ROOT / "fixtures"
DEV_UI_PATH = Path(__file__).resolve().parent / "dev_ui.html"

_MODULE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_API_KEY_RE = re.compile(r"^[A-Za-z0-9_.\-]{20,200}$")


class APIError(Exception):
    """Application error rendered using the C9 ErrorEnvelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        retryable: bool = False,
        attempt: int = 1,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.attempt = attempt


def _error_response(
    status_code: int,
    code: str,
    message: str,
    retryable: bool = False,
    attempt: int = 1,
) -> JSONResponse:
    envelope = ErrorEnvelope(
        error=ErrorDetail(
            code=code,
            message=message,
            retryable=retryable,
            attempt=attempt,
        )
    )
    return JSONResponse(status_code=status_code, content=envelope.model_dump())


def _get_app_env() -> AppEnv:
    raw = os.getenv("APP_ENV", "dev").strip().lower()
    return AppEnv.DEMO if raw == "demo" else AppEnv.DEV


def _get_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["http://localhost:3000"]


def _ensure_sqlite_tables() -> None:
    """Create the app tables on local SQLite. PostgreSQL is migrated by Alembic only (C7)."""
    url = resolve_database_url()
    if url.startswith("sqlite"):
        engine = get_engine(url)
        if not all(inspect(engine).has_table(name) for name in AuditBase.metadata.tables):
            AuditBase.metadata.create_all(bind=engine)


def _persist_run_snapshot(run: RunResponse, fixtures: list[CanonicalFixture]) -> None:
    """Save the run and its fixtures. Raises a 503 APIError, because unsaved evidence is lost on restart."""
    run_id_str = str(run.run_id)
    values = {
        "run_id": run_id_str,
        "run_json": run.model_dump_json(),
        "fixtures_json": json.dumps([fx.model_dump(mode="json") for fx in fixtures]),
        "updated_at": (run.updated_at or run.created_at).isoformat(),
    }
    try:
        _ensure_sqlite_tables()
        with get_engine().begin() as conn:
            conn.execute(delete(RunSnapshotRow).where(RunSnapshotRow.run_id == run_id_str))
            conn.execute(insert(RunSnapshotRow).values(**values))
    except SQLAlchemyError as exc:
        logger.exception("Could not save run %s", run_id_str)
        raise APIError(
            status_code=503,
            code="RUN_NOT_SAVED",
            message=f"Run '{run_id_str}' could not be saved to the database.",
            retryable=True,
        ) from exc


def _parse_snapshot(run_json: str, fixtures_json: str | None) -> tuple[RunResponse, list[CanonicalFixture]]:
    raw_fixtures = json.loads(fixtures_json) if fixtures_json else []
    return (
        RunResponse.model_validate_json(run_json),
        [CanonicalFixture.model_validate(item) for item in raw_fixtures],
    )


def _load_run_snapshots(
    run_id: UUID | None = None,
) -> tuple[dict[UUID, RunResponse], dict[UUID, list[CanonicalFixture]]]:
    """Load all saved runs, or one. Raises SQLAlchemyError when the database cannot be read."""
    _ensure_sqlite_tables()
    stmt = select(RunSnapshotRow.run_id, RunSnapshotRow.run_json, RunSnapshotRow.fixtures_json).order_by(
        RunSnapshotRow.updated_at.asc()
    )
    if run_id is not None:
        stmt = stmt.where(RunSnapshotRow.run_id == str(run_id))
    with get_engine().connect() as conn:
        rows = conn.execute(stmt).all()

    runs: dict[UUID, RunResponse] = {}
    fixtures_map: dict[UUID, list[CanonicalFixture]] = {}
    for raw_id, run_json, fixtures_json in rows:
        try:
            run, fixtures = _parse_snapshot(run_json, fixtures_json)
        except ValueError:
            logger.exception("Skipping unreadable saved run %s", raw_id)
            continue
        runs[run.run_id] = run
        fixtures_map[run.run_id] = fixtures
    return runs, fixtures_map


def _database_status() -> str:
    try:
        _ensure_sqlite_tables()
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        tables = inspect(engine)
        return "ok" if all(tables.has_table(name) for name in AuditBase.metadata.tables) else "not_migrated"
    except (SQLAlchemyError, RuntimeError):
        logger.exception("Database health check failed")
        return "unreachable"


def create_app(
    *,
    gemini_client: GeminiClient | None = None,
    sandbox_client: SandboxClient | None = None,
) -> FastAPI:
    """Construct and configure the FastAPI application."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        _fail_interrupted_runs()
        yield

    application = FastAPI(
        lifespan=lifespan,
        title="CodeVouch API",
        version="0.1.0",
        description="Evidence-driven legacy COBOL modernization and verification API.",
    )

    register_audit_routes(application)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    active_gemini = gemini_client or GeminiClient()
    active_gemini.on_reply = partial(save_model_reply, repo_root=REPO_ROOT)
    active_sandbox = sandbox_client or SandboxClient()

    runs_store: dict[UUID, RunResponse] = {}
    run_fixtures_store: dict[UUID, list[CanonicalFixture]] = {}
    try:
        runs_store, run_fixtures_store = _load_run_snapshots()
    except SQLAlchemyError:
        logger.exception("Saved runs could not be loaded at startup; they are retried on the next request")

    # Endpoints run in worker threads. One lock covers run state changes, the other serializes reviews.
    state_lock = threading.Lock()
    review_lock = threading.Lock()
    executing: set[UUID] = set()

    def _normalize_run(run: RunResponse) -> RunResponse:
        changes = run.changes or []
        acc_cnt = sum(1 for ch in changes if ch.state == ChangeReviewState.ACCEPTED)
        tot_cnt = len(changes)
        human_acc = bool(changes) and acc_cnt == tot_cnt
        whole_java = run.java_code or "".join(ch.java_code for ch in changes) or None
        dedup_parity = run.parity_results if run.parity_results else dedupe_parity_results(changes)
        return run.model_copy(
            update={
                "accepted_change_count": acc_cnt,
                "total_change_count": tot_cnt,
                "human_accepted": human_acc,
                "java_code": whole_java,
                "parity_results": dedup_parity,
            }
        )

    def _require_run(run_id: UUID) -> RunResponse:
        run = runs_store.get(run_id)
        if run is None:
            try:
                loaded, loaded_fixtures = _load_run_snapshots(run_id)
            except SQLAlchemyError as exc:
                raise _database_unavailable() from exc
            runs_store.update(loaded)
            run_fixtures_store.update(loaded_fixtures)
            run = loaded.get(run_id)
        if run is None:
            raise APIError(status_code=404, code="RUN_NOT_FOUND", message=f"Run '{run_id}' not found.")
        return _normalize_run(run)

    def _database_unavailable() -> APIError:
        logger.exception("Saved runs could not be read")
        return APIError(
            status_code=503,
            code="DATABASE_UNAVAILABLE",
            message="Saved runs could not be read from the database.",
            retryable=True,
        )

    def _save_run(run: RunResponse, fixtures: list[CanonicalFixture] | None = None) -> None:
        runs_store[run.run_id] = run
        if fixtures is not None:
            run_fixtures_store[run.run_id] = fixtures
        _persist_run_snapshot(run, run_fixtures_store.get(run.run_id, []))

    def _gemini_for(api_key: str | None) -> GeminiClient:
        """The client for one request. A visitor's key is used for that request only and never saved."""
        key = (api_key or "").strip()
        if key:
            if not _API_KEY_RE.match(key):
                raise APIError(422, "INVALID_API_KEY_FORMAT", "That does not look like a Gemini API key.")
            return active_gemini.with_api_key(key)
        if user_key_required():
            raise APIError(
                422,
                "GEMINI_API_KEY_REQUIRED",
                "This site has no Gemini key of its own. Add your key to start a live run.",
            )
        return active_gemini

    def _fail_run(run: RunResponse, code: str, message: str, gemini: GeminiClient | None = None) -> None:
        """Leave evidence of a failed run: a run_failed C8 event and status=failed.

        Problems here are logged, never raised, so the caller still reports the original error.
        """
        run = runs_store.get(run.run_id, run)  # carries the rules if Stage 1 finished
        usage = [e for e in (gemini or active_gemini).ledger if e.run_id == str(run.run_id)]
        update: dict[str, Any] = {"status": RunStatus.FAILED, "updated_at": datetime.now(timezone.utc)}
        if usage:
            update["token_ledger"] = usage
        try:
            _ensure_sqlite_tables()
            ev = append_event(
                str(run.run_id),
                "run_failed",
                {
                    "module": run.module,
                    "error_code": code,
                    "message": message[:500],
                    "token_ledger": [e.model_dump(mode="json") for e in usage],
                },
            )
            update.update(audit_head_hash=ev.event_hash, audit_event_count=(ev.seq or 0) + 1)
        except Exception:
            logger.exception("Could not record the failure of run %s in the audit chain", run.run_id)
        try:
            _save_run(run.model_copy(update=update))
        except APIError:
            pass  # _persist_run_snapshot already logged it

    def _fail_interrupted_runs() -> None:
        """A run still marked running at startup was cut off by the previous shutdown."""
        for run in list(runs_store.values()):
            if run.status == RunStatus.RUNNING:
                _fail_run(run, "RUN_INTERRUPTED", "The backend stopped while this run was executing.")

    def _fixtures_for_reverify(run: RunResponse, change: ChangeUnit) -> list[CanonicalFixture]:
        """The inputs this change was verified against. Never substitutes other ones."""
        saved = run_fixtures_store.get(run.run_id)
        if saved:
            return saved
        wanted = {p.case_id for p in change.parity_results}
        try:
            canonical = {fx.case_id: fx for fx in load_module_cases(run.module, FIXTURES_DIR)}
        except FileNotFoundError:
            canonical = {}
        if not wanted or not wanted <= canonical.keys():
            raise APIError(
                status_code=422,
                code="FIXTURES_UNAVAILABLE",
                message="The inputs this change was verified against were not saved, so an edit cannot be "
                "re-verified. Start a new run instead.",
            )
        return [canonical[case_id] for case_id in sorted(wanted)]

    @application.exception_handler(APIError)
    async def handle_api_error(_request: Request, exc: APIError) -> JSONResponse:
        return _error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            attempt=exc.attempt,
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_response(
            status_code=422,
            code="VALIDATION_ERROR",
            message=str(exc),
            retryable=False,
            attempt=1,
        )

    @application.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return _error_response(
            status_code=exc.status_code,
            code="HTTP_ERROR",
            message=str(exc.detail),
            retryable=False,
            attempt=1,
        )

    @application.get("/api/health", response_model=HealthResponse, tags=["system"])
    def get_health() -> HealthResponse:
        """Always 200 while the API is up; status is "degraded" when a dependency is not usable."""
        services = {
            "api": "ok",
            "database": _database_status(),
            "sandbox_cobol": active_sandbox.health("cobol"),
            "sandbox_java": active_sandbox.health("java"),
        }
        degraded = any(state not in {"ok", "busy"} for state in services.values())
        # Saved runs stay readable without a model, so a missing key does not degrade the service.
        if user_key_required():
            services["gemini"] = "user_key"
        else:
            services["gemini"] = "configured" if gemini_configured() else "not_configured"
        return HealthResponse(
            status="degraded" if degraded else "ok",
            app_env=_get_app_env(),
            version="0.1.0",
            services=services,
        )

    @application.post(
        "/api/gemini-key/check",
        response_model=KeyCheckResponse,
        responses={422: {"model": ErrorEnvelope}, 502: {"model": ErrorEnvelope}},
        tags=["system"],
    )
    def check_gemini_key(
        x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-Api-Key"),
    ) -> KeyCheckResponse:
        """Ask Google whether a visitor's key works. Makes no paid call and saves nothing."""
        if not (x_gemini_api_key or "").strip():
            raise APIError(422, "GEMINI_API_KEY_REQUIRED", "Send the key to check in X-Gemini-Api-Key.")
        try:
            _gemini_for(x_gemini_api_key).check_key()
        except GeminiClientError as exc:
            status = 422 if exc.code == "GEMINI_KEY_REJECTED" else 502
            raise APIError(status, exc.code, exc.message, retryable=exc.retryable) from None
        return KeyCheckResponse(valid=True)

    @application.post(
        "/api/runs",
        response_model=RunResponse,
        status_code=201,
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
        tags=["runs"],
    )
    def create_run(payload: CreateRunRequest) -> RunResponse:
        module_name = payload.module.strip().upper()
        if payload.baseline != "B2":
            raise APIError(
                status_code=422,
                code="UNSUPPORTED_BASELINE_ARM",
                message=(
                    f"Live web runs execute the B2 CodeVouch pipeline only; arm '{payload.baseline}' "
                    "cannot be run as a label on B2. Use `python -m eval.run_benchmark --live --arms B0 B1 B2` "
                    "for genuine multi-arm baseline runs."
                ),
            )
        if not _MODULE_NAME_RE.match(module_name):
            raise APIError(
                status_code=422,
                code="INVALID_MODULE_NAME",
                message=f"Invalid module name: '{payload.module}'.",
            )

        cbl_path = SAMPLES_DIR / f"{module_name}.cbl"
        if not cbl_path.is_file():
            raise APIError(
                status_code=404,
                code="MODULE_NOT_FOUND",
                message=f"Module '{module_name}.cbl' not found in samples.",
            )

        now = datetime.now(timezone.utc)
        run = RunResponse(
            run_id=uuid4(),
            module=module_name,
            status=RunStatus.PENDING,
            baseline=payload.baseline,
            created_at=now,
            updated_at=now,
        )
        _save_run(run, [])
        return run

    @application.get("/api/runs", response_model=list[RunResponse], tags=["runs"])
    def list_runs() -> list[RunResponse]:
        try:
            persisted, persisted_fixtures = _load_run_snapshots()
        except SQLAlchemyError as exc:
            raise _database_unavailable() from exc
        runs_store.update(persisted)
        run_fixtures_store.update(persisted_fixtures)
        return [_normalize_run(r) for r in runs_store.values()]

    @application.get(
        "/api/runs/{run_id}",
        response_model=RunResponse,
        responses={404: {"model": ErrorEnvelope}},
        tags=["runs"],
    )
    def get_run(run_id: UUID) -> RunResponse:
        return _require_run(run_id)

    @application.post(
        "/api/runs/{run_id}/execute",
        response_model=RunExecuteResponse,
        responses={
            404: {"model": ErrorEnvelope},
            409: {"model": ErrorEnvelope},
            422: {"model": ErrorEnvelope},
            502: {"model": ErrorEnvelope},
        },
        tags=["runs"],
    )
    def execute_run(
        run_id: UUID,
        payload: RunExecuteRequest | None = Body(default=None),
        x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-Api-Key"),
    ) -> RunExecuteResponse:
        gemini = _gemini_for(x_gemini_api_key)
        run = _require_run(run_id)
        with state_lock:
            run = runs_store.get(run_id, run)
            if run_id in executing:
                raise APIError(409, "RUN_IN_PROGRESS", f"Run '{run_id}' is already executing.")
            if run.status == RunStatus.COMPLETED:
                # Executing again would replace reviewed code and its evidence.
                raise APIError(409, "RUN_ALREADY_COMPLETED", f"Run '{run_id}' is complete. Create a new run instead.")
            executing.add(run_id)
        try:
            run = run.model_copy(update={"status": RunStatus.RUNNING, "updated_at": datetime.now(timezone.utc)})
            # Saved before the first model call, so an unusable database fails the run before it costs anything.
            _save_run(run)
            return _run_pipeline(run, payload, gemini)
        except APIError as exc:
            _fail_run(run, exc.code, exc.message, gemini)
            raise
        except (GeminiClientError, SandboxClientError) as exc:
            _fail_run(run, exc.code, exc.message, gemini)
            raise APIError(
                status_code=502,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
                attempt=getattr(exc, "attempt", 1),
            ) from exc
        except (Stage1Error, Stage2Error, Stage3Error) as exc:
            _fail_run(run, exc.code, exc.message, gemini)
            raise APIError(
                status_code=422,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
            ) from exc
        except Exception as exc:
            logger.exception("Run %s failed unexpectedly", run_id)
            _fail_run(run, "INTERNAL_ERROR", type(exc).__name__, gemini)
            raise APIError(
                status_code=500,
                code="INTERNAL_ERROR",
                message="The run failed unexpectedly. The backend log has the details.",
            ) from exc
        finally:
            with state_lock:
                executing.discard(run_id)

    def _run_pipeline(
        run: RunResponse, payload: RunExecuteRequest | None, gemini: GeminiClient
    ) -> RunExecuteResponse:
        """Stages 1-3, then the audit events, artifacts and saved run."""
        run_id = run.run_id
        if payload and payload.fixtures:
            fixtures = payload.fixtures
        else:
            try:
                fixtures = load_module_cases(run.module, FIXTURES_DIR)
            except FileNotFoundError as exc:
                raise APIError(422, "FIXTURES_MISSING", f"No test inputs are registered for {run.module}.") from exc
        run_fixtures_store[run_id] = fixtures
        run_id_str = str(run_id)

        enable_repair = bool(payload and payload.enable_repair)
        compare_legacy = payload.compare_legacy if payload is not None else True
        stage2_outcome: Stage2Outcome | None = None
        stage1_outcome = extract_rules_detailed(
            module=run.module,
            run_id=run_id_str,
            gemini_client=gemini,
            samples_dir=SAMPLES_DIR,
        )
        rules = stage1_outcome.rules
        stage1_ledger = stage1_outcome.ledger_entry
        # Saved stage by stage, so a later failure does not lose evidence that was already paid for.
        _save_run(run.model_copy(update={"rules": rules}))
        persist_stage_evidence(run_id=run_id_str, rules=rules, stage2_outcome=None, repo_root=REPO_ROOT)

        # C15: Stage 2 characterizes the repair split only; held-out inputs never reach a prompt
        # before Stage 3 has finished.
        stage2_fixtures = [fx for fx in fixtures if fx.split == FixtureSplit.REPAIR]
        generate_stage2_inputs = bool(payload and payload.generate_stage2_inputs)
        if compare_legacy and stage2_fixtures:
            stage2_outcome = validate_rules_against_cobol(
                module=run.module,
                rules=rules,
                fixtures=stage2_fixtures,
                sandbox_client=active_sandbox,
                gemini_client=gemini,
                samples_dir=SAMPLES_DIR,
                fixtures_dir=FIXTURES_DIR,
                run_id=run_id_str,
                enforce_repair_only=True,
                generate_inputs=generate_stage2_inputs,
            )
            if stage2_outcome.generated_fixtures:
                existing_ids = {fx.case_id for fx in fixtures}
                fixtures = list(fixtures) + [
                    fx for fx in stage2_outcome.generated_fixtures if fx.case_id not in existing_ids
                ]
                run_fixtures_store[run_id] = fixtures

            persist_stage_evidence(
                run_id=run_id_str, rules=rules, stage2_outcome=stage2_outcome, repo_root=REPO_ROOT
            )

        stage2_context = format_stage2_counterexamples(stage2_outcome) if stage2_outcome is not None else ""
        stage3_outcome = translate_and_verify_detailed(
            module=run.module,
            run_id=run_id_str,
            rules=rules,
            fixtures=fixtures,
            gemini_client=gemini,
            sandbox_client=active_sandbox,
            samples_dir=SAMPLES_DIR,
            compare_legacy=compare_legacy,
            enable_repair=enable_repair,
            fixtures_dir=FIXTURES_DIR,
            split_manifest=(
                stage2_outcome.generated_split_manifest if stage2_outcome is not None else None
            ),
            stage2_context=stage2_context,
        )
        changes = stage3_outcome.changes
        stage3_ledger = stage3_outcome.ledger_entry

        _ensure_sqlite_tables()
        ev_last = append_event(
            run_id_str,
            "stage1_completed",
            {
                "module": run.module,
                "rule_count": len(rules),
                "injection_flags": [f.model_dump(mode="json") for f in stage1_outcome.injection_flags],
                "evidence_hash_algorithm": EVIDENCE_HASH_ALGORITHM,
                "rules_sha256": rules_digest(rules),
                "cobol_source_sha256": module_source_digest(run.module, SAMPLES_DIR),
                "model": stage1_ledger.model,
                "served_model": stage1_ledger.served_model,
            },
        )
        if stage2_outcome is not None:
            ev_last = append_event(
                run_id_str,
                "stage2_completed",
                {
                    "module": run.module,
                    "fixture_count": stage2_outcome.total_cases,
                    "passed_cases": stage2_outcome.passed_cases,
                    "failed_cases": stage2_outcome.failed_cases,
                    "pass_rate": str(stage2_outcome.rule_validation_pass_rate),
                    "mismatch_count": stage2_outcome.mismatch_count,
                    "statement_coverage": str(stage2_outcome.coverage.statement_coverage),
                    "paragraph_coverage": str(stage2_outcome.coverage.paragraph_coverage),
                    "mismatch_flags": [f.model_dump(mode="json") for f in stage2_outcome.mismatch_flags],
                    "uncovered_paragraphs": list(stage2_outcome.coverage.uncovered_paragraphs),
                    "unverified_rule_ids": [
                        rb.rule_id
                        for rb in stage2_outcome.rule_breakdown
                        if rb.failed_cases > 0 or rb.tested_cases == 0
                    ],
                    "case_ids": [c.case_id for c in stage2_outcome.case_results],
                    "generated_fixture_count": len(stage2_outcome.generated_fixtures),
                    "generated_case_ids": [fx.case_id for fx in stage2_outcome.generated_fixtures],
                    "generated_origins": sorted({fx.origin.value for fx in stage2_outcome.generated_fixtures}),
                    "case_results_sha256": sha256_canonical(
                        [c.model_dump(mode="json") for c in stage2_outcome.case_results]
                    ),
                },
            )
        whole_java = stage3_outcome.java_code or "".join(ch.java_code for ch in changes)
        ev_last = append_event(
            run_id_str,
            "stage3_completed",
            {
                "module": run.module,
                "change_count": len(changes),
                "evidence_valid": all(c.evidence_valid for c in changes),
                "repair_attempts": stage3_outcome.repair_attempts,
                "rollbacks": stage3_outcome.rollbacks,
                "repair_status": stage3_outcome.repair_status,
                "evidence_hash_algorithm": EVIDENCE_HASH_ALGORITHM,
                "whole_java_sha256": sha256_text(whole_java),
                "rules_sha256": rules_digest(rules),
                **fixture_evidence(fixtures, module=run.module, fixtures_dir=FIXTURES_DIR),
                "changes": [change_evidence(c) for c in changes],
                "model": stage3_ledger.model,
                "served_models": served_models([stage3_ledger, *stage3_outcome.repair_ledger_entries]),
                "repair_scores": [
                    {"attempt": a.attempt, "status": a.status, "passed": a.passed_count, "total": a.total_count}
                    for a in stage3_outcome.attempt_logs
                ],
            },
        )
        all_parity = dedupe_parity_results(changes)
        accepted_cnt = sum(1 for ch in changes if ch.state == ChangeReviewState.ACCEPTED)
        human_accepted = bool(changes) and accepted_cnt == len(changes)
        ledger_entries = [stage1_ledger]
        if stage2_outcome is not None and stage2_outcome.generation_ledger_entry is not None:
            ledger_entries.append(stage2_outcome.generation_ledger_entry)
        if stage2_outcome is not None and stage2_outcome.ledger_entry is not None:
            ledger_entries.append(stage2_outcome.ledger_entry)
        ledger_entries.append(stage3_ledger)
        ledger_entries.extend(stage3_outcome.repair_ledger_entries)

        persist_run_artifacts(
            run_id=run_id_str,
            module=run.module,
            rules=rules,
            stage2_outcome=stage2_outcome,
            stage3_outcome=stage3_outcome,
            token_ledger=ledger_entries,
            audit_head_hash=ev_last.event_hash,
            repo_root=REPO_ROOT,
            samples_dir=SAMPLES_DIR,
        )

        updated_run = run.model_copy(
            update={
                "status": RunStatus.COMPLETED,
                "updated_at": datetime.now(timezone.utc),
                "rules": rules,
                "changes": changes,
                "parity_results": all_parity,
                "repair_attempts": stage3_outcome.repair_attempts,
                "token_ledger": ledger_entries,
                "audit_head_hash": ev_last.event_hash,
                "audit_event_count": (ev_last.seq + 1) if ev_last.seq is not None else run.audit_event_count + len(ledger_entries),
                "java_code": whole_java,
                "unlinked_rule_ids": stage3_outcome.unlinked_rule_ids,
                "human_accepted": human_accepted,
                "accepted_change_count": accepted_cnt,
                "total_change_count": len(changes),
            }
        )
        _save_run(updated_run, fixtures)
        return RunExecuteResponse(run=updated_run, rules=rules, changes=changes)

    @application.get(
        "/api/runs/{run_id}/changes",
        response_model=ChangeListResponse,
        responses={404: {"model": ErrorEnvelope}},
        tags=["changes"],
    )
    def list_run_changes(run_id: UUID) -> ChangeListResponse:
        run = _require_run(run_id)
        return ChangeListResponse(run_id=str(run_id), changes=run.changes)

    @application.post(
        "/api/runs/{run_id}/changes/{change_id}/review",
        response_model=ChangeReviewResponse,
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}, 502: {"model": ErrorEnvelope}},
        tags=["changes"],
    )
    def review_change(
        run_id: UUID,
        change_id: str,
        payload: ChangeReviewRequest,
    ) -> ChangeReviewResponse:
        """Record one reviewer decision. A later decision may replace an earlier one; the chain keeps both."""
        with review_lock:
            return _review_change(run_id, change_id, payload)

    def _review_change(run_id: UUID, change_id: str, payload: ChangeReviewRequest) -> ChangeReviewResponse:
        run = _require_run(run_id)
        idx = next((i for i, c in enumerate(run.changes) if c.change_id == change_id), None)
        if idx is None:
            raise APIError(
                status_code=404,
                code="CHANGE_NOT_FOUND",
                message=f"Change '{change_id}' not found on run '{run_id}'.",
            )

        change = run.changes[idx]
        whole_before = run.java_code or "".join(c.java_code for c in run.changes)
        previous_java_sha256 = sha256_text(whole_before)
        reverify_triggered = False
        invalidated_change_ids: list[str] = []
        new_changes = list(run.changes)
        whole_after = whole_before

        if payload.action == ReviewAction.ACCEPT:
            if not change.evidence_valid and not (payload.reason and payload.reason.strip()):
                raise APIError(
                    status_code=422,
                    code="REASON_REQUIRED_FOR_UNVERIFIED_ACCEPT",
                    message="Accepting unverified output requires a non-empty typed reason.",
                )
            updated_change = change.model_copy(
                update={
                    "state": ChangeReviewState.ACCEPTED,
                    "review_reason": payload.reason.strip() if payload.reason else None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            new_changes[idx] = updated_change
        elif payload.action == ReviewAction.EDIT:
            if not (payload.edited_code and payload.edited_code.strip()):
                raise APIError(
                    status_code=422,
                    code="EDITED_CODE_REQUIRED",
                    message="edited_code must be non-empty when action is 'edit'.",
                )
            reverify_triggered = True
            fixtures = _fixtures_for_reverify(run, change)
            java_file = f"{change.java_class or run.module}.java"
            rebuilt_whole, positioned_units = recompute_units_after_edit(
                run.changes, change_id, payload.edited_code, java_file
            )
            try:
                reverified_whole, _passed = reverify_change(
                    change=change,
                    edited_code=rebuilt_whole,
                    fixtures=fixtures,
                    sandbox_client=active_sandbox,
                    compare_legacy=True,
                )
            except SandboxClientError as exc:
                raise APIError(
                    status_code=502,
                    code=exc.code,
                    message=exc.message,
                    retryable=exc.retryable,
                ) from exc

            whole_after = rebuilt_whole
            linked_parity = [
                p.model_copy(update={"diffs": [link_diff_to_java_unit(d, positioned_units) for d in p.diffs]})
                for p in reverified_whole.parity_results
            ]
            now_iso = datetime.now(timezone.utc).isoformat()
            # Keep unit IDs stable: edited unit holds edited_code; other non-rejected units become rechecked.
            rebuilt_units: list[ChangeUnit] = []
            for u in positioned_units:
                if u.change_id == change_id:
                    rebuilt_units.append(
                        u.model_copy(
                            update={
                                "state": ChangeReviewState.RECHECKED,
                                "parity_results": linked_parity,
                                "evidence_valid": reverified_whole.evidence_valid,
                                "review_reason": payload.reason.strip() if payload.reason and payload.reason.strip() else u.review_reason,
                                "updated_at": now_iso,
                            }
                        )
                    )
                else:
                    new_state = u.state
                    if u.state in (ChangeReviewState.ACCEPTED, ChangeReviewState.CHECKED):
                        new_state = ChangeReviewState.RECHECKED
                        invalidated_change_ids.append(u.change_id)
                    rebuilt_units.append(
                        u.model_copy(
                            update={
                                "state": new_state,
                                "parity_results": linked_parity,
                                "evidence_valid": reverified_whole.evidence_valid,
                                "updated_at": now_iso,
                            }
                        )
                    )
            new_changes = rebuilt_units
            updated_change = new_changes[idx]
        else:
            updated_change = change.model_copy(
                update={
                    "state": ChangeReviewState.REJECTED,
                    "review_reason": payload.reason.strip() if payload.reason else None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            new_changes[idx] = updated_change

        all_parity = dedupe_parity_results(new_changes)

        accepted_cnt = sum(1 for ch in new_changes if ch.state == ChangeReviewState.ACCEPTED)
        human_accepted = bool(new_changes) and accepted_cnt == len(new_changes)

        _ensure_sqlite_tables()
        ev = append_event(
            str(run_id),
            f"change_{payload.action.value}",
            {
                "change_id": change_id,
                "java_lines": updated_change.java_lines.model_dump(mode="json") if updated_change.java_lines else None,
                "mapping_basis": updated_change.mapping_basis,
                "state": updated_change.state.value,
                "evidence_valid": updated_change.evidence_valid,
                "reverify_triggered": reverify_triggered,
                "reason": updated_change.review_reason or "",
                "evidence_hash_algorithm": EVIDENCE_HASH_ALGORITHM,
                "previous_java_sha256": previous_java_sha256,
                "new_java_sha256": sha256_text(whole_after),
                "invalidated_change_ids": invalidated_change_ids,
                **change_evidence(updated_change),
            },
        )
        new_head = ev.event_hash
        new_count = (ev.seq + 1) if ev.seq is not None else run.audit_event_count + 1

        persisted_run = run.model_copy(
            update={
                "changes": new_changes,
                "parity_results": all_parity,
                "java_code": whole_after,
                "human_accepted": human_accepted,
                "accepted_change_count": accepted_cnt,
                "total_change_count": len(new_changes),
                "updated_at": datetime.now(timezone.utc),
                "audit_head_hash": new_head,
                "audit_event_count": new_count,
            }
        )
        _save_run(persisted_run)
        return ChangeReviewResponse(
            change=updated_change,
            reverify_triggered=reverify_triggered,
            audit_head_hash=new_head,
            audit_event_count=new_count,
            changes=new_changes,
            java_code=whole_after,
            unlinked_rule_ids=run.unlinked_rule_ids,
            human_accepted=human_accepted,
            accepted_change_count=accepted_cnt,
            total_change_count=len(new_changes),
        )

    @application.get("/api/manual-checks", tags=["eval"])
    async def list_manual_checks() -> list[dict[str, Any]]:
        manual_dir = REPO_ROOT / "reports" / "manual_checks"
        if not manual_dir.is_dir():
            return []
        records: list[dict[str, Any]] = []
        for p in sorted(manual_dir.glob("*_n1*.json")):
            try:
                records.append(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                continue
        return records

    @application.get("/dev-ui", include_in_schema=False)
    async def get_dev_ui() -> HTMLResponse:
        if os.getenv("APP_ENV", "dev").strip().lower() != "dev":
            raise APIError(
                status_code=404,
                code="DEV_UI_DISABLED",
                message="/dev-ui is only available when APP_ENV=dev.",
            )
        if not DEV_UI_PATH.is_file():
            raise APIError(
                status_code=404,
                code="DEV_UI_MISSING",
                message="dev_ui.html not found.",
            )
        return HTMLResponse(content=DEV_UI_PATH.read_text(encoding="utf-8"))

    return application


app = create_app()
