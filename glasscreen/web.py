"""The live table: a stateless web API around the v2 game master.

The table's whole state (party, ledger, hit point record, history) travels with the browser,
zlib-compressed and signed with HMAC-SHA256, so the server keeps nothing between requests and
a player cannot edit a roll or a hit point. The dice are keyed (glasscreen/dice.py): the faces
of roll n are fixed by a key derived from the server secret and the session, so sending an old
state back replays the same dice. Refreshing is not rerolling.

Caps, because the model calls cost money (rule: patched, capped, watched):
  280 characters per player message, 40 turns per table, one turn in flight per visitor, and a
  daily model-spend cap (GLASSCREEN_DAILY_USD) checked before every turn against the cost Sentry
  recorded for this environment today. On the deployed table the cap fails closed: when Sentry's
  figure cannot be read, no new turn starts. Each turn in flight holds back a worst-case cost
  (worst_turn_usd) until it ends, taken in the same step as the check, so turns started together
  on one instance cannot slip past the cap between Sentry's readings.

Limits, stated: the in-flight guard and the reserve live in one instance's memory, so a script
spread over many instances is held back by the host's own rate limit, not by this file (a Vercel
firewall rule, "Turns per address": 8 POST /api/turn a minute per address, set 13 Dec 2026). And a
state is not used once only: sending an earlier state back replays its dice, which lets a player
who saved one see the next faces before choosing a move.

    uvicorn glasscreen.web:app --reload        # local; static page at http://127.0.0.1:8000/
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import ipaddress
import time
import zlib
from typing import Annotated

import sentry_sdk
from agents import set_tracing_disabled
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, StringConstraints

from .config import ROOT
from .gm_agent import build_game_master
from .session import COMPACT_TURNS, MAX_AGENT_STEPS, ledger_recap, play_turn
from .table import Creature, Table, TurnRecord
from .telemetry import init_sentry

RELEASE = "v2"
MODEL = os.environ.get("GLASSCREEN_LIVE_MODEL", "openai/gpt-oss-120b")
MAX_TURNS = int(os.environ.get("GLASSCREEN_MAX_TURNS", "40"))
TURN_SECONDS = 90   # a turn longer than this is stopped; the slowest pilot turn took 34 s
MAX_CHARS = 280
DEPLOYED = bool(os.environ.get("VERCEL"))   # Vercel sets VERCEL=1 in its functions
if DEPLOYED and not os.environ.get("GLASSCREEN_SECRET"):
    # each instance would make up its own secret, and a state signed by one would fail on the next
    raise RuntimeError("GLASSCREEN_SECRET is not set on this deployment.")
SECRET = (os.environ.get("GLASSCREEN_SECRET") or secrets.token_hex(32)).encode()
SCENARIO = json.loads((ROOT / "scenarios" / "salt_stair.json").read_text(encoding="utf-8"))
PUBLIC = ROOT / "public"

set_tracing_disabled(True)  # OpenAI's own trace exporter; Sentry's integration does not use it
ENVIRONMENT = os.environ.get("GLASSCREEN_ENV", "live")
TRACING = init_sentry(RELEASE, environment=ENVIRONMENT)
app = FastAPI(title="Glasscreen", docs_url=None, redoc_url=None)


# ---------- signed state ----------

def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def seal(payload: dict) -> str:
    body = zlib.compress(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(), 9)
    sig = hmac.new(SECRET, body, hashlib.sha256).digest()
    return f"{_b64(body)}.{_b64(sig)}"


def unseal(token: str) -> dict:
    try:
        body_s, sig_s = token.split(".", 1)
        body, sig = _unb64(body_s), _unb64(sig_s)
    except ValueError:
        raise HTTPException(400, "This table state is not one the server issued.")
    if not hmac.compare_digest(sig, hmac.new(SECRET, body, hashlib.sha256).digest()):
        raise HTTPException(400, "This table state was changed after the server signed it.")
    return json.loads(zlib.decompress(body))


def dice_key(session_id: str) -> bytes:
    return hmac.new(SECRET, f"dice:{session_id}".encode(), hashlib.sha256).digest()


# ---------- spend cap ----------
# Each server instance counts what its own turns cost, and that count is only one instance's.
# A serverless host runs several, so before a turn the server also asks Sentry what every chat
# span of this environment cost today (the cost attributes telemetry.py writes from Nebius's
# prices) and takes the larger of the two. Sentry's answer lags ingestion by minutes and is
# cached for SENTRY_SPEND_TTL seconds. On a local run, if Sentry cannot be read, the instance's own
# count stands. On the deployed table a figure older than SPEND_STALE seconds, or none, closes it.

_spent = {"day": "", "usd": 0.0}
_sentry_spend = {"day": "", "usd": 0.0, "at": 0.0, "ok_at": 0.0, "ok_day": "", "error": None}
_reserved = {"usd": 0.0}   # worst-case cost held for the turns this instance is playing now
SENTRY_SPEND_TTL = 60
SPEND_STALE = 600
WORST_CALL_INPUT = 25_000                 # input tokens of one long-history model call, rounded up
GM_MAX_OUTPUT, SCRIBE_MAX_OUTPUT = 2000, 3000   # the output budgets in gm_agent.py (release v2, the scribe)


def worst_turn_usd(model: str = MODEL) -> float:
    """The most one turn can cost: every model call the turn allows, each with a long history and its
    whole output budget, plus the scribe's call. Recorded gpt-oss-120b turns cost at most $0.0187.
    A model with no published price holds back $0.25 a turn."""
    if os.environ.get("GLASSCREEN_WORST_TURN_USD"):
        return float(os.environ["GLASSCREEN_WORST_TURN_USD"])
    from .config import load_prices
    p = load_prices().get(model)
    if not p:
        return 0.25
    call = lambda out: WORST_CALL_INPUT * p["input"] + out * p["output"]  # noqa: E731
    return MAX_AGENT_STEPS * call(GM_MAX_OUTPUT) + call(SCRIBE_MAX_OUTPUT)


WORST_TURN_USD = worst_turn_usd()


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def sentry_spend_today() -> float:
    """Today's model cost for this environment, as Sentry recorded it (UTC day), cached."""
    day, now = _today(), time.time()
    if _sentry_spend["day"] == day and now - _sentry_spend["at"] < SENTRY_SPEND_TTL:
        return _sentry_spend["usd"]
    org, token = os.environ.get("SENTRY_ORG"), os.environ.get("SENTRY_AUTH_TOKEN")
    if not (TRACING == "sentry" and org and token):
        return 0.0
    import httpx
    field = "sum(tags[gen_ai.cost.total_tokens,number])"
    try:
        r = httpx.get(f"{os.environ.get('SENTRY_API', 'https://sentry.io/api/0')}/organizations/{org}/events/",
                      headers={"Authorization": f"Bearer {token}"}, timeout=5,
                      params=[("dataset", "spans"), ("field", field),
                              ("query", f"environment:{ENVIRONMENT} span.op:gen_ai.chat"),
                              ("start", f"{day}T00:00:00Z"), ("end", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))])
        r.raise_for_status()
        usd = float((r.json().get("data") or [{}])[0].get(field) or 0.0)
        _sentry_spend.update(day=day, usd=usd, at=now, ok_at=now, ok_day=day, error=None)
    except Exception as e:  # noqa: BLE001  a failed read keeps the last answer, and says so in /api/health
        _sentry_spend.update(at=now, error=f"{type(e).__name__}: {str(e)[:120]}")
        if _sentry_spend["day"] != day:
            _sentry_spend.update(day=day, usd=0.0)
    return _sentry_spend["usd"]


def spend_read() -> bool:
    """True when this instance holds a reading of today's spend from Sentry, taken today and recently.
    (A failed read after 00:00 UTC moves the day on with $0; only a successful read moves ok_day.)"""
    return (_sentry_spend["ok_day"] == _today() and _sentry_spend["ok_at"] > 0
            and time.time() - _sentry_spend["ok_at"] < SPEND_STALE)


def spend_ok() -> tuple[bool, float, float]:
    """(a new turn may start, what today has cost so far plus what turns in flight may cost, the cap).
    It may call Sentry when its cached figure is older than SENTRY_SPEND_TTL."""
    cap = float(os.environ.get("GLASSCREEN_DAILY_USD", "3"))
    if _spent["day"] != _today():
        _spent.update(day=_today(), usd=0.0)
    spent = max(_spent["usd"], sentry_spend_today()) + _reserved["usd"]
    if DEPLOYED and not spend_read():
        return False, spent, cap
    return spent + WORST_TURN_USD <= cap, spent, cap


def add_spend(usd: float) -> None:
    if _spent["day"] != _today():
        _spent.update(day=_today(), usd=0.0)
    _spent["usd"] += usd


# ---------- one turn at a time per visitor ----------
# A turn takes seconds of model time. One address gets one turn in flight on an instance, so a
# script cannot fan a hundred turns out at once. The address is held in memory only, never logged.

_in_flight: set[str] = set()


def visitor(request: Request) -> str:
    """The visitor's address; an IPv6 address counts as its /64, which one connection holds whole."""
    fwd = request.headers.get("x-forwarded-for", "")
    addr = (fwd.split(",")[0].strip() or request.headers.get("x-real-ip")
            or (request.client.host if request.client else "unknown"))
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return addr
    if ip.version == 6 and ip.ipv4_mapped:   # ::ffff:203.0.113.9 is an IPv4 visitor on a dual-stack socket
        ip = ip.ipv4_mapped
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)


# ---------- views ----------

def public_table(t: Table) -> dict:
    s = t.status()
    return {"session": t.session_id, "turn": t.turn, "scene": s["scene"], "party": s["party"], "foes": s["foes"],
            "turns_left": max(0, MAX_TURNS - t.turn)}


def _who(t: Table, roller: str | None) -> str | None:
    """The creature a roll belongs to, by name or alias; None when it is no one at the table."""
    c = t.find(roller or "")
    return c.name if c else None


def public_turn(t: Table, rec) -> dict:
    by_id = {r.roll_id: r for r in t.ledger.rolls}
    return {
        "turn": rec.turn, "player": rec.player, "narration": rec.narration,
        "rolls": [{**{k: r[k] for k in ("roll_id", "dice", "roller", "reason", "faces", "modifier", "total", "span_id", "trace_id", "at")},
                   "who": _who(t, r["roller"])}
                  for r in rec.rolls],
        "hp_changes": [{"name": e["name"], "change": e["amount"], "hp_after": e["after"], "roll_id": e["roll_id"],
                        "dice": by_id[e["roll_id"]].dice if e.get("roll_id") in by_id else None} for e in rec.hp_events],
        "gate_blocks": [{"tool": b["tool"], "name": b["name"], "roll_id": b["roll_id"], "kind": b["kind"],
                         "message": b["message"]} for b in rec.gate_blocks],
        "recovered": rec.recovered, "draft": rec.draft, "error": rec.error,
        "trace_id": rec.trace_id, "seconds": rec.seconds, "model": rec.model,
        "tool_calls": [c["name"] for c in rec.tool_calls],
    }


def stopped_turn(t: Table, text: str, history: list[dict]) -> tuple[TurnRecord, list[dict]]:
    """The turn ran past TURN_SECONDS. The dice it rolled stand: the table tells them from its
    ledger, with no model. Sending the move again would roll new dice, which is a re-roll.
    The tokens of the stopped run are lost with it, so the day's spend counter misses them."""
    turn = t.turn
    narration = ledger_recap(t, turn)
    rec = TurnRecord(turn=turn, player=text, narration=narration, rolls=[r.as_dict() for r in t.ledger.for_turn(turn)],
                     tool_calls=[], model=MODEL, release=RELEASE, input_tokens=0, output_tokens=0, cached_tokens=0,
                     llm_calls=0, seconds=float(TURN_SECONDS), trace_id=None, error=f"stopped after {TURN_SECONDS} s",
                     hp_events=[e for e in t.hp_events if e["turn"] == turn],
                     gate_blocks=[b for b in t.gate_blocks if b["turn"] == turn], recovered="ledger")
    t.log.append(rec)
    history = [*history, {"role": "user", "content": text}, {"role": "assistant", "content": narration}]
    return rec, history[-2 * COMPACT_TURNS:]


# ---------- API ----------

class TurnIn(BaseModel):
    state: str
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_CHARS)]


@app.get("/api/health")
def health() -> dict:
    ok, spent, cap = spend_ok()
    return {"ok": True, "release": RELEASE, "model": MODEL, "tracing": TRACING, "spend_ok": ok, "max_turns": MAX_TURNS,
            "spend_read_from_sentry": spend_read() and _sentry_spend["error"] is None,
            "model_key": bool(os.environ.get("NEBIUS_API_KEY"))}


@app.post("/api/table")
def new_table() -> dict:
    sid = f"live-{secrets.token_hex(6)}"
    t = Table(sid, [Creature(**c) for c in SCENARIO["creatures"]], SCENARIO["scene"], key=dice_key(sid))
    return {"state": seal({"table": t.to_dict(), "history": []}), "table": public_table(t),
            "intro": SCENARIO["scene"]}


@app.post("/api/turn")
async def turn(body: TurnIn, request: Request) -> JSONResponse:
    st = unseal(body.state)
    t = Table.from_dict(st["table"], key=dice_key(st["table"]["session_id"]))
    if t.turn >= MAX_TURNS:
        raise HTTPException(429, f"This table has played its {MAX_TURNS} turns. Start a new one.")
    # Read Sentry's figure off the event loop first. The check and the reserve below then run with no
    # await between them, so two turns that start together cannot both take the last room under the cap.
    await asyncio.to_thread(sentry_spend_today)
    ok, spent, cap = spend_ok()   # the figure was just cached, so this makes no call to Sentry
    if not ok and DEPLOYED and not spend_read():
        raise HTTPException(503, "The table cannot read today's model spend from Sentry just now, so it is not "
                                 "starting new turns. Try again in a few minutes.")
    if not ok and spent - _reserved["usd"] + WORST_TURN_USD <= cap:
        raise HTTPException(503, "Turns being played right now are holding back the last of today's model budget. "
                                 "Try again in a minute.")
    if not ok:
        raise HTTPException(503, f"Today's model budget (${cap:.2f}) is spent. The table opens again at 00:00 UTC.")
    who = visitor(request)
    if who in _in_flight:
        raise HTTPException(429, "Your last move is still being played. Wait for it, then send the next one.")
    _in_flight.add(who)
    _reserved["usd"] += WORST_TURN_USD
    try:
        return await _play(t, st, body.text)
    finally:
        _reserved["usd"] = max(0.0, _reserved["usd"] - WORST_TURN_USD)
        _in_flight.discard(who)


def _public_error(error: str | None) -> str | None:
    """What a visitor is told about a failed model call: its kind, never the provider's own text.
    The provider's message stays with the exception Sentry captured."""
    if not error or error.startswith("stopped after") or error.startswith("MaxTurnsExceeded"):
        return error
    return f"{error.split(':', 1)[0]}: the model provider returned an error"


async def _play(t: Table, st: dict, text: str) -> JSONResponse:
    try:
        gm = build_game_master(MODEL, RELEASE)
    except RuntimeError as e:   # a copy run without NEBIUS_API_KEY: sending again would never work, so say why
        raise HTTPException(503, "This copy of the table has no model key, so it cannot play a turn. "
                                 "The replay at /replay.html works without one.") from e
    before = t.turn
    try:
        rec, history = await asyncio.wait_for(
            play_turn(t, gm, st.get("history", []), text, MODEL,
                      extra_attrs={"game.scenario": SCENARIO["id"], "game.live": True}),
            TURN_SECONDS)
    except TimeoutError:
        # the stopped run's tokens are lost with it, so the day's count takes the worst case instead
        add_spend(WORST_TURN_USD)
        # play_turn counts the turn before its first model call, so "nothing happened" is read from the ledger
        if t.turn == before or not (t.ledger.for_turn(t.turn) or any(b["turn"] == t.turn for b in t.gate_blocks)):
            raise HTTPException(504, f"The game master took longer than {TURN_SECONDS} seconds, so the table "
                                     "stopped the turn before any die was rolled. Send your move again.")
        rec, history = stopped_turn(t, text, st.get("history", []))
    else:
        from .config import load_prices
        p = load_prices().get(MODEL, {"input": 0, "cache_read": 0, "output": 0})
        add_spend((rec.input_tokens - rec.cached_tokens) * p["input"] + rec.cached_tokens * p["cache_read"]
                  + rec.output_tokens * p["output"])
    if TRACING:
        sentry_sdk.flush(timeout=5)  # a serverless function may freeze after the response
    rec.error = _public_error(rec.error)   # the state is signed, not encrypted: a visitor can read it
    t.log = t.log[-3:]  # the signed state carries the ledger and hit points; the turn log stays short
    return JSONResponse({"state": seal({"table": t.to_dict(), "history": history}),
                         "table": public_table(t), "turn": public_turn(t, rec)})


# ---------- a receipt, read back from Sentry ----------
# A die's receipt gives a span id and a trace id. The Sentry project is private, so a visitor cannot
# open them. This reads that one span back through Sentry's API and returns what Sentry holds, so the
# receipt can be checked against Sentry's own copy. It answers only for a tool span of this project,
# found by both its ids; a span Sentry has not indexed yet is "not there yet", never an error.

_TRACE_ID, _SPAN_ID = re.compile(r"[0-9a-f]{32}"), re.compile(r"[0-9a-f]{16}")
_span_cache: dict[tuple[str, str], dict] = {}   # a span Sentry returned does not change
_span_missing: dict[tuple[str, str], tuple[float, dict]] = {}   # "not there yet", kept for SPAN_MISSING_TTL seconds
SPAN_MISSING_TTL = 30
_span_reads: list[float] = []                   # when this instance last asked Sentry, for the limit below
SPAN_READS_PER_10S = 20
SPAN_FIELDS = ["id", "trace", "span.op", "span.description", "span.status", "span.duration", "precise.start_ts",
               "environment", "release", "gen_ai.tool.name", "gen_ai.tool.call.arguments", "gen_ai.tool.call.result"]


def _span_view(row: dict) -> dict:
    cut = lambda v: v if v is None or len(str(v)) <= 900 else str(v)[:900] + " (cut at 900 characters)"  # noqa: E731
    return {"span_id": row.get("id"), "trace_id": row.get("trace"), "op": row.get("span.op"),
            "name": row.get("span.description"), "status": row.get("span.status"),
            "duration_ms": row.get("span.duration"), "started": row.get("precise.start_ts"),
            "environment": row.get("environment"), "release": row.get("release"),
            "tool": row.get("gen_ai.tool.name"), "arguments": cut(row.get("gen_ai.tool.call.arguments")),
            "result": cut(row.get("gen_ai.tool.call.result"))}


@app.get("/api/span")
def read_span(trace: str, span: str) -> dict:
    if not (_TRACE_ID.fullmatch(trace) and _SPAN_ID.fullmatch(span)):
        raise HTTPException(422, "A trace id is 32 hex characters and a span id is 16.")
    if (trace, span) in _span_cache:
        return _span_cache[(trace, span)]
    now = time.time()
    missing = _span_missing.get((trace, span))
    if missing and now - missing[0] < SPAN_MISSING_TTL:   # another tab, or a reload, asking about the same span
        return missing[1]
    org, token = os.environ.get("SENTRY_ORG"), os.environ.get("SENTRY_AUTH_TOKEN")
    if not (org and token):
        raise HTTPException(503, "This server has no read access to Sentry, so it cannot read a span back.")
    _span_reads[:] = [t for t in _span_reads if now - t < 10]
    if len(_span_reads) >= SPAN_READS_PER_10S:
        raise HTTPException(429, "Too many spans were read back in the last ten seconds. Ask again in a moment.")
    _span_reads.append(now)
    import httpx
    try:
        r = httpx.get(f"{os.environ.get('SENTRY_API', 'https://sentry.io/api/0')}/organizations/{org}/events/",
                      headers={"Authorization": f"Bearer {token}"}, timeout=10,
                      params=[("dataset", "spans"), ("statsPeriod", "30d"), ("per_page", "2"),
                              ("query", f"trace:{trace} id:{span} project:{os.environ.get('SENTRY_PROJECT', 'glasscreen')}")]
                      + [("field", f) for f in SPAN_FIELDS])
        r.raise_for_status()
        rows = r.json().get("data") or []
    except Exception as e:  # noqa: BLE001  Sentry could not be read: say so, never "no such span"
        raise HTTPException(502, f"Sentry could not be read just now ({type(e).__name__}). The ids on the receipt are still the record.")
    read_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    row = next((x for x in rows if x.get("id") == span and x.get("span.op") == "gen_ai.execute_tool"), None)
    if row is None:
        out = {"found": False, "read_at": read_at,
               "why": "Sentry does not return this span yet. A span is usually readable a few minutes after its roll."}
        if len(_span_missing) > 2000:
            _span_missing.clear()
        _span_missing[(trace, span)] = (time.time(), out)   # timed from Sentry's answer, not the question
        return out
    out = {"found": True, "read_at": read_at, "span": _span_view(row)}
    if len(_span_cache) < 2000:
        _span_cache[(trace, span)] = out
    return out


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PUBLIC / "index.html")


@app.get("/{name:path}")
def static(name: str) -> FileResponse:
    root = PUBLIC.resolve()
    p = (root / name).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        if name.startswith("api/"):
            raise HTTPException(404)
        return FileResponse(root / "404.html", status_code=404)
    if p.suffix in (".woff2", ".webp", ".png", ".svg"):
        return FileResponse(p, headers={"Cache-Control": "public, max-age=604800"})
    return FileResponse(p)
