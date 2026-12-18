"""Provider-agnostic AI interface separating generation from deterministic verification."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from codevouch.models import ProviderResponse


@dataclass(frozen=True)
class ProviderRequest:
    """Normalized prompt request for extraction, translation, or repair."""

    task: str  # e.g. "extract_rules", "translate", "repair"
    prompt: str
    model: str
    temperature: float = 0.0
    seed: int | None = None
    timeout_s: float = 120.0
    max_retries: int = 2
    metadata: dict[str, Any] = field(default_factory=dict)


class AIProvider(ABC):
    """Common interface for optional AI adapters (Gemini, OpenAI, Anthropic, Mock)."""

    name: str
    is_mock: bool = False

    @abstractmethod
    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Send a generation request and return normalized output + provenance metadata."""

    def extract_rules(self, prompt: str, *, model: str, **kwargs: Any) -> ProviderResponse:
        return self.generate(ProviderRequest(task="extract_rules", prompt=prompt, model=model, **kwargs))

    def translate(self, prompt: str, *, model: str, **kwargs: Any) -> ProviderResponse:
        return self.generate(ProviderRequest(task="translate", prompt=prompt, model=model, **kwargs))

    def repair(self, prompt: str, *, model: str, **kwargs: Any) -> ProviderResponse:
        return self.generate(ProviderRequest(task="repair", prompt=prompt, model=model, **kwargs))
