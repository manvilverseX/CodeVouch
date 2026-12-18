# AI Providers (Mode C — Optional)

Core verification (`codevouch/`) requires **no AI provider**. Providers are optional adapters used for Stage 1 rule extraction, Stage 3 translation, and bounded repair.

## Available Adapters

| Provider | Extra Install | SDK Used | Live Verification Status |
| :--- | :--- | :--- | :--- |
| `mock` | *(built in)* | None (offline deterministic) | Verified offline (`is_mock=True`) |
| `gemini` | `pip install -e ".[gemini]"` | `google-genai` (via `backend.core.gemini_client`) | Used in recorded benchmarks & live runs |
| `openai` | `pip install -e ".[openai]"` | `openai` Responses API (lazy import) | **Adapter contract-tested with mocks only (unverified live)** |
| `anthropic` | `pip install -e ".[anthropic]"` | `anthropic` Messages API (lazy import) | **Adapter contract-tested with mocks only (unverified live)** |

## Safety & Transparency Safeguards

- **Explicit data sharing:** Cloud adapters refuse to send source code unless `allow_data_sharing=True` is passed explicitly.
- **No silent fallback:** `get_provider(name)` instantiates only the requested provider.
- **No fabricated models or costs:** `requested_model` and `resolved_model` are stored separately. `resolved_model` stays `None` unless the provider returns it, and OpenAI/Anthropic leave `estimated_cost_usd` as `None` until verified pricing tables are added.
- **No key logging:** Keys are read from environment variables (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) or explicit constructor arguments and never printed or written into reports.
- **Mock vs live separation:** `MockProvider` always sets `is_mock=True`.
