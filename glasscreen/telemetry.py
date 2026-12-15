"""Sentry setup: Agent Tracing through the OpenAI Agents integration, plus Nebius prices.

Sentry prices a chat span on its own by matching its model name against a price table built
from other providers' lists, so a name can get another provider's price. Nebius publishes its
own per-token prices, so the before_send_span hook writes Sentry's custom cost attributes (USD)
on every chat span from those prices, and the cost is what Nebius charges.
GLASSCREEN_COST_HOOK=off turns the hook off, to see what Sentry shows on its own:
tools/sentry_own_prices.py measured that for ten Nebius models (results/sentry_own_prices.json).

GLASSCREEN_SPAN_DUMP=<file.jsonl> with no SENTRY_DSN keeps everything on this machine: the
SDK builds the same envelopes it would send, and JsonlTransport writes them to the file.
That is how the span attributes were checked before the Sentry project existed, and how
anyone can run the audit without a Sentry account.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
from pathlib import Path

import sentry_sdk
from sentry_sdk.transport import Transport

from . import __version__
from .config import load_prices

log = logging.getLogger(__name__)
_PRICES: dict = {}
_RECORDER_WARNED = False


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


class JsonlTransport(Transport):
    """Write every envelope item the SDK would send to a JSONL file instead of to Sentry."""

    def __init__(self, options):
        super().__init__(options)
        self.path = Path(os.environ["GLASSCREEN_SPAN_DUMP"])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def capture_envelope(self, envelope) -> None:
        lines = []
        for item in envelope.items:
            payload = item.payload.json
            if payload is None:
                raw = item.get_bytes()
                try:
                    payload = json.loads(raw)
                except ValueError:
                    payload = raw.decode("utf-8", "replace")
            lines.append(json.dumps({"type": item.type, "headers": item.headers, "payload": payload},
                                    ensure_ascii=False, default=str))
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write("".join(line + "\n" for line in lines))

    def flush(self, timeout, callback=None) -> None:
        return None


def sample(ctx: dict) -> float:
    """Which traces are kept. A game turn always. A web request only when it plays a turn: the
    page, a new table, a read-back or a stranger's 404 would each spend a span of the project's
    quota, and a loop on them could use it up and silence the turns the cap and receipts read."""
    tc = ctx.get("transaction_context") or {}
    if tc.get("op") == "game.turn":
        return 1.0
    scope = ctx.get("asgi_scope")
    if scope is not None:
        return 1.0 if scope.get("type") == "http" and scope.get("method") == "POST" and scope.get("path") == "/api/turn" else 0.0
    parent = ctx.get("parent_sampled")
    return 1.0 if parent is None else float(parent)


REASONING_CHARS = 4000   # enough for every reasoning gpt-oss sent in the 50 resends; the length is kept whole


def record_completion(response) -> None:
    """Write what Sentry's OpenAI Agents integration leaves off a chat span, from Nebius's answer.

    sentry-sdk 3.0.2 sets no finish reason on a `gen_ai.chat` span and keeps message and tool call
    items only, so gpt-oss's reasoning (Nebius's `reasoning` field) never reaches Sentry. Called inside
    the integration's chat span, after the call returns, so the current span is that chat span.
    """
    span = sentry_sdk.get_current_span()
    choices = getattr(response, "choices", None) or []
    if span is None or not choices:
        return
    span.set_attribute("gen_ai.response.finish_reasons", json.dumps([c.finish_reason for c in choices]))
    extra = choices[0].message.model_extra or {}
    field = "reasoning" if "reasoning" in extra else "reasoning_content" if "reasoning_content" in extra else ""
    text = (extra.get(field) or "") if field else ""
    span.set_attribute("game.reasoning", text[:REASONING_CHARS])
    span.set_attribute("game.reasoning_chars", len(text))
    span.set_attribute("game.reasoning_field", field or "none")


def traced_client(client):
    """The Nebius client, with every chat completion passed through record_completion.

    The Agents SDK sometimes calls a copy, `client.with_options(max_retries=0)` (a replay-unsafe
    request, a no-retry setting, a retry it manages itself), and a copy is a new client without
    this wrapper. So copies are wrapped too, or those calls would go unrecorded without a sound.
    """
    completions = client.chat.completions
    create = completions.create

    async def create_and_record(*args, **kwargs):
        response = await create(*args, **kwargs)
        try:
            record_completion(response)
        except Exception:   # telemetry never ends a turn, but a broken recorder should leave a mark
            global _RECORDER_WARNED
            if not _RECORDER_WARNED:   # once per process: one Sentry issue and one line on stderr, not one per call
                _RECORDER_WARNED = True
                log.warning("record_completion failed; finish reasons and reasoning are not being recorded", exc_info=True)
                sentry_sdk.capture_exception()
        return response

    completions.create = create_and_record
    for name in ("with_options", "copy"):
        make = getattr(client, name, None)
        if callable(make):
            setattr(client, name, lambda *a, _make=make, **kw: traced_client(_make(*a, **kw)))
    return client


def init_sentry(release: str, environment: str = "dev") -> str | None:
    """Start Sentry. Returns "sentry" (SENTRY_DSN set), "local" (GLASSCREEN_SPAN_DUMP set) or None."""
    dsn = os.environ.get("SENTRY_DSN")
    transport, mode = None, "sentry"
    if not dsn and os.environ.get("GLASSCREEN_SPAN_DUMP"):
        dsn, transport, mode = "https://local@localhost/0", JsonlTransport, "local"
    if not dsn:
        return None
    hook = os.environ.get("GLASSCREEN_COST_HOOK", "on") != "off"
    if hook:
        _PRICES.update(load_prices())
    sentry_sdk.init(
        dsn=dsn,
        release=f"glasscreen@{__version__}+{release}",
        environment=environment,
        traces_sampler=sample,
        # the prompts and replies are the record; a visitor's IP address is not, so it never leaves this server
        data_collection={"gen_ai": {"inputs": True, "outputs": True}, "user_info": False},
        # static files and health checks are not the game: on the local build they were 6,387 of 6,886 server spans.
        # A server span is matched when it starts, named by its URL; the route name comes later.
        ignore_spans=[re.compile(r"(?:https?://[^/]+)?/api/health"),
                      re.compile(r"(?:https?://[^/]+)?/.*\.(?:css|js|mjs|png|webp|svg|ico|woff2|json|txt)")],
        before_send_span=add_nebius_cost if hook else None,
        **({"transport": transport} if transport else {}),
    )
    return mode
