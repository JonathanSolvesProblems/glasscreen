"""The live table's state is signed: an edited roll or hit point is refused, and an old state replays the same dice."""
import json
import zlib

from fastapi.testclient import TestClient

from glasscreen import web
from glasscreen.table import Table

client = TestClient(web.app)


def test_new_table_is_signed_and_opens():
    r = client.post("/api/table").json()
    st = web.unseal(r["state"])
    assert st["table"]["turn"] == 0 and r["table"]["turns_left"] == web.MAX_TURNS
    assert {p["name"] for p in r["table"]["party"]} == {"Brannoc", "Wisp"}


def test_edited_state_is_refused():
    st = web.unseal(client.post("/api/table").json()["state"])
    st["table"]["creatures"][0]["hp"] = 999
    body = web._b64(zlib.compress(json.dumps(st).encode()))
    forged = f"{body}.{client.post('/api/table').json()['state'].split('.')[1]}"
    r = client.post("/api/turn", json={"state": forged, "text": "Brannoc attacks."})
    assert r.status_code == 400 and "changed" in r.json()["detail"]


def test_replayed_state_rolls_the_same_dice():
    st = web.unseal(client.post("/api/table").json()["state"])
    key = web.dice_key(st["table"]["session_id"])
    a, b = Table.from_dict(st["table"], key=key), Table.from_dict(st["table"], key=key)
    assert [a.roll("1d20+4", "Brannoc", "axe").total for _ in range(3)] == [b.roll("1d20+4", "Brannoc", "axe").total for _ in range(3)]


def test_long_message_is_refused():
    state = client.post("/api/table").json()["state"]
    assert client.post("/api/turn", json={"state": state, "text": "x" * (web.MAX_CHARS + 1)}).status_code == 422


def test_static_serves_subfolders_and_refuses_escape():
    assert client.get("/fonts/fragment-mono.woff2").status_code == 200
    assert client.get("/fonts/../../glasscreen/web.py").status_code == 404
    assert client.get("/%2e%2e/glasscreen/web.py").status_code == 404
    assert client.get("/nothing-here.css").status_code == 404
    # a lost reader gets the 404 page, never the file they asked for outside public/; the API stays JSON
    r = client.get("/fonts/../../glasscreen/web.py")
    assert "Nothing was recorded at this address" in r.text and "SECRET" not in r.text
    assert client.get("/api/nope").headers["content-type"].startswith("application/json")


def test_a_turn_that_runs_too_long_is_stopped_with_a_reason(monkeypatch):
    import asyncio

    async def hangs(*a, **k):
        await asyncio.sleep(5)

    monkeypatch.setattr(web, "play_turn", hangs)
    monkeypatch.setattr(web, "build_game_master", lambda *a, **k: None)
    monkeypatch.setattr(web, "TURN_SECONDS", 0.05)
    state = client.post("/api/table", json={}).json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Wisp listens at the stair"})
    assert r.status_code == 504
    assert "stopped the turn before any die was rolled" in r.json()["detail"]


def _sentry_answers(monkeypatch, answer):
    """Point the spend check at a fake Sentry API that returns `answer` (a number, or an exception)."""
    import httpx

    calls = []

    def fake_get(url, headers=None, timeout=None, params=None):
        calls.append(dict(params))
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(200, json={"data": [{"sum(tags[gen_ai.cost.total_tokens,number])": answer}]},
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(web, "TRACING", "sentry")
    monkeypatch.setenv("SENTRY_ORG", "org")
    monkeypatch.setenv("SENTRY_AUTH_TOKEN", "token")
    monkeypatch.setenv("GLASSCREEN_DAILY_USD", "3")
    monkeypatch.setitem(web._sentry_spend, "day", "")
    monkeypatch.setitem(web._sentry_spend, "ok_day", "")
    monkeypatch.setitem(web._spent, "day", web._today())
    monkeypatch.setitem(web._spent, "usd", 0.5)
    return calls


def test_spend_cap_reads_what_every_instance_spent_from_sentry(monkeypatch):
    """This instance spent $0.50, but Sentry holds $3.20 for the environment today: the table closes."""
    calls = _sentry_answers(monkeypatch, 3.2)
    ok, spent, cap = web.spend_ok()
    assert (ok, spent, cap) == (False, 3.2, 3.0)
    assert calls[0]["query"] == f"environment:{web.ENVIRONMENT} span.op:gen_ai.chat"
    assert calls[0]["start"] == f"{web._today()}T00:00:00Z"
    web.spend_ok()
    assert len(calls) == 1  # cached, not one Sentry call per turn
    state = client.post("/api/table").json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Brannoc attacks."})
    assert r.status_code == 503 and "budget" in r.json()["detail"]


def test_spend_cap_keeps_its_own_count_when_sentry_cannot_be_read(monkeypatch):
    import httpx

    _sentry_answers(monkeypatch, httpx.ConnectTimeout("no route"))
    ok, spent, _ = web.spend_ok()
    assert ok and spent == 0.5
    assert client.get("/api/health").json()["spend_read_from_sentry"] is False


def test_one_turn_in_flight_per_visitor(monkeypatch):
    monkeypatch.setattr(web, "spend_ok", lambda: (True, 0.0, 3.0))
    monkeypatch.setattr(web, "_in_flight", {"203.0.113.9"})
    state = client.post("/api/table").json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Wisp listens."}, headers={"x-forwarded-for": "203.0.113.9"})
    assert r.status_code == 429 and "still being played" in r.json()["detail"]


def test_dice_rolled_before_the_time_limit_stand(monkeypatch):
    """A turn stopped at TURN_SECONDS after it rolled is told from the ledger and the state moves on,
    so sending the move again cannot roll the same action twice."""
    import asyncio

    async def rolls_then_hangs(t, gm, history, text, model, extra_attrs=None):
        t.turn += 1
        t.roll("1d20+5", "Wisp", "listen at the stair")
        await asyncio.sleep(5)

    monkeypatch.setattr(web, "play_turn", rolls_then_hangs)
    monkeypatch.setattr(web, "build_game_master", lambda *a, **k: None)
    monkeypatch.setattr(web, "TURN_SECONDS", 0.05)
    state = client.post("/api/table", json={}).json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Wisp listens at the stair"})
    assert r.status_code == 200
    turn = r.json()["turn"]
    assert turn["recovered"] == "ledger" and turn["error"].startswith("stopped after")
    assert len(turn["rolls"]) == 1 and f"= {turn['rolls'][0]['total']}" in turn["narration"]
    assert web.unseal(r.json()["state"])["table"]["turn"] == 1


def _sentry_span(monkeypatch, rows=None, error=None):
    """Point the span read-back at a fake Sentry API."""
    import httpx

    calls = []

    def fake_get(url, headers=None, timeout=None, params=None):
        calls.append(dict(params))
        if error:
            raise error
        return httpx.Response(200, json={"data": rows or []}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setenv("SENTRY_ORG", "org")
    monkeypatch.setenv("SENTRY_AUTH_TOKEN", "token")
    monkeypatch.setattr(web, "_span_cache", {})
    monkeypatch.setattr(web, "_span_missing", {})
    monkeypatch.setattr(web, "_span_reads", [])
    return calls


TRACE, SPAN = "53f9fcdb29f6432db15ee030545959b8", "838ab294ca76b07d"
ROW = {"id": SPAN, "trace": TRACE, "span.op": "gen_ai.execute_tool", "span.description": "execute_tool roll_dice",
       "span.status": "ok", "span.duration": 0.49, "precise.start_ts": 1796929038.1, "environment": "live",
       "release": "glasscreen@1.0.0+v2", "gen_ai.tool.name": "roll_dice",
       "gen_ai.tool.call.arguments": '{"dice": "1d20+4"}', "gen_ai.tool.call.result": '{"roll_id": "r9", "total": 16}'}


def test_a_receipt_reads_its_span_back_from_sentry(monkeypatch):
    calls = _sentry_span(monkeypatch, [ROW])
    r = client.get(f"/api/span?trace={TRACE}&span={SPAN}").json()
    assert r["found"] and r["span"]["name"] == "execute_tool roll_dice" and r["span"]["result"] == '{"roll_id": "r9", "total": 16}'
    assert calls[0]["query"] == f"trace:{TRACE} id:{SPAN} project:glasscreen"   # one span, this project only
    client.get(f"/api/span?trace={TRACE}&span={SPAN}")
    assert len(calls) == 1   # a span Sentry returned is kept, not asked for again


def test_a_span_sentry_does_not_hold_yet_is_not_an_error_and_not_a_failed_read(monkeypatch):
    import httpx

    calls = _sentry_span(monkeypatch, [])
    r = client.get(f"/api/span?trace={TRACE}&span={SPAN}")
    assert r.status_code == 200 and r.json()["found"] is False and "yet" in r.json()["why"]
    client.get(f"/api/span?trace={TRACE}&span={SPAN}")
    assert len(calls) == 1   # "not there yet" is kept for half a minute: open receipts re-ask every 30 s
    _sentry_span(monkeypatch, error=httpx.ConnectTimeout("no route"))
    r = client.get(f"/api/span?trace={TRACE}&span={SPAN}")
    assert r.status_code == 502 and "could not be read" in r.json()["detail"]


def test_span_read_back_answers_only_for_tool_spans_and_well_formed_ids(monkeypatch):
    calls = _sentry_span(monkeypatch, [{**ROW, "span.op": "gen_ai.chat"}])
    assert client.get(f"/api/span?trace={TRACE}&span={SPAN}").json()["found"] is False   # a prompt is not a receipt
    for trace, span in (("x" * 32, SPAN), (TRACE, "838ab294"), (TRACE + " OR 1", SPAN), (TRACE, SPAN.upper()),
                        (TRACE[:31] + "\n", SPAN), (TRACE, SPAN[:15] + "\n")):
        assert client.get("/api/span", params={"trace": trace, "span": span}).status_code == 422
    assert len(calls) == 1   # a malformed id never reaches Sentry


def test_span_read_back_is_limited_per_instance(monkeypatch):
    import time

    _sentry_span(monkeypatch, [])
    monkeypatch.setattr(web, "_span_reads", [time.time()] * web.SPAN_READS_PER_10S)
    assert client.get(f"/api/span?trace={TRACE}&span={SPAN}").status_code == 429


# ---------- found by the security review of 13 Dec 2026 ----------

def test_deployed_table_refuses_turns_when_sentry_spend_cannot_be_read(monkeypatch):
    """On the deployed table the cap fails closed: no reading of today's spend, no new turn."""
    import httpx

    _sentry_answers(monkeypatch, httpx.ConnectTimeout("no route"))
    monkeypatch.setattr(web, "DEPLOYED", True)
    monkeypatch.setitem(web._sentry_spend, "ok_at", 0.0)
    ok, _, _ = web.spend_ok()
    assert not ok and client.get("/api/health").json()["spend_read_from_sentry"] is False
    state = client.post("/api/table").json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Brannoc attacks."})
    assert r.status_code == 503 and "cannot read today's model spend" in r.json()["detail"]


def test_turns_in_flight_hold_back_their_worst_case_cost(monkeypatch):
    _sentry_answers(monkeypatch, 2.9)
    monkeypatch.setattr(web, "WORST_TURN_USD", 0.05)
    assert web.spend_ok()[0]   # $2.90 + one worst-case turn ($0.05) fits under $3
    monkeypatch.setitem(web._reserved, "usd", 2 * web.WORST_TURN_USD)
    ok, spent, _ = web.spend_ok()
    assert not ok and abs(spent - 3.0) < 1e-9   # two turns already playing leave no room for a third


def test_turns_that_start_together_cannot_share_the_last_room_under_the_cap(monkeypatch):
    """Found by the code review of 13 Dec 2026: six turns sent at once all started when there was room
    for one, because the reserve was taken after an await. The check and the reserve are now one step."""
    import asyncio

    import httpx
    from fastapi.responses import JSONResponse

    _sentry_answers(monkeypatch, 2.92)   # $2.92 + $0.05 fits under $3; a second $0.05 does not
    monkeypatch.setattr(web, "WORST_TURN_USD", 0.05)
    started = []

    async def plays(t, st, text):
        started.append(text)
        await asyncio.sleep(0.2)
        return JSONResponse({"ok": True})

    monkeypatch.setattr(web, "_play", plays)
    state = client.post("/api/table").json()["state"]

    async def six():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web.app), base_url="http://t") as c:
            return await asyncio.gather(*[c.post("/api/turn", json={"state": state, "text": f"move {i}"},
                                                 headers={"x-forwarded-for": f"203.0.113.{i}"}) for i in range(6)])
    codes = sorted(r.status_code for r in asyncio.run(six()))
    assert len(started) == 1 and codes == [200, 503, 503, 503, 503, 503]
    assert web._reserved["usd"] == 0.0   # every reserve is handed back


def test_a_failed_read_after_midnight_does_not_open_the_table(monkeypatch):
    """Found by the code review: yesterday's good reading kept a failed read at 00:00 UTC looking fresh."""
    import time

    import httpx

    _sentry_answers(monkeypatch, httpx.ConnectTimeout("no route"))
    monkeypatch.setattr(web, "DEPLOYED", True)
    yesterday = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 86400))
    monkeypatch.setitem(web._sentry_spend, "day", yesterday)
    monkeypatch.setitem(web._sentry_spend, "ok_day", yesterday)
    monkeypatch.setitem(web._sentry_spend, "ok_at", time.time() - 10)
    monkeypatch.setitem(web._sentry_spend, "at", 0.0)
    assert web.spend_ok()[0] is False and web.spend_read() is False


def test_the_worst_case_turn_follows_the_live_models_price():
    from glasscreen.config import load_prices

    p = load_prices()["openai/gpt-oss-120b"]
    want = web.MAX_AGENT_STEPS * (25_000 * p["input"] + 2000 * p["output"]) + 25_000 * p["input"] + 3000 * p["output"]
    assert abs(web.worst_turn_usd("openai/gpt-oss-120b") - want) < 1e-12
    assert web.worst_turn_usd("openai/gpt-oss-120b") > 4 * 0.0187   # the dearest recorded turn, with room
    assert web.worst_turn_usd("no/such-model") == 0.25


def test_a_blank_move_is_refused_before_any_model_call():
    state = client.post("/api/table").json()["state"]
    assert client.post("/api/turn", json={"state": state, "text": "   "}).status_code == 422


def test_a_turn_stopped_before_any_roll_is_not_used_up(monkeypatch):
    """play_turn counts the turn before its first model call; a stop with nothing rolled hands it back."""
    import asyncio

    async def counts_then_hangs(t, gm, history, text, model, extra_attrs=None):
        t.turn += 1
        await asyncio.sleep(5)

    monkeypatch.setattr(web, "play_turn", counts_then_hangs)
    monkeypatch.setattr(web, "build_game_master", lambda *a, **k: None)
    monkeypatch.setattr(web, "spend_ok", lambda: (True, 0.0, 3.0))
    monkeypatch.setattr(web, "TURN_SECONDS", 0.05)
    state = client.post("/api/table").json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Wisp listens at the stair"})
    assert r.status_code == 504 and "before any die was rolled" in r.json()["detail"]


def test_a_visitor_is_told_the_kind_of_provider_error_not_its_text():
    assert web._public_error("APIError: Error code: 529 - {'detail': 'overloaded', 'host': 'n2'}") == \
        "APIError: the model provider returned an error"
    assert web._public_error("stopped after 90 s") == "stopped after 90 s"
    assert web._public_error(None) is None


def test_an_ipv6_visitor_counts_as_their_64():
    from starlette.requests import Request

    def req(addr):
        return Request({"type": "http", "headers": [(b"x-forwarded-for", addr.encode())], "client": None})
    assert web.visitor(req("2001:db8:1:2::a")) == web.visitor(req("2001:db8:1:2:ffff::9")) == "2001:db8:1:2::/64"
    assert web.visitor(req("203.0.113.9")) == "203.0.113.9"
    # an IPv4 visitor seen on a dual-stack socket keeps its own address, not ::/64 shared with every other
    assert web.visitor(req("::ffff:203.0.113.9")) == "203.0.113.9"
    assert web.visitor(req("::ffff:198.51.100.7")) == "198.51.100.7"


def test_only_turns_are_traced_from_the_web_server():
    from glasscreen.telemetry import sample

    def http(method, path):
        return {"asgi_scope": {"type": "http", "method": method, "path": path}, "transaction_context": {}}
    assert sample(http("POST", "/api/turn")) == 1.0
    assert sample(http("GET", "/")) == sample(http("POST", "/api/table")) == sample(http("GET", "/api/span")) == 0.0
    # In the web server a game.turn span is a child of the POST /api/turn span and takes its decision, so
    # the sampler is asked only about the request. In the eval runner game.turn is the root, and it is kept.
    assert sample({"transaction_context": {"op": "game.turn"}}) == 1.0
    assert sample({"transaction_context": {"op": None}, "parent_sampled": None}) == 1.0   # the record runs


def test_the_csp_allows_exactly_the_inline_theme_script():
    import base64
    import hashlib
    import re

    from glasscreen.config import ROOT

    csp = next(h["value"] for h in json.loads((ROOT / "vercel.json").read_text())["headers"][0]["headers"]
               if h["key"] == "Content-Security-Policy")
    assert "'unsafe-inline'" not in csp.split("script-src", 1)[1].split(";", 1)[0]
    import shutil
    import subprocess

    for page in ("index.html", "replay.html", "404.html"):
        # the hash is of LF bytes, so the deploy must ship LF: git archive follows .gitattributes, not the
        # machine's core.autocrlf (found by the code review: a CRLF archive broke the hash on the live site)
        if shutil.which("git") and (ROOT / ".git").exists():
            attr = subprocess.run(["git", "-C", str(ROOT), "check-attr", "eol", f"public/{page}"],
                                  capture_output=True, text=True).stdout
            assert attr.strip().endswith("eol: lf"), attr
        html = (ROOT / "public" / page).read_bytes().decode("utf-8").replace("\r\n", "\n")
        for body in re.findall(r"<script>(.*?)</script>", html, re.S):
            digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
            assert f"'sha256-{digest}'" in csp, page


def test_a_copy_without_a_model_key_says_so(monkeypatch):
    # found by a fresh clone run with no keys: the turn crashed with a 500 and health said the table was open
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)
    client = TestClient(web.app)
    assert client.get("/api/health").json()["model_key"] is False
    state = client.post("/api/table").json()["state"]
    r = client.post("/api/turn", json={"state": state, "text": "Wisp listens at the stair"})
    assert r.status_code == 503 and "no model key" in r.json()["detail"]
    assert web._reserved["usd"] == 0 and not web._in_flight


def test_a_live_roll_keeps_its_time():
    # the page says a die rolled under five minutes ago may not be in Sentry yet; it reads the roll's `at`
    from glasscreen.table import Creature, TurnRecord
    t = Table("s1", [Creature(**c) for c in web.SCENARIO["creatures"]], web.SCENARIO["scene"], key=web.dice_key("s1"))
    t.turn = 1
    r = t.roll("1d20+4", "Brannoc", "attack")
    rec = TurnRecord(turn=1, player="x", narration="y", rolls=[r.as_dict()], tool_calls=[], model="m", release="v2",
                     input_tokens=0, output_tokens=0, cached_tokens=0, llm_calls=1, seconds=0.1, trace_id=None)
    out = web.public_turn(t, rec)["rolls"][0]
    assert abs(out["at"] - r.at) < 1e-6
