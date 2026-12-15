"""Save the empty-reply warning as Sentry holds it, for the demo run that showed it firing.

    .venv/Scripts/python.exe tools/empty_reply_issue.py results/runs/v1/20261213T161807Z
    .venv/Scripts/python.exe tools/empty_reply_issue.py results/runs/v1/20261215T094121Z devpost/sentry/empty_reply_issue_reasons.json

The warning "The game master sent an empty reply" was added after the record runs, so their issues
don't have it. This reads the issue from Sentry's API in the run's environment, and its events with
the trace each came from, and writes devpost/sentry/empty_reply_issue.json beside the turns of the
run that sent an empty reply with nothing raised, so tools/check_claims.py can hold the post's
sentence against both. Read-only token; it refuses to write when Sentry has no such issue.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
from eval.from_sentry import API  # noqa: E402

TITLE = "The game master sent an empty reply"
OUT = ROOT / "devpost" / "sentry" / "empty_reply_issue.json"


def main() -> None:
    run = Path(sys.argv[1]).resolve()
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    env = summary["environment"]
    quiet = []
    for f in sorted(run.glob("*__s*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for t in d["log"]:
            if not (t.get("narration") or "").strip() and not t.get("error"):
                quiet.append({"session": d["session_id"], "file": f.relative_to(ROOT).as_posix(), "turn": t["turn"],
                              "llm_calls": t.get("llm_calls"), "rolls": len(t.get("rolls", [])), "trace_id": t.get("trace_id")})
    org = os.environ["SENTRY_ORG"]
    c = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {os.environ['SENTRY_AUTH_TOKEN']}"}, timeout=60)
    r = c.get(f"/organizations/{org}/issues/", params={"query": f'"{TITLE}"', "statsPeriod": "30d", "environment": env})
    r.raise_for_status()
    issues = [i for i in r.json() if i.get("title") == TITLE]
    if not issues:
        raise SystemExit(f"Sentry has no issue titled {TITLE!r} in environment {env!r}")
    issue = issues[0]
    r = c.get(f"/organizations/{org}/issues/{issue['id']}/events/", params={"full": "true", "environment": env})
    r.raise_for_status()
    events = [{"event_id": e.get("eventID") or e.get("id"), "date": e.get("dateCreated"),
               "trace_id": (e.get("contexts") or {}).get("trace", {}).get("trace_id"),
               "turn": (e.get("contexts") or {}).get("turn"),
               "session": next((t["value"] for t in e.get("tags", []) if t["key"] == "game.session"), None)} for e in r.json()]
    dest = ROOT / sys.argv[2] if len(sys.argv) > 2 else OUT
    out = {"title": TITLE, "environment": env, "run": run.relative_to(ROOT).as_posix(), "release": summary["release"],
           "models": summary["models"], "seeds": summary["seeds"], "turns_per_session": summary["turns_per_session"],
           "issue": {k: issue.get(k) for k in ("id", "shortId", "level", "count", "firstSeen", "lastSeen")},
           "events": events, "quiet_turns": quiet}
    dest.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("issue", "events", "quiet_turns")}, indent=1))


if __name__ == "__main__":
    main()
