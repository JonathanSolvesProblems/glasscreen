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
