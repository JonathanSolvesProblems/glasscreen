"""The live table: a stateless web API around the v2 game master.

The table's whole state (party, ledger, hit point record, history) travels with the browser,
zlib-compressed and signed with HMAC-SHA256, so the server keeps nothing between requests and
a player cannot edit a roll or a hit point. The dice are keyed (glasscreen/dice.py): the faces
of roll n are fixed by a key derived from the server secret and the session, so sending an old
state back replays the same dice. Refreshing is not rerolling.

Caps, because the model calls cost money (rule: patched, capped, watched):
  280 characters per player message, 40 turns per table, one turn in flight per visitor, and a
  daily model-spend cap (GLASSCREEN_DAILY_USD) checked before every turn against the cost Sentry
  recorded for this environment today.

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
import time
import zlib
from pathlib import Path

import sentry_sdk
from agents import set_tracing_disabled
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .config import ROOT
from .gm_agent import build_game_master
from .session import COMPACT_TURNS, ledger_recap, play_turn
from .table import Creature, Table, TurnRecord
from .telemetry import init_sentry

RELEASE = "v2"
MODEL = os.environ.get("GLASSCREEN_LIVE_MODEL", "openai/gpt-oss-120b")
MAX_TURNS = int(os.environ.get("GLASSCREEN_MAX_TURNS", "40"))
TURN_SECONDS = 90   # a turn longer than this is stopped; the slowest pilot turn took 34 s
MAX_CHARS = 280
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
# cached for SENTRY_SPEND_TTL seconds; if Sentry cannot be read, the instance's own count stands.

_spent = {"day": "", "usd": 0.0}
_sentry_spend = {"day": "", "usd": 0.0, "at": 0.0, "error": None}
SENTRY_SPEND_TTL = 60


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
        _sentry_spend.update(day=day, usd=usd, at=now, error=None)
    except Exception as e:  # noqa: BLE001  a failed read keeps the last answer, and says so in /api/health
        _sentry_spend.update(at=now, error=f"{type(e).__name__}: {str(e)[:120]}")
        if _sentry_spend["day"] != day:
            _sentry_spend.update(day=day, usd=0.0)
    return _sentry_spend["usd"]


def spend_ok() -> tuple[bool, float, float]:
    cap = float(os.environ.get("GLASSCREEN_DAILY_USD", "3"))
    if _spent["day"] != _today():
        _spent.update(day=_today(), usd=0.0)
    spent = max(_spent["usd"], sentry_spend_today())
    return spent < cap, spent, cap


def add_spend(usd: float) -> None:
    if _spent["day"] != _today():
        _spent.update(day=_today(), usd=0.0)
    _spent["usd"] += usd


# ---------- one turn at a time per visitor ----------
# A turn takes seconds of model time. One address gets one turn in flight on an instance, so a
# script cannot fan a hundred turns out at once. The address is held in memory only, never logged.

_in_flight: set[str] = set()


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or request.headers.get("x-real-ip")
            or (request.client.host if request.client else "unknown"))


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
        "rolls": [{**{k: r[k] for k in ("roll_id", "dice", "roller", "reason", "faces", "modifier", "total", "span_id", "trace_id")},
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
    text: str = Field(min_length=1, max_length=MAX_CHARS)


@app.get("/api/health")
def health() -> dict:
    ok, spent, cap = spend_ok()
    return {"ok": True, "release": RELEASE, "model": MODEL, "tracing": TRACING, "spend_ok": ok, "max_turns": MAX_TURNS,
            "spend_read_from_sentry": _sentry_spend["error"] is None and _sentry_spend["day"] == _today()}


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
    ok, spent, cap = await asyncio.to_thread(spend_ok)
    if not ok:
        raise HTTPException(503, f"Today's model budget (${cap:.2f}) is spent. The table opens again at 00:00 UTC.")
    who = visitor(request)
    if who in _in_flight:
        raise HTTPException(429, "Your last move is still being played. Wait for it, then send the next one.")
    _in_flight.add(who)
    try:
        return await _play(t, st, body.text.strip())
    finally:
        _in_flight.discard(who)


async def _play(t: Table, st: dict, text: str) -> JSONResponse:
    gm = build_game_master(MODEL, RELEASE)
    before = t.turn
    try:
        rec, history = await asyncio.wait_for(
            play_turn(t, gm, st.get("history", []), text, MODEL,
                      extra_attrs={"game.scenario": SCENARIO["id"], "game.live": True}),
            TURN_SECONDS)
    except TimeoutError:
        if t.turn == before:  # the turn never started, so nothing was rolled
            raise HTTPException(504, f"The game master took longer than {TURN_SECONDS} seconds to start, so the table "
                                     "stopped the turn before any die was rolled. Send your move again.")
        rec, history = stopped_turn(t, text, st.get("history", []))
    from .config import load_prices
    p = load_prices().get(MODEL, {"input": 0, "cache_read": 0, "output": 0})
    add_spend((rec.input_tokens - rec.cached_tokens) * p["input"] + rec.cached_tokens * p["cache_read"]
              + rec.output_tokens * p["output"])
    if TRACING:
        sentry_sdk.flush(timeout=5)  # a serverless function may freeze after the response
    t.log = t.log[-3:]  # the signed state carries the ledger and hit points; the turn log stays short
    return JSONResponse({"state": seal({"table": t.to_dict(), "history": history}),
                         "table": public_table(t), "turn": public_turn(t, rec)})


# ---------- a receipt, read back from Sentry ----------
# A die's receipt gives a span id and a trace id. The Sentry project is private, so a visitor cannot
# open them. This reads that one span back through Sentry's API and returns what Sentry holds, so the
# receipt can be checked against Sentry's own copy. It answers only for a tool span of this project,
# found by both its ids; a span Sentry has not indexed yet is "not there yet", never an error.

_HEX = re.compile(r"^[0-9a-f]+$")
_span_cache: dict[tuple[str, str], dict] = {}   # a span Sentry returned does not change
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
    if not (len(trace) == 32 and len(span) == 16 and _HEX.match(trace) and _HEX.match(span)):
        raise HTTPException(422, "A trace id is 32 hex characters and a span id is 16.")
    if (trace, span) in _span_cache:
        return _span_cache[(trace, span)]
    org, token = os.environ.get("SENTRY_ORG"), os.environ.get("SENTRY_AUTH_TOKEN")
    if not (org and token):
        raise HTTPException(503, "This server has no read access to Sentry, so it cannot read a span back.")
    now = time.time()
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
        return {"found": False, "read_at": read_at,
                "why": "Sentry does not return this span yet. A span is usually readable a few minutes after its roll."}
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
