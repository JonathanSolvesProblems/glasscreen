"""Save every narration check event of the record runs, as Sentry holds it, to devpost/sentry/checks.json.

The words checks (glasscreen/session.py: _flag_state, _flag_unbacked) send one Sentry event per failed
check, with a `claims` context that says what the words said and what the table held. The turn record
keeps no draft of words that failed, so Sentry's event is the only place the reason is kept. This saves
every such event of environment `eval` (the two record runs and nothing else): issue, title, release,
session, trace, and the claims. eval/export_replay.py reads it for the replay's release v2 turn.

    python tools/sentry_checks.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from eval.from_sentry import API  # noqa: E402

PROJECT = "glasscreen"
TITLES = ("Narration contradicts the table", "Narration states a roll the table never made")


def _client() -> httpx.Client:
    return httpx.Client(base_url=API, timeout=60,
                        headers={"Authorization": f"Bearer {os.environ['SENTRY_AUTH_TOKEN']}"})


def _pages(client: httpx.Client, path: str, params: dict) -> list:
    out, cursor = [], None
    while True:
        p = dict(params, **({"cursor": cursor} if cursor else {}))
        for _ in range(6):
            r = client.get(path, params=p)
            if r.status_code != 429:
                break
            time.sleep(float(r.headers.get("Retry-After", "5")))
        r.raise_for_status()
        out += r.json()
        nxt = r.links.get("next", {})
        if nxt.get("results") != "true":
            return out
        cursor = nxt["cursor"]


def main() -> None:
    org = os.environ["SENTRY_ORG"]
    client = _client()
    issues = _pages(client, f"/projects/{org}/{PROJECT}/issues/",
                    {"query": "Narration", "statsPeriod": "", "limit": 100})
    keep = [i for i in issues if i["title"].startswith(TITLES)]
    saved = []
    for issue in keep:
        events = _pages(client, f"/organizations/{org}/issues/{issue['id']}/events/",
                        {"full": "true", "environment": "eval", "limit": 100})
        for e in events:
            tags = {t["key"]: t["value"] for t in e.get("tags", [])}
            ctx = e.get("contexts", {})
            claims = ctx.get("claims") or {}
            saved.append({"issue": issue["shortId"], "title": e.get("title"), "event_id": e.get("eventID") or e.get("id"),
                          "at": e.get("dateCreated"), "release": tags.get("release"),
                          "session": tags.get("game.session"), "trace_id": (ctx.get("trace") or {}).get("trace_id"),
                          "turn": claims.get("turn"), "where": claims.get("where"), "claims": claims.get("claims", [])})
    saved.sort(key=lambda x: (x["session"] or "", x["turn"] or 0, x["at"] or ""))
    out = {"read_from": f"GET /organizations/{{org}}/issues/{{id}}/events/?full=true&environment=eval",
           "issues": [{"issue": i["shortId"], "title": i["title"]} for i in keep],
           "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "events": saved}
    path = ROOT / "devpost" / "sentry" / "checks.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{path.relative_to(ROOT)}: {len(saved)} events in {len(keep)} issues")
    for i in keep:
        n = sum(1 for s in saved if s["issue"] == i["shortId"])
        print(f"  {i['shortId']}  {n:>3}  {i['title']}")


if __name__ == "__main__":
    main()
