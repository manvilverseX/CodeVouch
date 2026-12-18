"""Shared Gemini client with deterministic config, caching, FinOps ledger, and C12 fault injection."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Callable

import httpx

from backend.core.contracts import FaultMode, TokenLedgerEntry

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_S = 180.0
logger = logging.getLogger(__name__)
# A real rate limit needs seconds to clear; simulated C12 faults keep the short test backoff.
REAL_BACKOFF_BASE_S = 1.0
PLACEHOLDER_API_KEY = "your_gemini_api_key_here"
REPO_ROOT = Path(__file__).resolve().parents[2]
PRICING_PATH = REPO_ROOT / "eval" / "pricing.json"

# Fallback list-price-equivalent USD per 1,000,000 tokens (input, output) as Decimal.
_FALLBACK_RATES_PER_1M: dict[str, tuple[Decimal, Decimal]] = {
    "gemini-2.5-flash": (Decimal("0.30"), Decimal("2.50")),
    "gemini-2.5-pro": (Decimal("1.25"), Decimal("10.00")),
    "gemini-3.5-flash-lite": (Decimal("0.30"), Decimal("2.50")),
    "gemini-2.0-flash": (Decimal("0.10"), Decimal("0.40")),
}


def load_pricing_rates(pricing_path: Path | None = None) -> dict[str, tuple[Decimal, Decimal]]:
    """Load model token rates from eval/pricing.json as Decimal pairs with safe fallback."""
    path = pricing_path or PRICING_PATH
    rates = dict(_FALLBACK_RATES_PER_1M)
    if not path.is_file():
        return rates
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        models = raw.get("models", {})
        if isinstance(models, dict):
            for model_id, info in models.items():
                if not isinstance(info, dict):
                    continue
                in_raw = info.get("input_per_1m_usd")
                out_raw = info.get("output_per_1m_usd")
                if in_raw is not None and out_raw is not None:
                    rates[str(model_id)] = (Decimal(str(in_raw)), Decimal(str(out_raw)))
    except Exception:
        return dict(_FALLBACK_RATES_PER_1M)
    return rates


MODEL_RATES_PER_1M: dict[str, tuple[Decimal, Decimal]] = load_pricing_rates()

_FEATURE_ENV_MAP: dict[str, str] = {
    "stage1": "GEMINI_MODEL_STAGE1",
    "stage3": "GEMINI_MODEL_STAGE3",
    "repair": "GEMINI_MODEL_REPAIR",
}


class GeminiClientError(Exception):
    """Structured error raised by GeminiClient for C9 ErrorEnvelope mapping."""

    def __init__(self, code: str, message: str, retryable: bool = False, attempt: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.attempt = attempt


class _SimulatedHTTPFault(Exception):
    """Internal exception used to simulate transient 429/503 responses."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class GeminiCallResult:
    """Result returned by GeminiClient.generate()."""

    text: str
    model: str
    cached: bool
    ledger_entry: TokenLedgerEntry
    attempts: int


def user_key_required() -> bool:
    """On a public site every visitor brings their own key and the server's own settings are never used."""
    return os.getenv("REQUIRE_USER_KEY", "").strip().lower() in {"1", "true", "yes"}


def gemini_configured() -> bool:
    """Whether the selected provider has the settings it needs. Does not check that they work."""
    if user_key_required():
        return False
    if os.getenv("GEMINI_PROVIDER", "gemini_api").strip().lower() == "vertex_ai":
        return bool(os.getenv("VERTEX_PROJECT_ID", "").strip())
    return os.getenv("GEMINI_API_KEY", "").strip() not in {"", PLACEHOLDER_API_KEY}


def _is_timeout(exc: BaseException | None) -> bool:
    """True for a timeout from any HTTP library: google-genai has switched libraries between versions."""
    while exc is not None:
        if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def compute_prompt_hash(feature: str, model: str, temperature: float, seed: int, prompt: str) -> str:
    """Compute deterministic SHA-256 cache key for a prompt invocation."""
    payload = json.dumps(
        {
            "feature": feature,
            "model": model,
            "temperature": str(temperature),
            "seed": seed,
            "prompt": prompt,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def estimate_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    *,
    rates: dict[str, tuple[Decimal, Decimal]] | None = None,
) -> str:
    """Compute list-price-equivalent USD cost using Decimal (never float)."""
    rate_table = rates if rates is not None else load_pricing_rates()
    in_rate, out_rate = rate_table.get(model, rate_table[DEFAULT_MODEL])
    million = Decimal("1000000")
    cost = (Decimal(prompt_tokens) * in_rate / million) + (Decimal(completion_tokens) * out_rate / million)
    return str(cost.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))


class GeminiClient:
    """Shared Gemini wrapper enforcing C12 fault injection and C13 consistency."""

    def __init__(
        self,
        cache_path: str | Path | None = None,
        max_retries: int = 3,
        backoff_base_s: float = 0.05,
        sleep_fn: Callable[[float], None] = time.sleep,
        sdk_caller: Callable[[str, str, float, int], tuple[str, int, int]] | None = None,
        api_key: str | None = None,
    ) -> None:
        self._client: Any = None
        self._api_key = api_key
        self._cache: dict[str, dict[str, Any]] = {}
        self._cache_path = Path(cache_path) if cache_path else None
        self._max_retries = max_retries
        self._backoff_base_s = backoff_base_s
        self._sleep_fn = sleep_fn
        self._sdk_caller = sdk_caller
        self.ledger: list[TokenLedgerEntry] = []
        # Called with each fresh reply, so paid-for output is kept even if the run fails later.
        self.on_reply: Callable[[TokenLedgerEntry, str], None] | None = None

        if self._cache_path and self._cache_path.exists():
            self._cache = json.loads(self._cache_path.read_text(encoding="utf-8"))

    def with_api_key(self, api_key: str) -> GeminiClient:
        """A client for one request with a visitor's key. It shares no cache or ledger with other visitors."""
        client = GeminiClient(
            max_retries=self._max_retries,
            backoff_base_s=self._backoff_base_s,
            sleep_fn=self._sleep_fn,
            sdk_caller=self._sdk_caller,
            api_key=api_key,
        )
        client.on_reply = self.on_reply
        return client

    def check_key(self) -> None:
        """List one model, which is free, to find out whether the key works."""
        try:
            next(iter(self._get_client().models.list(config={"page_size": 1})), None)
        except GeminiClientError:
            raise
        except Exception as exc:
            raise self._describe_error(exc, 1) from None

    def _describe_error(self, exc: Exception, attempt: int) -> GeminiClientError:
        """Turn an SDK error into ours. The key is removed from the text in case Google echoes it."""
        if _is_timeout(exc):
            return GeminiClientError(
                code="GEMINI_TIMEOUT",
                message=f"Gemini did not answer within {self._get_timeout_ms() // 1000}s.",
                retryable=True,
                attempt=attempt,
            )
        status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        text = str(exc)
        if self._api_key:
            text = text.replace(self._api_key, "[key removed]")
        if status in (401, 403) or (status == 400 and "api key" in text.lower()):
            return GeminiClientError(
                code="GEMINI_KEY_REJECTED",
                message="Google did not accept this Gemini API key. Check the key and that the Gemini API is enabled for it.",
                retryable=False,
                attempt=attempt,
            )
        return GeminiClientError(
            code=f"GEMINI_HTTP_{status}" if status else "GEMINI_SDK_ERROR",
            message=text,
            retryable=status in (429, 503),
            attempt=attempt,
        )

    def resolve_model(self, feature: str) -> str:
        """Resolve per-feature model ID from environment variables."""
        env_key = _FEATURE_ENV_MAP.get(feature.lower())
        if env_key:
            val = os.getenv(env_key, "").strip()
            if val:
                return val
        return DEFAULT_MODEL

    def _get_temperature(self) -> float:
        raw = os.getenv("GEMINI_TEMPERATURE", "0").strip()
        return float(raw) if raw else 0.0

    def _get_seed(self) -> int:
        raw = os.getenv("GEMINI_SEED", "42").strip()
        return int(raw) if raw else 42

    def _get_timeout_ms(self) -> int:
        raw = os.getenv("GEMINI_TIMEOUT_S", "").strip()
        return int(float(raw or DEFAULT_TIMEOUT_S) * 1000)

    def _get_client(self) -> Any:
        """Lazily initialize the google-genai client for gemini_api or vertex_ai."""
        if self._client is not None:
            return self._client

        if self._api_key:
            from google import genai

            self._client = genai.Client(vertexai=False, api_key=self._api_key)
            return self._client
        if user_key_required():
            raise GeminiClientError(
                code="GEMINI_API_KEY_REQUIRED",
                message="This site has no Gemini key of its own. Add your key to start a live run.",
                retryable=False,
            )

        provider = os.getenv("GEMINI_PROVIDER", "gemini_api").strip().lower()
        if provider != "vertex_ai" and not gemini_configured():
            raise GeminiClientError(
                code="GEMINI_API_KEY_MISSING",
                message="GEMINI_API_KEY is not set. Add it to .env and restart the backend.",
                retryable=False,
            )

        from google import genai

        if provider == "vertex_ai":
            project = os.getenv("VERTEX_PROJECT_ID", "").strip()
            location = os.getenv("VERTEX_LOCATION", "asia-south1").strip() or "asia-south1"
            if not project:
                raise GeminiClientError(
                    code="VERTEX_PROJECT_MISSING",
                    message="VERTEX_PROJECT_ID must be set when GEMINI_PROVIDER=vertex_ai.",
                    retryable=False,
                )
            self._client = genai.Client(vertexai=True, project=project, location=location)
        else:
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            self._client = genai.Client(api_key=api_key)
        return self._client

    def _call_sdk(self, model: str, prompt: str, temperature: float, seed: int) -> tuple[str, int, int, str | None]:
        """Execute a single SDK call and return (text, prompt_tokens, completion_tokens, served_model)."""
        if self._sdk_caller is not None:
            return (*self._sdk_caller(model, prompt, temperature, seed), None)

        client = self._get_client()

        from google.genai import types

        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                seed=seed,
                http_options={"timeout": self._get_timeout_ms()},
            ),
        )
        served = getattr(response, "model_version", None) or None
        if served and not served.startswith(model):
            logger.warning("Gemini was asked for %s but %s answered", model, served)
        text = getattr(response, "text", "") or ""
        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        # Gemini 2.5 bills thinking tokens at the output rate, so they count as completion tokens
        # for FinOps and list-price-equivalent benchmark cost.
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0) + int(
            getattr(usage, "thoughts_token_count", 0) or 0
        )
        return text, prompt_tokens, completion_tokens, served

    def _resolve_active_fault(self, fault: str | FaultMode | None) -> str | None:
        """Honor fault injection strictly when APP_ENV is dev or demo (fail closed if unset)."""
        app_env = os.getenv("APP_ENV", "").strip().lower()
        if app_env not in {"dev", "demo"}:
            return None
        if isinstance(fault, FaultMode):
            return fault.value
        if fault is not None and fault.strip():
            return fault.strip()
        from backend.audit.faults import get_active_fault

        ctx_fault = get_active_fault()
        if ctx_fault is not None:
            return ctx_fault.value
        env_fault = os.getenv("CODEVOUCH_FAULT", "").strip()
        return env_fault or None

    def _persist_cache(self) -> None:
        if self._cache_path:
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._cache_path.write_text(
                json.dumps(self._cache, sort_keys=True, indent=2),
                encoding="utf-8",
            )

    def generate(
        self,
        *,
        run_id: str,
        feature: str,
        prompt: str,
        fault: str | FaultMode | None = None,
        bypass_cache: bool = False,
    ) -> GeminiCallResult:
        """Call Gemini with caching, FinOps ledger recording, and C12 fault handling."""
        model = self.resolve_model(feature)
        temperature = self._get_temperature()
        seed = self._get_seed()
        active_fault = self._resolve_active_fault(fault)
        cache_key = compute_prompt_hash(feature, model, temperature, seed, prompt)

        if not bypass_cache and active_fault is None and cache_key in self._cache:
            cached_item = self._cache[cache_key]
            entry = TokenLedgerEntry(
                run_id=run_id,
                stage=feature,
                model=model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                estimated_cost_usd="0.000000",
                latency_ms=0,
                served_model=cached_item.get("served_model"),
                attempts=0,
            )
            self.ledger.append(entry)
            return GeminiCallResult(
                text=cached_item["text"],
                model=model,
                cached=True,
                ledger_entry=entry,
                attempts=0,
            )

        remaining_429 = 3 if active_fault == FaultMode.RATE_LIMIT_429X3.value else 0
        remaining_503 = 1 if active_fault == FaultMode.UNAVAILABLE_503X1.value else 0

        start_ns = time.perf_counter_ns()
        attempts = 0

        for attempt_idx in range(self._max_retries + 1):
            attempts = attempt_idx + 1
            try:
                if active_fault == FaultMode.TIMEOUT.value:
                    raise GeminiClientError(
                        code="GEMINI_TIMEOUT",
                        message="Simulated Gemini request timeout (C12).",
                        retryable=True,
                        attempt=attempts,
                    )
                if remaining_429 > 0:
                    remaining_429 -= 1
                    raise _SimulatedHTTPFault(429, "Simulated 429 rate limit (C12).")
                if remaining_503 > 0:
                    remaining_503 -= 1
                    raise _SimulatedHTTPFault(503, "Simulated 503 service unavailable (C12).")

                if active_fault == FaultMode.BAD_JSON.value:
                    text, prompt_tokens, completion_tokens, served = "{malformed_json_from_fault", 10, 5, None
                else:
                    text, prompt_tokens, completion_tokens, served = self._call_sdk(model, prompt, temperature, seed)

                latency_ms = max(0, int((time.perf_counter_ns() - start_ns) / 1_000_000))
                billed = served if served in load_pricing_rates() else model
                cost_usd = estimate_cost_usd(billed, prompt_tokens, completion_tokens)
                entry = TokenLedgerEntry(
                    run_id=run_id,
                    stage=feature,
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                    estimated_cost_usd=cost_usd,
                    latency_ms=latency_ms,
                    served_model=served,
                    attempts=attempts,
                )
                self.ledger.append(entry)
                if self.on_reply is not None:
                    self.on_reply(entry, text)

                if active_fault is None:
                    self._cache[cache_key] = {"text": text, "model": model, "served_model": served}
                    self._persist_cache()

                return GeminiCallResult(
                    text=text,
                    model=model,
                    cached=False,
                    ledger_entry=entry,
                    attempts=attempts,
                )
            except _SimulatedHTTPFault as exc:
                if attempt_idx >= self._max_retries:
                    raise GeminiClientError(
                        code=f"GEMINI_HTTP_{exc.status_code}",
                        message=str(exc),
                        retryable=True,
                        attempt=attempts,
                    ) from exc
                self._sleep_fn(self._backoff_base_s * (2**attempt_idx))
            except GeminiClientError:
                raise
            except Exception as exc:
                status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
                is_transient = status in (429, 503)
                if is_transient and attempt_idx < self._max_retries:
                    self._sleep_fn(max(self._backoff_base_s, REAL_BACKOFF_BASE_S) * (2**attempt_idx))
                    continue
                # A timeout is not retried automatically: the call may already have been billed.
                # "from None": the original error could carry the key into a traceback.
                raise self._describe_error(exc, attempts) from None

        raise GeminiClientError(
            code="GEMINI_RETRY_EXHAUSTED",
            message="Exhausted retry budget.",
            retryable=True,
            attempt=attempts,
        )
