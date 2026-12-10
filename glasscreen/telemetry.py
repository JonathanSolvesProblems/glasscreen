"""Sentry setup: Agent Tracing through the OpenAI Agents integration, plus Nebius prices.

Sentry prices a chat span by matching its model name against models.dev and OpenRouter,
and an unknown name costs $0. Nebius publishes its own per-token prices, so the
before_send_span hook writes Sentry's custom cost attributes (USD) on every chat span
from those prices. GLASSCREEN_COST_HOOK=off turns the hook off, to see what Sentry
shows on its own.
"""
from __future__ import annotations

import os

import sentry_sdk

from . import __version__
from .config import load_prices

_PRICES: dict = {}


def _num(attrs: dict, *keys: str) -> int:
    for k in keys:
        v = attrs.get(k)
        if isinstance(v, (int, float)):
            return int(v)
    return 0


def add_nebius_cost(span: dict, hint: dict) -> dict:
    attrs = span.get("attributes") or {}
    if attrs.get("gen_ai.operation.name") != "chat":
        return span
    model = attrs.get("gen_ai.request.model") or attrs.get("gen_ai.response.model")
    price = _PRICES.get(model)
    if not price:
        return span
    inp = _num(attrs, "gen_ai.usage.input_tokens")
    cached = min(inp, _num(attrs, "gen_ai.usage.cache_read.input_tokens", "gen_ai.usage.input_tokens.cached"))
    out = _num(attrs, "gen_ai.usage.output_tokens")
    cache_cost = cached * price["cache_read"]
    input_cost = (inp - cached) * price["input"] + cache_cost
    output_cost = out * price["output"]
    attrs["gen_ai.cost.input_tokens"] = input_cost
    attrs["gen_ai.cost.cache_read.input_tokens"] = cache_cost
    attrs["gen_ai.cost.output_tokens"] = output_cost
    attrs["gen_ai.cost.total_tokens"] = input_cost + output_cost
    attrs["glasscreen.price_source"] = "nebius models API"
    span["attributes"] = attrs
    return span


def init_sentry(release: str, environment: str = "dev") -> bool:
    """Start Sentry if SENTRY_DSN is set. Returns whether tracing is on."""
    dsn = os.environ.get("SENTRY_DSN")
    if not dsn:
        return False
    hook = os.environ.get("GLASSCREEN_COST_HOOK", "on") != "off"
    if hook:
        _PRICES.update(load_prices())
    sentry_sdk.init(
        dsn=dsn,
        release=f"glasscreen@{__version__}+{release}",
        environment=environment,
        traces_sample_rate=1.0,
        data_collection={"gen_ai": {"inputs": True, "outputs": True}},
        before_send_span=add_nebius_cost if hook else None,
    )
    return True
