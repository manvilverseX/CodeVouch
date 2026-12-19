"""Optional Anthropic API adapter using official SDK lazily (unverified live)."""

from __future__ import annotations

import os
import time
from typing import Any

from codevouch.exceptions import ProviderError
from codevouch.models import ProviderResponse, ProviderUsage
from codevouch.providers.base import AIProvider, ProviderRequest


class AnthropicProvider(AIProvider):
    """Thin adapter around the official `anthropic` SDK.

    Requires explicit `model`, `allow_data_sharing=True`, and `ANTHROPIC_API_KEY` (never logs keys).
    Not tested against the live Anthropic API in this environment.
    """

    name = "anthropic"
    is_mock = False

    def __init__(
        self,
        *,
        client: Any | None = None,
        api_key: str | None = None,
        max_tokens: int = 4096,
        allow_data_sharing: bool = False,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._max_tokens = max_tokens
        self._allow_data_sharing = allow_data_sharing

    def _get_client(self, timeout_s: float, max_retries: int) -> Any:
        if self._client is not None:
            return self._client
        if not self._allow_data_sharing:
            raise ProviderError(
                "Refusing to send source code to Anthropic without explicit allow_data_sharing=True.",
                code="DATA_SHARING_NOT_APPROVED",
                provider=self.name,
            )
        key = (self._api_key or os.getenv("ANTHROPIC_API_KEY", "")).strip()
        if not key:
            raise ProviderError(
                "ANTHROPIC_API_KEY is not configured.",
                code="MISSING_API_KEY",
                provider=self.name,
            )
        try:
            import anthropic  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ProviderError(
                "Anthropic adapter requires `pip install codevouch[anthropic]`.",
                code="PROVIDER_DEPENDENCY_MISSING",
                provider=self.name,
            ) from exc
        self._client = anthropic.Anthropic(api_key=key, timeout=timeout_s, max_retries=max_retries)
        return self._client

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        if not request.model.strip():
            raise ProviderError(
                "An explicit model identifier is required for AnthropicProvider.",
                code="MODEL_REQUIRED",
                provider=self.name,
            )
        client = self._get_client(request.timeout_s, request.max_retries)
        t0 = time.perf_counter()
        try:
            resp = client.messages.create(
                model=request.model,
                max_tokens=self._max_tokens,
                temperature=request.temperature,
                messages=[{"role": "user", "content": request.prompt}],
            )
        except Exception as exc:
            raise ProviderError(
                f"Anthropic request failed: {type(exc).__name__}: {exc}",
                code="ANTHROPIC_ERROR",
                provider=self.name,
                retryable=False,
            ) from exc
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        blocks = getattr(resp, "content", []) or []
        text = "".join(str(getattr(b, "text", "")) for b in blocks if getattr(b, "type", "text") == "text")
        resolved = getattr(resp, "model", None) or None
        usage_obj = getattr(resp, "usage", None)
        in_tok = getattr(usage_obj, "input_tokens", None) if usage_obj is not None else None
        out_tok = getattr(usage_obj, "output_tokens", None) if usage_obj is not None else None
        tot_tok = (in_tok + out_tok) if isinstance(in_tok, int) and isinstance(out_tok, int) else None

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
