"""Play one player turn at a table: run the game master, keep the record, keep the trace.

Each player turn is its own Sentry trace (a `game.turn` span holding the agent run),
and every turn of one session carries the same gen_ai conversation id, so Sentry's
Conversations view shows the session as one transcript.
"""
from __future__ import annotations

import time
from typing import Any

import sentry_sdk
import sentry_sdk.ai
from agents import Agent, MaxTurnsExceeded, Runner
from sentry_sdk.traces import new_trace

from .table import Table, TurnRecord

MAX_AGENT_STEPS = 15  # a safety net against a runaway tool loop, never the normal stop


def _usage(result: Any) -> tuple[int, int, int, int]:
    inp = out = cached = 0
    calls = 0
    for resp in getattr(result, "raw_responses", []) or []:
        calls += 1
        u = getattr(resp, "usage", None)
        if not u:
            continue
        inp += getattr(u, "input_tokens", 0) or 0
        out += getattr(u, "output_tokens", 0) or 0
        det = getattr(u, "input_tokens_details", None)
        cached += (getattr(det, "cached_tokens", 0) or 0) if det else 0
    return inp, out, cached, calls


def _tool_calls(result: Any) -> list[dict]:
    calls = []
    for item in getattr(result, "new_items", []) or []:
        if item.type == "tool_call_item":
            raw = item.raw_item
            calls.append({"name": getattr(raw, "name", None) or (raw.get("name") if isinstance(raw, dict) else None),
                          "arguments": getattr(raw, "arguments", None) or (raw.get("arguments") if isinstance(raw, dict) else None)})
    return calls


async def play_turn(table: Table, gm: Agent[Table], history: list[dict], player_text: str,
                    model: str, release: str, extra_attrs: dict | None = None) -> tuple[TurnRecord, list[dict]]:
    table.turn += 1
    turn = table.turn
    sentry_sdk.ai.set_conversation_id(table.session_id)
    new_trace()
    attrs = {"sentry.op": "game.turn", "game.session": table.session_id, "game.turn": turn,
             "game.model": model, "game.release": release, "game.player_text": player_text[:500]}
    attrs.update(extra_attrs or {})
    started = time.perf_counter()
    narration, error, result, new_history = "", None, None, history
    with sentry_sdk.traces.start_span(name=f"turn {turn}: {player_text[:60]}", attributes=attrs) as span:
        trace_id = span.trace_id
        try:
            result = await Runner.run(gm, [*history, {"role": "user", "content": player_text}],
                                      context=table, max_turns=MAX_AGENT_STEPS)
            narration = result.final_output or ""
            new_history = result.to_input_list()
        except MaxTurnsExceeded as e:
            error = f"MaxTurnsExceeded: the game master made {MAX_AGENT_STEPS} model calls without finishing the turn"
            sentry_sdk.capture_exception(e)
            new_history = [*history, {"role": "user", "content": player_text}]
        rolls = [r.as_dict() for r in table.ledger.for_turn(turn)]
        span.set_attribute("game.rolls", len(rolls))
        span.set_attribute("game.narration", narration[:2000])
    inp, out, cached, calls = _usage(result) if result is not None else (0, 0, 0, 0)
    rec = TurnRecord(turn=turn, player=player_text, narration=narration, rolls=rolls,
                     tool_calls=_tool_calls(result) if result is not None else [],
                     model=model, release=release, input_tokens=inp, output_tokens=out,
                     cached_tokens=cached, llm_calls=calls, seconds=round(time.perf_counter() - started, 3),
                     trace_id=trace_id, error=error)
    table.log.append(rec)
    return rec, new_history
