"""Contract tests for provider-agnostic AI adapters (strictly offline using mocks)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from codevouch.exceptions import ConfigurationError, ProviderError
from codevouch.providers import (
    AnthropicProvider,
    GeminiProvider,
    MockProvider,
    OpenAIProvider,
    ProviderRequest,
    get_provider,
)

pytestmark = pytest.mark.provider


def test_mock_provider_flags_mock_and_never_fabricates_resolved_model() -> None:
    prov = get_provider("mock", responses={"translate": "class X {}"})
    assert isinstance(prov, MockProvider)
    res = prov.translate("translate this", model="mock-model")
    assert res.is_mock is True
    assert res.requested_model == "mock-model"
    assert res.resolved_model is None
    assert res.text == "class X {}"
    assert res.usage.estimated_cost_usd is None


def test_registry_never_falls_back_silently() -> None:
    with pytest.raises(ConfigurationError) as exc:
        get_provider("unknown-cloud-llm")
    assert exc.value.code == "UNKNOWN_PROVIDER"


def test_openai_provider_adapter_contract_and_guards() -> None:
    # Refuses without explicit allow_data_sharing=True
    guarded = OpenAIProvider(api_key="sk-not-real")
    with pytest.raises(ProviderError) as exc:
        guarded.generate(ProviderRequest(task="translate", prompt="hi", model="gpt-test"))
    assert exc.value.code == "DATA_SHARING_NOT_APPROVED"

    # Mocked SDK client
    fake_client = SimpleNamespace(
        responses=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                output_text="public class Demo {}",
                model="gpt-test-2026-12",
                usage=SimpleNamespace(input_tokens=10, output_tokens=5, total_tokens=15),
            )
        )
    )
    prov = OpenAIProvider(client=fake_client)
    res = prov.generate(ProviderRequest(task="translate", prompt="hi", model="gpt-test"))
    assert res.provider == "openai"
    assert res.requested_model == "gpt-test"
    assert res.resolved_model == "gpt-test-2026-12"
    assert res.usage.prompt_tokens == 10
    assert res.usage.completion_tokens == 5
    assert res.usage.estimated_cost_usd is None
    assert res.is_mock is False

    # Missing model rejected
    with pytest.raises(ProviderError) as exc2:
        prov.generate(ProviderRequest(task="translate", prompt="hi", model=""))
    assert exc2.value.code == "MODEL_REQUIRED"


def test_anthropic_provider_adapter_contract_and_guards() -> None:
    guarded = AnthropicProvider(api_key="ant-not-real")
    with pytest.raises(ProviderError) as exc:
        guarded.generate(ProviderRequest(task="extract_rules", prompt="hi", model="claude-test"))
    assert exc.value.code == "DATA_SHARING_NOT_APPROVED"

    fake_client = SimpleNamespace(
        messages=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                content=[SimpleNamespace(type="text", text='{"rules": []}')],
                model="claude-test-2026-12",
                usage=SimpleNamespace(input_tokens=12, output_tokens=4),
            )
        )
    )
    prov = AnthropicProvider(client=fake_client)
    res = prov.extract_rules("hi", model="claude-test")
    assert res.provider == "anthropic"
    assert res.requested_model == "claude-test"
    assert res.resolved_model == "claude-test-2026-12"
    assert res.usage.total_tokens == 16
    assert res.usage.estimated_cost_usd is None
    assert res.is_mock is False


def test_gemini_provider_adapter_separates_requested_and_resolved_model() -> None:
    fake_gemini = SimpleNamespace(
        generate=lambda **kwargs: SimpleNamespace(
            text="class G {}",
            cached=False,
            ledger_entry=SimpleNamespace(
                served_model="gemini-3.5-flash-lite",
                prompt_tokens=20,
                completion_tokens=10,
                latency_ms=123,
                estimated_cost_usd="0.000031",
            ),
        )
    )
    prov = GeminiProvider(client=fake_gemini)
    res = prov.translate("hi", model="gemini-2.5-flash")
    assert res.provider == "gemini"
    assert res.requested_model == "gemini-2.5-flash"
    assert res.resolved_model == "gemini-3.5-flash-lite"
    assert res.usage.total_tokens == 30
    assert res.usage.estimated_cost_usd == "0.000031"
    assert res.is_mock is False
