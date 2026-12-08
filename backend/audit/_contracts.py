"""Contract imports for backend.audit.

Imports directly from Manvil's backend.core.contracts when merged; provides an
exact field-compatible fallback ONLY when backend.core.contracts is absent.
"""

from __future__ import annotations

try:
    from backend.core.contracts import (  # type: ignore[import-not-found]
        AppEnv,
        AuditEvent,
        ContractModel,
        ErrorDetail,
        ErrorEnvelope,
        FaultMode,
    )
except ModuleNotFoundError as exc:
    if exc.name not in {"backend", "backend.core", "backend.core.contracts"}:
        raise
    from datetime import datetime
    from enum import Enum
    from typing import Any

    from pydantic import BaseModel, ConfigDict, Field

    class ContractModel(BaseModel):
        model_config = ConfigDict(extra="forbid", populate_by_name=True)

    class AppEnv(str, Enum):
        DEV = "dev"
        DEMO = "demo"

    class AuditEvent(ContractModel):
        seq: int | None = Field(default=None, ge=0)
        run_id: str | None = None
        event_type: str
        timestamp: datetime
        prev_hash: str
        event_hash: str
        payload: dict[str, Any] = Field(default_factory=dict)

    class ErrorDetail(ContractModel):
        code: str
        message: str
        retryable: bool = False
        attempt: int = Field(default=1, ge=1)

    class ErrorEnvelope(ContractModel):
        error: ErrorDetail

    class FaultMode(str, Enum):
        RATE_LIMIT_429X3 = "429x3"
        UNAVAILABLE_503X1 = "503x1"
        TIMEOUT = "timeout"
        BAD_JSON = "bad_json"
        PROMPT_INJECTION = "prompt_injection"

__all__ = [
    "AppEnv",
    "AuditEvent",
    "ContractModel",
    "ErrorDetail",
    "ErrorEnvelope",
    "FaultMode",
]
