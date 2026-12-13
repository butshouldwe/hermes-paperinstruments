"""Paper Instruments model provider for Hermes: Ultramarine, a reasoning chat model.

Registers one provider profile and nothing else. The profile carries the Chat
Completions rules Paper Instruments documents for Ultramarine
(https://docs.paperinstruments.com/docs/ultramarine/chat-completions):

* ``reasoning_effort`` accepts only ``low``, ``high`` and ``max``, and reasoning cannot
  be turned off. Hermes levels map onto that set; "off" sends ``low``, the least reasoning.
  Without this, Hermes sends ``medium`` (or ``none``), gets a 400, drops the field and
  runs every request at the server default, ``max``.
* The context window is 1,048,573 tokens, as the API reports in its 400 for an oversized
  prompt. ``/v1/models`` carries no window, so Hermes otherwise assumes 256K.
* A content-addressed ``prompt_cache_key`` is sent: the API uses it as a routing hint so
  repeated prefixes hit the cache, which bills input at a fifth of the uncached rate.
* 429 ``concurrency_limit_exceeded`` is a wait-and-retry limit; Hermes would read it as a
  billing failure and stop.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from agent.reasoning_effort import clamp_effort
from providers import register_provider
from providers.base import ProviderProfile

ULTRAMARINE = "ultramarine-1-flash"
EFFORTS: tuple[str, ...] = ("low", "high", "max")
# ``medium`` rounds up to ``high`` rather than down to ``low``; Hermes levels above
# ``high`` go to ``max``, the server default.
EFFORT_OVERRIDES: dict[str, str] = {"medium": "high", "xhigh": "max", "ultra": "max"}

# Per 1M tokens, from GET https://api.paperinstruments.com/v1/pricing on 2026-12-03.
PRICING_URL = "https://docs.paperinstruments.com/docs/ultramarine/billing"
PRICING_VERSION = "metronome-6451b310-6801-48d7-8dad-fc9746a5f9f7"
_RATES = {ULTRAMARINE: (Decimal("0.15"), Decimal("0.03"), Decimal("0.50"))}  # input, cached input, output
_MILLION = Decimal(1_000_000)


def ultramarine_effort(reasoning_config: dict | None) -> str | None:
    """Top-level ``reasoning_effort`` for a Hermes reasoning config, or None to omit it.

    Unset sends nothing, so the API applies its default (``max``). A request to turn
    reasoning off sends ``low``, because the API returns 400 for ``none`` and for a
    disabled ``reasoning`` object.
    """
    if not isinstance(reasoning_config, dict):
        return None
    effort = str(reasoning_config.get("effort") or "").strip().lower()
    if reasoning_config.get("enabled") is False or effort in {"none", "off", "false", "disabled"}:
        return "low"
    if not effort:
        return None
    clamped = clamp_effort(effort, EFFORTS, EFFORT_OVERRIDES)
    # A level outside Hermes's ladder passes through clamp_effort unchanged; the API would 400 it.
    return clamped if clamped in EFFORTS else None


def classify_pi_error(error: Any, *, status_code: int | None, error_code: str | None,
                      message: str, body: Any, model: str | None) -> dict | None:
    """Verdicts for codes the built-in classifier misreads; None keeps its verdict."""
    code = (error_code or "").strip().lower()
    if not code and isinstance(body, dict) and isinstance(body.get("error"), dict):
        code = str(body["error"].get("code") or "").strip().lower()
    if status_code == 429 and code == "concurrency_limit_exceeded":
        # Limits are per organization, so another key would not help.
        return {"reason": "rate_limit", "retryable": True, "should_rotate_credential": False}
    return None


def _usd_label(amount: Decimal) -> str:
    if amount == 0:
        return "$0.00"
    if amount < Decimal("0.01"):
        return "~$<0.0001" if amount < Decimal("0.00005") else f"~${amount:.4f}"
    return f"~${amount:.2f}"


class PaperInstrumentsProfile(ProviderProfile):
    """Ultramarine Chat Completions: low/high/max reasoning, 1M window, cache routing."""

    def build_api_kwargs_extras(
        self, *, reasoning_config: dict | None = None, **context: Any
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        effort = ultramarine_effort(reasoning_config)
        return {}, ({"reasoning_effort": effort} if effort else {})

    def supported_reasoning_efforts(self, model: str | None) -> tuple[str, ...] | None:
        return EFFORTS

    def get_model_context_length(self, model: str) -> int | None:
        # Hermes asks this before it probes the endpoint. A running gateway that imported
        # agent.model_metadata before this plugin was installed would otherwise treat the
        # host as a custom endpoint, whose /models has no window, and use 256K.
        window = (self.model_capabilities or {}).get((model or "").strip(), {}).get("context_window")
        return window if type(window) is int and window > 0 else None

    def get_usage_cost(self, model: str, usage: Any) -> Any | None:
        rates = _RATES.get((model or "").strip())
        if rates is None:
            return None
        from agent.usage_pricing import CostResult

        inp, cached, out = rates
        amount = (Decimal(getattr(usage, "input_tokens", 0) or 0) * inp
                  + Decimal(getattr(usage, "cache_read_tokens", 0) or 0) * cached
                  + Decimal(getattr(usage, "output_tokens", 0) or 0) * out) / _MILLION
        return CostResult(amount_usd=amount, status="estimated", source="official_docs_snapshot",
                          label=_usd_label(amount), pricing_version=PRICING_VERSION,
                          notes=(f"Paper Instruments list price, {PRICING_URL}",))


paperinstruments = PaperInstrumentsProfile(
    name="paperinstruments",
    aliases=("paper-instruments", "ultramarine"),
    display_name="Paper Instruments",
    description="Paper Instruments Ultramarine: 1M-token context, reasoning, tools, vision",
    signup_url="https://platform.paperinstruments.com/",
    env_vars=("PAPERINSTRUMENTS_API_KEY", "PAPERINSTRUMENTS_BASE_URL"),
    base_url="https://api.paperinstruments.com/v1",
    fallback_models=(ULTRAMARINE,),
    supports_prompt_cache_key=True,
    model_capabilities={
        ULTRAMARINE: {
            "supports_reasoning": True,
            "supports_tools": True,
            "supports_vision": True,
            "context_window": 1_048_573,
            "model_family": "ultramarine",
        },
    },
    classify_api_error=classify_pi_error,
)

register_provider(paperinstruments)
