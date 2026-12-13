"""C1 HTTP Sandbox Runner client for sandbox-cobol and sandbox-java."""

from __future__ import annotations

import os
import threading
from typing import Callable, Literal

import httpx

from backend.core.contracts import (
    SANDBOX_TIMEOUTS_S,
    SandboxRunRequest,
    SandboxRunResponse,
)

DEFAULT_SANDBOX_COBOL_URL = "http://sandbox-cobol:9001"
DEFAULT_SANDBOX_JAVA_URL = "http://sandbox-java:9002"

SandboxHandler = Callable[[Literal["cobol", "java"], SandboxRunRequest], SandboxRunResponse]


class SandboxClientError(Exception):
    """Raised when communicating with a sandbox runner fails."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class SandboxClient:
    """Client for C1 sandbox-cobol (9001) and sandbox-java (9002) runners."""

    def __init__(
        self,
        *,
        cobol_url: str | None = None,
        java_url: str | None = None,
        handler: SandboxHandler | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.cobol_url = (cobol_url or os.getenv("SANDBOX_COBOL_URL", DEFAULT_SANDBOX_COBOL_URL)).rstrip("/")
        self.java_url = (java_url or os.getenv("SANDBOX_JAVA_URL", DEFAULT_SANDBOX_JAVA_URL)).rstrip("/")
        self._handler = handler
        self._transport = transport
        # A runner does one job at a time. Waiting here keeps a queued job from using up its HTTP timeout.
        self._locks = {"cobol": threading.Lock(), "java": threading.Lock()}

    def _effective_timeout_s(self, req: SandboxRunRequest) -> int:
        max_for_kind = SANDBOX_TIMEOUTS_S[req.kind.value]
        return min(req.timeout_s, max_for_kind)

    def execute(self, target: Literal["cobol", "java"], req: SandboxRunRequest) -> SandboxRunResponse:
        """Send a C1 SandboxRunRequest to the selected sandbox target."""
        timeout_s = self._effective_timeout_s(req)
        normalized_req = req.model_copy(update={"timeout_s": timeout_s})

        if self._handler is not None:
            return self._handler(target, normalized_req)

        base_url = self.cobol_url if target == "cobol" else self.java_url
        endpoint = f"{base_url}/run"
        http_timeout = float(timeout_s) + 5.0

        try:
            with self._locks[target], httpx.Client(transport=self._transport, timeout=http_timeout) as client:
                resp = client.post(endpoint, json=normalized_req.model_dump(mode="json"))
                resp.raise_for_status()
                return SandboxRunResponse.model_validate(resp.json())
        except httpx.HTTPError as exc:
            raise SandboxClientError(
                code="SANDBOX_UNAVAILABLE",
                message=f"Sandbox '{target}' request to {endpoint} failed: {exc}",
                retryable=True,
            ) from exc

    def health(self, target: Literal["cobol", "java"], timeout_s: float = 2.0) -> str:
        """Report 'ok', 'degraded', 'busy' (reachable but occupied by a job) or 'unreachable'."""
        if self._handler is not None:
            return "ok"
        base_url = self.cobol_url if target == "cobol" else self.java_url
        try:
            with httpx.Client(transport=self._transport, timeout=timeout_s) as client:
                resp = client.get(f"{base_url}/health")
                resp.raise_for_status()
                return "ok" if resp.json().get("status") == "ok" else "degraded"
        except httpx.ReadTimeout:
            return "busy"
        except (httpx.HTTPError, ValueError):
            return "unreachable"

    def run_cobol(self, req: SandboxRunRequest) -> SandboxRunResponse:
        """Invoke POST {SANDBOX_COBOL_URL}/run."""
        return self.execute("cobol", req)

    def run_java(self, req: SandboxRunRequest) -> SandboxRunResponse:
        """Invoke POST {SANDBOX_JAVA_URL}/run."""
        return self.execute("java", req)
