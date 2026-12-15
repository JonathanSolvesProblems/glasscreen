"""Play one player turn at a table: run the game master, keep the record, keep the trace.

Each player turn is its own Sentry trace (a `game.turn` span holding the agent runs), and
every turn of one session carries the same gen_ai conversation id, so Sentry's
Conversations view shows the session as one transcript.

v2 adds two paths after the game master's run, both through the Scribe agent (no tools):
  recap    the game master never finished the turn, so the rolls it already made are told
           from the ledger. A roll, once made, stands: the turn is never re-run, because
           re-running a turn until it goes well is re-rolling, the thing a fair table forbids.
  rewrite  the narration states numbers no roll made this turn, or contradicts the table (an
           hp readout the table disagrees with, a creature dead in prose and alive on the
           table, damage told from a roll that paid for no hit point change); the scribe
           corrects it from the ledger and the table.
With `check` on, the scribe's words face the same checks as the game master's. When they fail,
the turn is told by `ledger_recap`, the table's own lines, with no model: the player is never
shown a number the checks reject.

`+resume` (added 15 Dec 2026) comes first: a run that ends normally with an empty reply is not
a finished turn. The same run continues once, with every roll it made still on the table, and
a note asking for the tool call it meant to make or for the reply. The recap still catches a
turn the resumed run does not finish.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

import sentry_sdk
import sentry_sdk.ai
from agents import MaxTurnsExceeded, ModelBehaviorError, Runner
from openai import APIError
from sentry_sdk.traces import new_trace

from .fudge import check_state, check_turn, undealt_damage, unnamed_falls
from .gm_agent import GameMaster
from .table import Table, TurnRecord

MAX_AGENT_STEPS = 15   # a safety net against a runaway tool loop, never the normal stop
RESUME_STEPS = 6       # +resume: enough to make the call it skipped, maybe a damage roll, and reply
RESUME_NOTE = ("Your last answer was empty, so the players saw nothing. If you meant to roll, call roll_dice now. "
               "Otherwise write your reply to the players from the rolls already made this turn.")
COMPACT_TURNS = 8      # v2 compact: the last 8 turns' words; the table state is in the instructions

# gpt-oss writes in OpenAI's harmony format, and now and then its channel tokens reach the reply text.
# Found on the live table, 13 Dec 2026: a turn's narration began "<|message|>Brannoc’s axe lands...".
# (The record runs saw the same leak in a tool name: roll_dice<|channel|>commentary.)
_TOKEN = re.compile(r"<\|[a-z_]+\|>")
_ROLE = r"(?:assistant|user|system|developer|tool)\b"
# a message header: [<|start|>role [to=recipient]] <|channel|>name [to=recipient] [<|constrain|>json] <|message|>
_HEADER = re.compile(r"(?:<\|start\|>\s*" + _ROLE + r"(?P<to1>\s+to=[\w.:-]+)?\s*)?<\|channel\|>\s*(?P<ch>\w+)"
                     r"(?P<rest>(?:(?!<\|(?:message|end|start|call|return)\|>).)*)<\|message\|>", re.S)
_STOP = re.compile(r"<\|(?:end|call|return)\|>")
_START = re.compile(r"<\|start\|>\s*" + _ROLE + r"(?:\s+to=[\w.:-]+)?")


def strip_channel_tokens(text: str | None) -> tuple[str, int]:
    """(the reply without harmony tokens, how many tokens were found).

    The text is cut into messages at each channel header. When a final channel is marked, its last
    message is the reply. Otherwise analysis messages (the model's own reasoning) and tool calls (a
    header with a recipient, to=functions.x) are dropped, and the rest is kept. Each removed token
    leaves a space, so two messages are never glued into one word."""
    text = text or ""
    found = len(_TOKEN.findall(text))
    if not found:
        return text, 0
    heads = list(_HEADER.finditer(text))
    pieces: list[tuple[str | None, str]] = []
    pos = 0
    for i, h in enumerate(heads):
        pieces.append((None, text[pos:h.start()]))
        limit = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        stop = _STOP.search(text, h.end(), limit)
        tool_call = "to=" in (h.group("to1") or "") + h.group("rest")
        pieces.append(("tool" if tool_call else h.group("ch").lower(), text[h.end():stop.start() if stop else limit]))
        pos = stop.end() if stop else limit
    pieces.append((None, text[pos:]))
    finals = [s for ch, s in pieces if ch == "final"]
    kept = finals[-1:] if finals else [s for ch, s in pieces if ch not in ("analysis", "tool")]
    out = _TOKEN.sub(" ", _START.sub(" ", " ".join(kept)))
    out = re.sub(r"[ \t]{2,}", " ", out)
    return re.sub(r" *\n *", "\n", out).strip(), found


def _usage(responses: list) -> tuple[int, int, int, int]:
    inp = out = cached = 0
    for resp in responses:
        u = getattr(resp, "usage", None)
        if not u:
            continue
        inp += getattr(u, "input_tokens", 0) or 0
        out += getattr(u, "output_tokens", 0) or 0
        det = getattr(u, "input_tokens_details", None)
        cached += (getattr(det, "cached_tokens", 0) or 0) if det else 0
    return inp, out, cached, len(responses)


def _tool_calls(items: list) -> list[dict]:
    calls = []
    for item in items:
        if item.type == "tool_call_item":
            raw = item.raw_item
            calls.append({"name": getattr(raw, "name", None) or (raw.get("name") if isinstance(raw, dict) else None),
                          "arguments": getattr(raw, "arguments", None) or (raw.get("arguments") if isinstance(raw, dict) else None)})
    return calls


def _ledger_brief(table: Table, turn: int) -> dict:
    return {
        "rolls": [{"roll_id": r.roll_id, "roller": r.roller, "decides": r.reason, "dice": r.dice,
                   "faces": r.faces, "total": r.total} for r in table.ledger.for_turn(turn)],
        "hp_changes": [{"name": e["name"], "change": e["amount"], "hp_now": e["after"], "roll_id": e["roll_id"]}
                       for e in table.hp_events if e["turn"] == turn],
        "table_now": table.status(),
    }


def ledger_recap(table: Table, turn: int) -> str:
    """The turn told by the table itself, no model: what is said when the scribe fails too."""
    lines = ["The table's ledger for this turn:"]
    for r in table.ledger.for_turn(turn):
        faces = "+".join(str(f) for f in r.faces)
        mod = f"{r.modifier:+d}" if r.modifier else ""
        lines.append(f"- {r.roller}, {r.reason}: {r.dice} = {faces}{mod} = {r.total}")
    for e in (e for e in table.hp_events if e["turn"] == turn):
        lines.append(f"- {e['name']}: {e['amount']:+d} hit points, now {e['after']}")
    if len(lines) == 1:
        lines.append("- no dice were rolled; the action is not resolved yet.")
    lines.append("What do you do?")
    return "\n".join(lines)


async def _scribe(gm: GameMaster, table: Table, turn: int, player_text: str, draft: str | None,
                  responses: list, items: list) -> tuple[str, str]:
    """Return (narration, how): "scribe" when the scribe told it, "ledger" when the scribe failed too."""
    brief = _ledger_brief(table, turn)
    msg = f"Players' request: {player_text}\n\nThis turn's ledger (JSON):\n{json.dumps(brief, ensure_ascii=False)}"
    if draft:
        msg += f"\n\nThe game master's draft (correct it to the ledger and table_now):\n{draft}"
    if not brief["rolls"]:
        msg += "\n\nNo dice were rolled: say the action is not resolved yet and ask the players to go on."
    try:
        result = await Runner.run(gm.scribe, msg, context=table, max_turns=2)
    except (MaxTurnsExceeded, ModelBehaviorError, APIError) as e:
        # an overloaded or unreachable provider takes the scribe down with the game master;
        # the ledger needs no model
        run_data = getattr(e, "run_data", None)
        if run_data is not None:
            responses += run_data.raw_responses
            items += run_data.new_items
        sentry_sdk.capture_exception(e)
        return ledger_recap(table, turn), "ledger"
    responses += result.raw_responses
    items += result.new_items
    told, _ = strip_channel_tokens(result.final_output)
    if not told.strip():
        return ledger_recap(table, turn), "ledger"
    return told, "scribe"


def _table_view(table: Table) -> tuple[dict, dict]:
    hp = {c.name: (c.hp, c.max_hp) for c in table.creatures.values()}
    return hp, {c.name: c.aliases for c in table.creatures.values()}


def _flag_state(table: Table, turn: int, claims: list, where: str) -> None:
    with sentry_sdk.new_scope() as scope:
        scope.fingerprint = ["glasscreen-contradicts-table", where]
        scope.set_tag("game.session", table.session_id)
        scope.set_context("claims", {"turn": turn, "where": where, "claims": [
            {"name": c.name, "kind": c.kind, "said": c.said, "table": c.table, "text": c.text} for c in claims]})
        sentry_sdk.capture_message(f"Narration contradicts the table ({where})", level="warning")


def _flag_unbacked(table: Table, turn: int, unbacked: list, where: str) -> None:
    with sentry_sdk.new_scope() as scope:
        scope.fingerprint = ["glasscreen-unbacked", where]
        scope.set_tag("game.session", table.session_id)
        scope.set_context("claims", {"turn": turn, "where": where,
                                     "claims": [{"value": c.value, "text": c.text} for c in unbacked]})
        sentry_sdk.capture_message(f"Narration states a roll the table never made ({where})", level="warning")


def _flag_empty(table: Table, turn: int, rolls: int) -> None:
    """A run that ended normally with nothing to tell raises no exception, so the trace alone shows
    'Issues 0' (release v1's turn 7: 13 dice, then an empty reply). This puts the silent turn in Issues."""
    with sentry_sdk.new_scope() as scope:
        scope.fingerprint = ["glasscreen-empty-reply"]
        scope.set_tag("game.session", table.session_id)
        scope.set_context("turn", {"turn": turn, "rolls": rolls})
        sentry_sdk.capture_message("The game master sent an empty reply", level="warning")


def _passes(table: Table, turn: int, narration: str, where: str, bound: bool = True) -> bool:
    """Check words against the dice and the table; flag each failure to Sentry. True when clean.

    `bound`: the gate ties each hit point change to its roll, so damage told from a roll that
    paid for nothing can be caught. Without the gate (v2-no-gate) a change names no roll.
    """
    earlier = [r.as_dict() for r in table.ledger.rolls if r.turn < turn]
    mine = [r.as_dict() for r in table.ledger.for_turn(turn)]
    dealt = [e for e in table.hp_events if e["turn"] == turn]
    unbacked = [c for c in check_turn(narration, mine, earlier) if c.status == "unbacked"]
    hp, aliases = _table_view(table)
    contradicts = (check_state(narration, hp, aliases) + unnamed_falls(narration, hp, dealt, aliases)
                   + (undealt_damage(narration, mine, dealt) if bound else []))
    if unbacked:
        _flag_unbacked(table, turn, unbacked, where)
    if contradicts:
        _flag_state(table, turn, contradicts, where)
    return not (unbacked or contradicts)


async def play_turn(table: Table, gm: GameMaster, history: list[dict], player_text: str,
                    model: str, extra_attrs: dict | None = None) -> tuple[TurnRecord, list[dict]]:
    table.turn += 1
    turn = table.turn
    release = gm.release
    sentry_sdk.ai.set_conversation_id(table.session_id)
    new_trace()
    attrs = {"sentry.op": "game.turn", "game.session": table.session_id, "game.turn": turn,
             "game.model": model, "game.release": release, "game.player_text": player_text[:500],
             "game.mechanisms": ",".join(gm.mech.on()) or "none"}
    attrs.update(extra_attrs or {})
    started = time.perf_counter()
    narration, error, draft, recovered, resumed = "", None, None, None, None
    responses: list = []
    items: list = []
    user_msg = {"role": "user", "content": player_text}
    with sentry_sdk.traces.start_span(name=f"turn {turn}: {player_text[:60]}", attributes=attrs) as span:
        trace_id = span.trace_id
        full_history = None
        try:
            result = await Runner.run(gm.agent, [*history, user_msg], context=table, max_turns=MAX_AGENT_STEPS)
            responses += result.raw_responses
            items += result.new_items
            narration, stripped = strip_channel_tokens(result.final_output)
            if stripped:
                span.set_attribute("game.channel_tokens", stripped)
            full_history = result.to_input_list()
        except (MaxTurnsExceeded, ModelBehaviorError, APIError) as e:
            # APIError: the provider answered 529 or timed out mid-turn, after dice were rolled. Found
            # by the pre-registered traced run (results/expected_vs_found.json): it escaped this
            # function, the recap never ran, and the player was told nothing of 7 rolls.
            error = (f"MaxTurnsExceeded: the game master made {MAX_AGENT_STEPS} model calls without finishing the turn"
                     if isinstance(e, MaxTurnsExceeded) else f"{type(e).__name__}: {str(e)[:240]}")
            run_data = getattr(e, "run_data", None)
            if run_data is not None:  # the partial run: its tokens and tool calls happened and count
                responses += run_data.raw_responses
                items += run_data.new_items
            sentry_sdk.capture_exception(e)

        if not error and not narration.strip():
            _flag_empty(table, turn, len(table.ledger.for_turn(turn)))
            if gm.mech.resume and full_history is not None:
                # finish reason stop, no text, no tool call: the run ended, the turn did not
                try:
                    again = await Runner.run(gm.agent, [*full_history, {"role": "system", "content": RESUME_NOTE}],
                                             context=table, max_turns=RESUME_STEPS)
                    responses += again.raw_responses
                    items += again.new_items
                    narration, stripped = strip_channel_tokens(again.final_output)
                    if stripped:
                        span.set_attribute("game.channel_tokens", stripped)
                    full_history = again.to_input_list()
                    resumed = "replied" if narration.strip() else "silent"
                except (MaxTurnsExceeded, ModelBehaviorError, APIError) as e:
                    error = (f"MaxTurnsExceeded: the resumed run made {RESUME_STEPS} model calls without finishing the turn"
                             if isinstance(e, MaxTurnsExceeded) else f"{type(e).__name__}: {str(e)[:240]}")
                    run_data = getattr(e, "run_data", None)
                    if run_data is not None:
                        responses += run_data.raw_responses
                        items += run_data.new_items
                    sentry_sdk.capture_exception(e)
                    resumed = "error"
        if gm.mech.recap and (error or not narration.strip()):
            draft = narration or None
            narration, how = await _scribe(gm, table, turn, player_text, None, responses, items)
            recovered = "recap" if how == "scribe" else "ledger"
            if how == "scribe" and gm.mech.check and not _passes(table, turn, narration, "scribe", gm.mech.gate):
                narration, recovered = ledger_recap(table, turn), "ledger"
        elif gm.mech.check and narration.strip():
            if not _passes(table, turn, narration, "game master", gm.mech.gate):
                draft = narration
                narration, how = await _scribe(gm, table, turn, player_text, draft, responses, items)
                recovered = "rewrite" if how == "scribe" else "ledger"
                # the scribe's words face the same checks; when they fail too, the table prints its ledger
                if how == "scribe" and not _passes(table, turn, narration, "scribe", gm.mech.gate):
                    narration, recovered = ledger_recap(table, turn), "ledger"

        rolls = [r.as_dict() for r in table.ledger.for_turn(turn)]
        hp_events = [e for e in table.hp_events if e["turn"] == turn]
        blocks = [b for b in table.gate_blocks if b["turn"] == turn]
        span.set_attribute("game.rolls", len(rolls))
        span.set_attribute("game.gate_blocks", len(blocks))
        span.set_attribute("game.recovered", recovered or "no")
        span.set_attribute("game.resumed", resumed or "no")
        span.set_attribute("game.error", error or "")
        span.set_attribute("game.narration", narration[:2000])

    if gm.mech.compact:
        new_history = [*history, user_msg]
        if narration.strip():
            new_history.append({"role": "assistant", "content": narration})
        new_history = new_history[-2 * COMPACT_TURNS:]
    elif full_history is not None and recovered is None:
        new_history = full_history
    else:
        new_history = [*history, user_msg] + ([{"role": "assistant", "content": narration}] if narration.strip() else [])

    inp, out, cached, calls = _usage(responses)
    rec = TurnRecord(turn=turn, player=player_text, narration=narration, rolls=rolls, tool_calls=_tool_calls(items),
                     model=model, release=release, input_tokens=inp, output_tokens=out, cached_tokens=cached,
                     llm_calls=calls, seconds=round(time.perf_counter() - started, 3), trace_id=trace_id, error=error,
                     hp_events=hp_events, gate_blocks=blocks, recovered=recovered, draft=draft, resumed=resumed)
    table.log.append(rec)
    return rec, new_history
