"""Tests for the Paper Instruments provider plugin, run against a real Hermes checkout.

The plugin is installed into a throwaway HERMES_HOME the way ``hermes plugins install``
lays it out (``$HERMES_HOME/plugins/paperinstruments/``), and every assertion goes through
Hermes's own discovery, transport, error classifier, pricing and metadata code. Nothing
here touches the network.

Run:  HERMES_AGENT_ROOT=/path/to/hermes-agent python3 -m unittest discover -s tests
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

PLUGIN_DIR = Path(__file__).resolve().parent.parent
HERMES_ROOT = Path(os.environ.get("HERMES_AGENT_ROOT", Path.home() / ".hermes" / "hermes-agent"))
MODEL = "ultramarine-1-flash"
BASE_URL = "https://api.paperinstruments.com/v1"
_HOME = None


def setUpModule():
    global _HOME
    if not (HERMES_ROOT / "providers" / "base.py").is_file():
        raise unittest.SkipTest(f"no Hermes checkout at {HERMES_ROOT} (set HERMES_AGENT_ROOT)")
    _HOME = tempfile.mkdtemp(prefix="hermes-pi-test-")
    dest = Path(_HOME) / "plugins" / "paperinstruments"
    shutil.copytree(PLUGIN_DIR, dest, ignore=shutil.ignore_patterns("tests", ".git", "__pycache__", "receipts"))
    for var in ("PAPERINSTRUMENTS_API_KEY", "PAPERINSTRUMENTS_BASE_URL"):
        os.environ.pop(var, None)
    os.environ["HERMES_HOME"] = _HOME
    sys.path.insert(0, str(HERMES_ROOT))
    import hermes_bootstrap  # noqa: F401  # puts Hermes's managed dependencies on sys.path


def tearDownModule():
    if _HOME:
        shutil.rmtree(_HOME, ignore_errors=True)


def _profile():
    import providers

    profile = providers.get_provider_profile("paperinstruments")
    assert profile is not None, "profile was not discovered from $HERMES_HOME/plugins/paperinstruments"
    return profile


def _wire(reasoning_config=None, messages=None):
    """kwargs Hermes's chat-completions transport builds for one Ultramarine request."""
    from agent.transports.chat_completions import ChatCompletionsTransport

    return ChatCompletionsTransport().build_kwargs(
        MODEL, messages or [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "hi"}], None,
        provider_profile=_profile(), provider_name="paperinstruments", base_url=BASE_URL,
        temperature=None, reasoning_config=reasoning_config, supports_reasoning=True,
        max_tokens=None, max_tokens_param_fn=lambda v: {"max_tokens": v},
    )


class Discovery(unittest.TestCase):
    def test_installed_plugin_registers_profile(self):
        p = _profile()
        self.assertEqual(type(p).__name__, "PaperInstrumentsProfile")
        self.assertEqual(p.base_url, BASE_URL)
        self.assertEqual(p.env_vars[0], "PAPERINSTRUMENTS_API_KEY")
        self.assertEqual(p.fallback_models, (MODEL,))

    def test_aliases_resolve(self):
        import providers

        for alias in ("paper-instruments", "ultramarine"):
            profile = providers.get_provider_profile(alias)
            self.assertEqual(getattr(profile, "name", None), "paperinstruments", alias)


class Wire(unittest.TestCase):
    def test_effort_mapping(self):
        # The API 400s anything but low/high/max; Hermes's default is medium.
        table = {"minimal": "low", "low": "low", "medium": "high", "high": "high",
                 "xhigh": "max", "max": "max", "ultra": "max"}
        for requested, sent in table.items():
            self.assertEqual(_wire({"enabled": True, "effort": requested}).get("reasoning_effort"), sent, requested)

    def test_reasoning_off_sends_low_not_none(self):
        for cfg in ({"enabled": False}, {"enabled": True, "effort": "none"}):
            kw = _wire(cfg)
            self.assertEqual(kw.get("reasoning_effort"), "low", cfg)
            self.assertNotIn("reasoning", kw.get("extra_body") or {}, cfg)

    def test_unset_effort_lets_server_default(self):
        kw = _wire(None)
        self.assertNotIn("reasoning_effort", kw)
        self.assertNotIn("reasoning", kw.get("extra_body") or {})

    def test_no_generic_reasoning_object(self):
        # The API 400s ``reasoning.effort``.
        for effort in ("low", "medium", "max"):
            self.assertNotIn("reasoning", _wire({"enabled": True, "effort": effort}).get("extra_body") or {})

    def test_prompt_cache_key_sent_and_stable(self):
        a, b = _wire({"enabled": True, "effort": "high"}), _wire({"enabled": True, "effort": "high"})
        key = a.get("prompt_cache_key") or (a.get("extra_body") or {}).get("prompt_cache_key")
        self.assertTrue(key)
        self.assertEqual(key, b.get("prompt_cache_key") or (b.get("extra_body") or {}).get("prompt_cache_key"))

    def test_rejected_fields_and_roles_not_sent(self):
        # The API 400s these; Hermes does not send them on this route today. This test
        # fails if a Hermes update starts to.
        kw = _wire({"enabled": True, "effort": "high"})
        for field in ("store", "metadata", "service_tier", "functions"):
            self.assertNotIn(field, kw)
            self.assertNotIn(field, kw.get("extra_body") or {})
        self.assertNotIn("developer", [m.get("role") for m in kw["messages"]])
        self.assertFalse("max_tokens" in kw and "max_completion_tokens" in kw)


class Catalog(unittest.TestCase):
    def test_context_window(self):
        from agent.model_metadata import get_model_context_length

        self.assertEqual(get_model_context_length(MODEL, provider="paperinstruments"), 1_048_573)

    def test_context_window_in_a_running_gateway(self):
        # A process that imported agent.model_metadata before the plugin was installed has
        # no row for the host, treats it as custom, and /models carries no window: 256K.
        from agent import model_metadata as mm

        stale = {h: p for h, p in mm._URL_TO_PROVIDER.items() if p != "paperinstruments"}
        with mock.patch.dict(mm._URL_TO_PROVIDER, stale, clear=True), \
                mock.patch.object(mm, "_resolve_endpoint_context_length", return_value=None), \
                mock.patch.object(mm, "_query_ollama_api_show", return_value=None), \
                mock.patch.object(mm, "get_cached_context_length", return_value=None):
            got = mm.get_model_context_length(MODEL, base_url=BASE_URL, api_key="k", provider="paperinstruments")
        self.assertEqual(got, 1_048_573)


def _api_error(status, code, message="error"):
    import httpx
    import openai

    req = httpx.Request("POST", BASE_URL + "/chat/completions")
    body = {"error": {"message": message, "type": "invalid_request_error", "code": code}}
    resp = httpx.Response(status, request=req, json=body)
    cls = {400: openai.BadRequestError, 401: openai.AuthenticationError, 403: openai.PermissionDeniedError,
           429: openai.RateLimitError}.get(status, openai.APIStatusError)
    return cls(message, response=resp, body=body)


def _classify(status, code, message="error"):
    from agent.error_classifier import classify_api_error

    return classify_api_error(_api_error(status, code, message), provider="paperinstruments", model=MODEL)


class Errors(unittest.TestCase):
    def test_concurrency_limit_waits_and_retries(self):
        v = _classify(429, "concurrency_limit_exceeded", "Concurrency limit exceeded.")
        self.assertEqual(v.reason.value, "rate_limit")
        self.assertTrue(v.retryable)
        self.assertFalse(v.should_rotate_credential)

    def test_other_codes_keep_builtin_verdicts(self):
        self.assertEqual(_classify(429, "insufficient_quota").reason.value, "billing")
        self.assertEqual(_classify(429, "rate_limit_exceeded").reason.value, "rate_limit")
        self.assertEqual(_classify(401, "invalid_api_key").reason.value, "auth")
        v = _classify(400, "context_length_exceeded",
                      "The prompt is too long: 3125019, model maximum context length: 1048573")
        self.assertEqual(v.reason.value, "context_overflow")


class Cost(unittest.TestCase):
    def test_list_price_with_cached_input(self):
        from agent.usage_pricing import CanonicalUsage, estimate_usage_cost

        one_m = CanonicalUsage(input_tokens=1_000_000, cache_read_tokens=1_000_000, output_tokens=1_000_000)
        r = estimate_usage_cost(MODEL, one_m, provider="paperinstruments")
        self.assertEqual(r.amount_usd, Decimal("0.68"))
        self.assertEqual(r.status, "estimated")

    def test_docs_example(self):
        # Billing page: 20,000 uncached input and 1,000 output tokens cost $0.0035.
        from agent.usage_pricing import CanonicalUsage, estimate_usage_cost

        r = estimate_usage_cost(MODEL, CanonicalUsage(input_tokens=20_000, output_tokens=1_000),
                                provider="paperinstruments")
        self.assertEqual(r.amount_usd, Decimal("0.0035"))

    def test_unknown_model_falls_through(self):
        self.assertIsNone(_profile().get_usage_cost("ultramarine-9", object()))


if __name__ == "__main__":
    unittest.main()
