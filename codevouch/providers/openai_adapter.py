"""Optional OpenAI API adapter using official SDK lazily (unverified live)."""

from __future__ import annotations

import os
import time
from typing import Any

from codevouch.exceptions import ProviderError
from codevouch.models import ProviderResponse, ProviderUsage
from codevouch.providers.base import AIProvider, ProviderRequest


class OpenAIProvider(AIProvider):
    """Thin adapter around the official `openai` SDK.

    Requires explicit `model`, `allow_data_sharing=True`, and `OPENAI_API_KEY` (never logs keys).
    Not tested against the live OpenAI API in this environment.
    """

    name = "openai"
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

    def _get_client(self, timeout_s: float, max_retries: int) -> Any:
        if self._client is not None:
            return self._client
        if not self._allow_data_sharing:
            raise ProviderError(
                "Refusing to send source code to OpenAI without explicit allow_data_sharing=True.",
                code="DATA_SHARING_NOT_APPROVED",
                provider=self.name,
            )
        key = (self._api_key or os.getenv("OPENAI_API_KEY", "")).strip()
        if not key:
            raise ProviderError(
                "OPENAI_API_KEY is not configured.",
                code="MISSING_API_KEY",
                provider=self.name,
            )
        try:
            import openai  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ProviderError(
                "OpenAI adapter requires `pip install codevouch[openai]`.",
                code="PROVIDER_DEPENDENCY_MISSING",
                provider=self.name,
            ) from exc
        self._client = openai.OpenAI(api_key=key, timeout=timeout_s, max_retries=max_retries)
        return self._client

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        if not request.model.strip():
            raise ProviderError(
                "An explicit model identifier is required for OpenAIProvider.",
                code="MODEL_REQUIRED",
                provider=self.name,
            )
        client = self._get_client(request.timeout_s, request.max_retries)
        t0 = time.perf_counter()
        try:
            # Prefer Responses API per current official OpenAI SDK guidance.
            resp = client.responses.create(
                model=request.model,
                input=request.prompt,
                temperature=request.temperature,
            )
        except Exception as exc:
            raise ProviderError(
                f"OpenAI request failed: {type(exc).__name__}: {exc}",
                code="OPENAI_ERROR",
                provider=self.name,
                retryable=False,
            ) from exc
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        text = str(getattr(resp, "output_text", "") or "")
        resolved = getattr(resp, "model", None) or None
        usage_obj = getattr(resp, "usage", None)
        in_tok = getattr(usage_obj, "input_tokens", None) if usage_obj is not None else None
        out_tok = getattr(usage_obj, "output_tokens", None) if usage_obj is not None else None
        tot_tok = getattr(usage_obj, "total_tokens", None) if usage_obj is not None else None

        return ProviderResponse(
            provider=self.name,
            requested_model=request.model,
            resolved_model=resolved,
            text=text,
            usage=ProviderUsage(
                prompt_tokens=in_tok,
                completion_tokens=out_tok,
                total_tokens=tot_tok,
                duration_ms=elapsed_ms,
                estimated_cost_usd=None,  # Never fabricate unverified cost estimates.
            ),
            is_mock=False,
            raw_metadata={"live_api_status": "adapter_implemented"},
        )
