"""Optional Google Gemini adapter reusing the existing backend GeminiClient."""

from __future__ import annotations

import os
import time
from typing import Any

from codevouch.exceptions import ProviderError
from codevouch.models import ProviderResponse, ProviderUsage
from codevouch.providers.base import AIProvider, ProviderRequest


class GeminiProvider(AIProvider):
    """Delegates to `backend.core.gemini_client.GeminiClient` when available.

    Live compatibility is marked unverified until an authorized live call is run.
    """

    name = "gemini"
    is_mock = False

    def __init__(
        self,
        *,
        client: Any | None = None,
        api_key: str | None = None,
        allow_data_sharing: bool = False,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._allow_data_sharing = allow_data_sharing

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            from backend.core.gemini_client import GeminiClient
        except ImportError as exc:
            raise ProviderError(
                "Gemini adapter requires the repository backend and `google-genai` extra (`pip install codevouch[gemini]`).",
                code="PROVIDER_DEPENDENCY_MISSING",
                provider=self.name,
            ) from exc
        if not self._allow_data_sharing:
            raise ProviderError(
                "Refusing to send source code to Gemini without explicit allow_data_sharing=True.",
                code="DATA_SHARING_NOT_APPROVED",
                provider=self.name,
            )
        if not (self._api_key or os.getenv("GEMINI_API_KEY", "").strip()):
            raise ProviderError(
                "GEMINI_API_KEY is not configured.",
                code="MISSING_API_KEY",
                provider=self.name,
            )
        self._client = GeminiClient(api_key=self._api_key) if self._api_key else GeminiClient()
        return self._client

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        client = self._get_client()
        t0 = time.perf_counter()
        try:
            res = client.generate(
                feature=request.task,
                prompt=request.prompt,
                model=request.model,
                temperature=request.temperature,
                seed=request.seed if request.seed is not None else 42,
            )
        except Exception as exc:
            retryable = bool(getattr(exc, "retryable", False))
            code = str(getattr(exc, "code", "GEMINI_ERROR"))
            raise ProviderError(str(exc), code=code, provider=self.name, retryable=retryable) from exc
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        ledger = getattr(res, "ledger_entry", None)
        resolved = getattr(ledger, "served_model", None) or getattr(res, "served_model", None)
        if resolved == "":
            resolved = None

        return ProviderResponse(
            provider=self.name,
            requested_model=request.model,
            resolved_model=resolved,
            text=str(getattr(res, "text", "")),
            usage=ProviderUsage(
                prompt_tokens=getattr(ledger, "prompt_tokens", None),
                completion_tokens=getattr(ledger, "completion_tokens", None),
                total_tokens=(
                    (ledger.prompt_tokens + ledger.completion_tokens)
                    if ledger is not None
                    and getattr(ledger, "prompt_tokens", None) is not None
                    and getattr(ledger, "completion_tokens", None) is not None
                    else None
                ),
                duration_ms=int(getattr(ledger, "latency_ms", elapsed_ms)),
                estimated_cost_usd=getattr(ledger, "estimated_cost_usd", None),
            ),
            is_mock=False,
            raw_metadata={"cached": bool(getattr(res, "cached", False))},
        )
