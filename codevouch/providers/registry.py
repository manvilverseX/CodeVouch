"""Explicit AI provider registry (zero silent fallback between providers)."""

from __future__ import annotations

from typing import Any

from codevouch.exceptions import ConfigurationError
from codevouch.providers.anthropic_adapter import AnthropicProvider
from codevouch.providers.base import AIProvider
from codevouch.providers.gemini import GeminiProvider
from codevouch.providers.mock import MockProvider
from codevouch.providers.openai_adapter import OpenAIProvider

SUPPORTED_PROVIDERS = ("mock", "gemini", "openai", "anthropic")


def get_provider(name: str, **kwargs: Any) -> AIProvider:
    """Instantiate the explicitly requested provider; never switches silently."""
    key = name.strip().lower()
    if key == "mock":
        return MockProvider(**kwargs)
    if key == "gemini":
        return GeminiProvider(**kwargs)
    if key == "openai":
        return OpenAIProvider(**kwargs)
    if key == "anthropic":
        return AnthropicProvider(**kwargs)
    raise ConfigurationError(
        f"Unknown AI provider {name!r}. Supported providers: {', '.join(SUPPORTED_PROVIDERS)}.",
        code="UNKNOWN_PROVIDER",
    )
