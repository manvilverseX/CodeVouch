"""FastAPI application entrypoint for CodeVouch."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import inspect, text

from backend.audit.db import AuditBase, get_engine, resolve_database_url
from backend.audit.ledger import append_event
from backend.audit.router import register_audit_routes
from backend.core.contracts import (
    AppEnv,
    CanonicalFixture,
    ChangeListResponse,
    ChangeReviewRequest,
    ChangeReviewResponse,
    ChangeReviewState,
    CreateRunRequest,
    ErrorDetail,
    ErrorEnvelope,
    FixtureOrigin,
    FixtureSplit,
    HealthResponse,
    ReviewAction,
    RunExecuteRequest,
    RunExecuteResponse,
    RunResponse,
    RunStatus,
)
from backend.core.evidence import (
    EVIDENCE_HASH_ALGORITHM,
    change_evidence,
    fixture_evidence,
    module_source_digest,
    persist_run_artifacts,
    rules_digest,
    sha256_canonical,
    sha256_text,
)
from backend.core.gemini_client import GeminiClient, GeminiClientError
from backend.core.sandbox_client import SandboxClient, SandboxClientError
from backend.stages.stage1_rules import Stage1Error, extract_rules_detailed
from backend.stages.stage2_tests import (
    Stage2Error,
    Stage2Outcome,
    format_stage2_counterexamples,
    load_module_cases,
    validate_rules_against_cobol,
)
from backend.stages.stage3_translate import Stage3Error, reverify_change, translate_and_verify_detailed

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
FIXTURES_DIR = REPO_ROOT / "fixtures"
DEV_UI_PATH = Path(__file__).resolve().parent / "dev_ui.html"

_MODULE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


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


def _ensure_sqlite_audit_table() -> None:
    """Create audit_events automatically on local SQLite when Alembic has not yet run."""
    url = resolve_database_url()
    if url.startswith("sqlite"):
        engine = get_engine(url)
        if not inspect(engine).has_table("audit_events"):
            AuditBase.metadata.create_all(bind=engine)


def _ensure_run_snapshots_table():
    """Ensure lightweight ANSI SQL persistence table for runs + fixtures exists on audit DB."""
    engine = get_engine()
    if not inspect(engine).has_table("run_snapshots"):
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE IF NOT EXISTS run_snapshots ("
                    "run_id VARCHAR(64) PRIMARY KEY, "
                    "run_json TEXT NOT NULL, "
                    "fixtures_json TEXT NOT NULL, "
                    "updated_at VARCHAR(64) NOT NULL"
                    ")"
                )
            )
    return engine


def _persist_run_snapshot(run: RunResponse, fixtures: list[CanonicalFixture]) -> None:
    try:
        engine = _ensure_run_snapshots_table()
        run_id_str = str(run.run_id)
        run_payload = run.model_dump_json()
        fixtures_payload = json.dumps([fx.model_dump(mode="json") for fx in fixtures])
        updated_str = run.updated_at.isoformat()
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM run_snapshots WHERE run_id = :run_id"), {"run_id": run_id_str})
            conn.execute(
                text(
                    "INSERT INTO run_snapshots (run_id, run_json, fixtures_json, updated_at) "
                    "VALUES (:run_id, :run_json, :fixtures_json, :updated_at)"
                ),
                {
                    "run_id": run_id_str,
                    "run_json": run_payload,
                    "fixtures_json": fixtures_payload,
                    "updated_at": updated_str,
                },
            )
    except Exception:
        pass


def _load_all_run_snapshots() -> tuple[dict[UUID, RunResponse], dict[UUID, list[CanonicalFixture]]]:
    runs: dict[UUID, RunResponse] = {}
    fixtures_map: dict[UUID, list[CanonicalFixture]] = {}
    try:
        engine = _ensure_run_snapshots_table()
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT run_id, run_json, fixtures_json FROM run_snapshots ORDER BY updated_at ASC")
            ).fetchall()
        for rid_raw, run_json, fixtures_json in rows:
            try:
                rid = UUID(str(rid_raw))
                runs[rid] = RunResponse.model_validate_json(run_json)
                raw_fx = json.loads(fixtures_json) if fixtures_json else []
                fixtures_map[rid] = [CanonicalFixture.model_validate(item) for item in raw_fx]
            except Exception:
                continue
    except Exception:
        pass
    return runs, fixtures_map


def _load_single_run_snapshot(run_id: UUID) -> tuple[RunResponse | None, list[CanonicalFixture] | None]:
    try:
        engine = _ensure_run_snapshots_table()
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT run_json, fixtures_json FROM run_snapshots WHERE run_id = :run_id"),
                {"run_id": str(run_id)},
            ).fetchone()
        if row is None:
            return None, None
        run_obj = RunResponse.model_validate_json(row[0])
        raw_fx = json.loads(row[1]) if row[1] else []
        fx_list = [CanonicalFixture.model_validate(item) for item in raw_fx]
        return run_obj, fx_list
    except Exception:
        return None, None


def _record_run_failure(run_id: str, module: str, code: str, message: str) -> None:
    """Append a run_failed C8 event so failed runs leave evidence too. Never masks the original error."""
    try:
        _ensure_sqlite_audit_table()
        append_event(run_id, "run_failed", {"module": module, "error_code": code, "message": message[:500]})
    except Exception:
        pass


def _default_fixtures_for_module(module: str) -> list[CanonicalFixture]:
    module_upper = module.strip().upper()
    if module_upper == "VALENGN":
        return [
            CanonicalFixture(
                case_id="VALENGN-0001",
                module="VALENGN",
                split=FixtureSplit.REPAIR,
                as_of_date="20260329",
                origin=FixtureOrigin.MANUAL,
                inputs={
                    "function_code": "VDAT",
                    "input_data": "20240229".ljust(80),
                },
            )
        ]
    return [
        CanonicalFixture(
            case_id=f"{module_upper}-0001",
            module=module_upper,
            split=FixtureSplit.REPAIR,
            as_of_date="20260329",
            origin=FixtureOrigin.MANUAL,
            inputs={
                "accounts": [
                    {
                        "ACCT-NUMBER": "BNKA000100000011",
                        "ACCT-CURRENT-BAL": "12345.67",
                    }
                ]
            },
        )
    ]


def create_app(
    *,
    gemini_client: GeminiClient | None = None,
    sandbox_client: SandboxClient | None = None,
) -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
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
    active_sandbox = sandbox_client or SandboxClient()

    runs_store, run_fixtures_store = _load_all_run_snapshots()

    def _get_persisted_run(run_id: UUID) -> RunResponse | None:
        run = runs_store.get(run_id)
        if run is not None:
            return run
        loaded_run, loaded_fx = _load_single_run_snapshot(run_id)
        if loaded_run is not None:
            runs_store[run_id] = loaded_run
            if loaded_fx is not None:
                run_fixtures_store[run_id] = loaded_fx
        return loaded_run

    def _save_persisted_run(run: RunResponse, fixtures: list[CanonicalFixture] | None = None) -> None:
        runs_store[run.run_id] = run
        if fixtures is not None:
            run_fixtures_store[run.run_id] = fixtures
        active_fx = run_fixtures_store.get(run.run_id, [])
        _persist_run_snapshot(run, active_fx)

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
    async def get_health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            app_env=_get_app_env(),
            version="0.1.0",
            services={"api": "ok"},
        )

    @application.post(
        "/api/runs",
        response_model=RunResponse,
        status_code=201,
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}},
        tags=["runs"],
    )
    async def create_run(payload: CreateRunRequest) -> RunResponse:
        module_name = payload.module.strip().upper()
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
        _save_persisted_run(run, [])
        return run

    @application.get("/api/runs", response_model=list[RunResponse], tags=["runs"])
    async def list_runs() -> list[RunResponse]:
        persisted, _fx = _load_all_run_snapshots()
        if persisted:
            runs_store.update(persisted)
        return list(runs_store.values())

    @application.get(
        "/api/runs/{run_id}",
        response_model=RunResponse,
        responses={404: {"model": ErrorEnvelope}},
        tags=["runs"],
    )
    async def get_run(run_id: UUID) -> RunResponse:
        run = _get_persisted_run(run_id)
        if run is None:
            raise APIError(
                status_code=404,
                code="RUN_NOT_FOUND",
                message=f"Run '{run_id}' not found.",
            )
        return run

    @application.post(
        "/api/runs/{run_id}/execute",
        response_model=RunExecuteResponse,
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}, 502: {"model": ErrorEnvelope}},
        tags=["runs"],
    )
    async def execute_run(
        run_id: UUID,
        payload: RunExecuteRequest | None = Body(default=None),
    ) -> RunExecuteResponse:
        run = _get_persisted_run(run_id)
        if run is None:
            raise APIError(
                status_code=404,
                code="RUN_NOT_FOUND",
                message=f"Run '{run_id}' not found.",
            )

        canonical_loaded = False
        if payload and payload.fixtures:
            fixtures = payload.fixtures
        else:
            try:
                fixtures = load_module_cases(run.module, FIXTURES_DIR)
                canonical_loaded = True
            except FileNotFoundError:
                fixtures = _default_fixtures_for_module(run.module)
        run_fixtures_store[run_id] = fixtures
        run_id_str = str(run_id)

        enable_repair = bool(payload and payload.enable_repair)
        compare_legacy = payload.compare_legacy if payload is not None else True
        stage2_outcome: Stage2Outcome | None = None
        try:
            stage1_outcome = extract_rules_detailed(
                module=run.module,
                run_id=run_id_str,
                gemini_client=active_gemini,
                samples_dir=SAMPLES_DIR,
            )
            rules = stage1_outcome.rules
            stage1_ledger = stage1_outcome.ledger_entry

            # C15: Stage 2 characterizes the repair split only; held-out inputs never reach a prompt
            # before Stage 3 has finished.
            stage2_fixtures = [fx for fx in fixtures if fx.split == FixtureSplit.REPAIR]
            generate_stage2_inputs = bool(payload and payload.generate_stage2_inputs)
            if (
                compare_legacy
                and stage2_fixtures
                and (canonical_loaded or (payload and payload.fixtures))
            ):
                stage2_outcome = validate_rules_against_cobol(
                    module=run.module,
                    rules=rules,
                    fixtures=stage2_fixtures,
                    sandbox_client=active_sandbox,
                    gemini_client=active_gemini,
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

            stage2_context = format_stage2_counterexamples(stage2_outcome) if stage2_outcome is not None else ""
            stage3_outcome = translate_and_verify_detailed(
                module=run.module,
                run_id=run_id_str,
                rules=rules,
                fixtures=fixtures,
                gemini_client=active_gemini,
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
        except GeminiClientError as exc:
            _record_run_failure(run_id_str, run.module, exc.code, exc.message)
            raise APIError(
                status_code=502,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
                attempt=exc.attempt,
            ) from exc
        except SandboxClientError as exc:
            _record_run_failure(run_id_str, run.module, exc.code, exc.message)
            raise APIError(
                status_code=502,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
            ) from exc
        except (Stage1Error, Stage2Error, Stage3Error) as exc:
            _record_run_failure(run_id_str, run.module, exc.code, exc.message)
            raise APIError(
                status_code=422,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
            ) from exc

        _ensure_sqlite_audit_table()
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
                "rules_sha256": rules_digest(rules),
                **fixture_evidence(fixtures, module=run.module, fixtures_dir=FIXTURES_DIR),
                "changes": [change_evidence(c) for c in changes],
                "model": stage3_ledger.model,
            },
        )
        all_parity = [p for ch in changes for p in ch.parity_results]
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
            }
        )
        _save_persisted_run(updated_run, fixtures)
        return RunExecuteResponse(run=updated_run, rules=rules, changes=changes)

    @application.get(
        "/api/runs/{run_id}/changes",
        response_model=ChangeListResponse,
        responses={404: {"model": ErrorEnvelope}},
        tags=["changes"],
    )
    async def list_run_changes(run_id: UUID) -> ChangeListResponse:
        run = _get_persisted_run(run_id)
        if run is None:
            raise APIError(
                status_code=404,
                code="RUN_NOT_FOUND",
                message=f"Run '{run_id}' not found.",
            )
        return ChangeListResponse(run_id=str(run_id), changes=run.changes)

    @application.post(
        "/api/runs/{run_id}/changes/{change_id}/review",
        response_model=ChangeReviewResponse,
        responses={404: {"model": ErrorEnvelope}, 422: {"model": ErrorEnvelope}, 502: {"model": ErrorEnvelope}},
        tags=["changes"],
    )
    async def review_change(
        run_id: UUID,
        change_id: str,
        payload: ChangeReviewRequest,
    ) -> ChangeReviewResponse:
        run = _get_persisted_run(run_id)
        if run is None:
            raise APIError(
                status_code=404,
                code="RUN_NOT_FOUND",
                message=f"Run '{run_id}' not found.",
            )

        idx = next((i for i, c in enumerate(run.changes) if c.change_id == change_id), None)
        if idx is None:
            raise APIError(
                status_code=404,
                code="CHANGE_NOT_FOUND",
                message=f"Change '{change_id}' not found on run '{run_id}'.",
            )

        change = run.changes[idx]
        # Taken before review: reverify_change edits the change object in place.
        previous_java_sha256 = sha256_text(change.java_code)
        reverify_triggered = False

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
        elif payload.action == ReviewAction.EDIT:
            if not (payload.edited_code and payload.edited_code.strip()):
                raise APIError(
                    status_code=422,
                    code="EDITED_CODE_REQUIRED",
                    message="edited_code must be non-empty when action is 'edit'.",
                )
            reverify_triggered = True
            fixtures = run_fixtures_store.get(run_id) or _default_fixtures_for_module(run.module)
            try:
                updated_change, _passed = reverify_change(
                    change=change,
                    edited_code=payload.edited_code,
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
            if payload.reason and payload.reason.strip():
                updated_change = updated_change.model_copy(update={"review_reason": payload.reason.strip()})
        else:
            updated_change = change.model_copy(
                update={
                    "state": ChangeReviewState.REJECTED,
                    "review_reason": payload.reason.strip() if payload.reason else None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )

        new_changes = list(run.changes)
        new_changes[idx] = updated_change
        all_parity = [p for ch in new_changes for p in ch.parity_results]

        _ensure_sqlite_audit_table()
        ev = append_event(
            str(run_id),
            f"change_{payload.action.value}",
            {
                "change_id": change_id,
                "state": updated_change.state.value,
                "evidence_valid": updated_change.evidence_valid,
                "reverify_triggered": reverify_triggered,
                "reason": updated_change.review_reason or "",
                "evidence_hash_algorithm": EVIDENCE_HASH_ALGORITHM,
                "previous_java_sha256": previous_java_sha256,
                **change_evidence(updated_change),
            },
        )
        new_head = ev.event_hash
        new_count = (ev.seq + 1) if ev.seq is not None else run.audit_event_count + 1

        persisted_run = run.model_copy(
            update={
                "changes": new_changes,
                "parity_results": all_parity,
                "updated_at": datetime.now(timezone.utc),
                "audit_head_hash": new_head,
                "audit_event_count": new_count,
            }
        )
        _save_persisted_run(persisted_run)
        return ChangeReviewResponse(
            change=updated_change,
            reverify_triggered=reverify_triggered,
            audit_head_hash=new_head,
            audit_event_count=new_count,
        )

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
