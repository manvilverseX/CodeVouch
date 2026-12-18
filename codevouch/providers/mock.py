"""Deterministic offline mock provider for zero-cost testing (clearly flagged is_mock=True)."""

from __future__ import annotations

from typing import Callable

from codevouch.models import ProviderResponse, ProviderUsage
from codevouch.providers.base import AIProvider, ProviderRequest


class MockProvider(AIProvider):
    """Returns canned replies without network access or API costs."""

    name = "mock"
    is_mock = True

    def __init__(
        self,
        responses: dict[str, str] | None = None,
        handler: Callable[[ProviderRequest], str] | None = None,
    ) -> None:
        self._responses = dict(responses or {})
        self._handler = handler
        self.calls: list[ProviderRequest] = []

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        self.calls.append(request)
        if self._handler is not None:
            text = self._handler(request)
        elif request.task in self._responses:
            text = self._responses[request.task]
        else:
            text = f"// mock response for task={request.task}"
        return ProviderResponse(
            provider=self.name,
            requested_model=request.model,
            resolved_model=None,  # Never fabricate a live resolved model ID for mock replies.
            text=text,
            usage=ProviderUsage(
                prompt_tokens=None,
                completion_tokens=None,
                total_tokens=None,
                duration_ms=0,
                estimated_cost_usd=None,
            ),
            is_mock=True,
            raw_metadata={"task": request.task},
        )
