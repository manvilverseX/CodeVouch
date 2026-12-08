"""FastAPI application entrypoint for CodeVouch."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from backend.core.contracts import (
    AppEnv,
    CreateRunRequest,
    ErrorDetail,
    ErrorEnvelope,
    HealthResponse,
    RunResponse,
    RunStatus,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = REPO_ROOT / "samples" / "cobol-banking-masterclass"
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


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title="CodeVouch API",
        version="0.1.0",
        description="Evidence-driven legacy COBOL modernization and verification API.",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    runs_store: dict[UUID, RunResponse] = {}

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
        runs_store[run.run_id] = run
        return run

    @application.get("/api/runs", response_model=list[RunResponse], tags=["runs"])
    async def list_runs() -> list[RunResponse]:
        return list(runs_store.values())

    @application.get(
        "/api/runs/{run_id}",
        response_model=RunResponse,
        responses={404: {"model": ErrorEnvelope}},
        tags=["runs"],
    )
    async def get_run(run_id: UUID) -> RunResponse:
        run = runs_store.get(run_id)
        if run is None:
            raise APIError(
                status_code=404,
                code="RUN_NOT_FOUND",
                message=f"Run '{run_id}' not found.",
            )
        return run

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
