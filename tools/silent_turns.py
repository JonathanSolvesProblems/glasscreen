"""Why a release v1 turn went silent: the last model call of each one, as Sentry holds it.

    .venv/Scripts/python.exe tools/silent_turns.py results/runs/v1/20261215T094121Z

The record runs could not say why turn 7 sent an empty reply: sentry-sdk 3.0.2's OpenAI Agents
integration sets no finish reason on a `gen_ai.chat` span and drops the model's reasoning. Since
15 December 2026, telemetry.record_completion writes both on every chat span
(`gen_ai.response.finish_reasons`, `game.reasoning`). This reads a run played after that, finds its
silent turns (an empty reply with nothing raised) in the session files, and asks Sentry for every
chat span of the run's environment. It writes results/silent_turns.json, and refuses to write while
Sentry holds fewer chat spans than the run made model calls (search lags ingestion by about ten
minutes).
"""
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from eval.from_sentry import http_get  # noqa: E402

OUT = ROOT / "results" / "silent_turns.json"
FIELDS = ["id", "trace", "precise.start_ts", "gen_ai.request.model", "gen_ai.response.finish_reasons", "game.reasoning",
          "game.reasoning_field", "tags[game.reasoning_chars,number]", "tags[gen_ai.usage.output_tokens,number]",
          "gen_ai.response.text", "gen_ai.response.tool_calls"]


def turns(run: Path) -> list[dict]:
    out = []
    for f in sorted(run.glob("*__s*.json")):
        for t in json.loads(f.read_text(encoding="utf-8"))["log"]:
            out.append({"session": f.stem, "turn": t["turn"], "trace": t["trace_id"], "llm_calls": t["llm_calls"],
                        "rolls": len(t["rolls"] or []), "error": t.get("error") or "", "replied": bool((t.get("narration") or "").strip())})
    return out


def chat_spans(get, env: str) -> list[dict]:
    rows, cursor = [], None
    while True:
        params = [("dataset", "spans"), ("query", f"span.op:gen_ai.chat environment:{env}"), ("statsPeriod", "7d"),
                  ("per_page", "100"), ("sort", "precise.start_ts")] + [("field", f) for f in FIELDS]
        body = get(params + ([("cursor", cursor)] if cursor else []))
        rows += body.get("data", [])
        cursor = body.get("_next")
        if not cursor:
            return rows


def call(row: dict) -> dict:
    n = lambda k: row.get(f"tags[{k},number]")   # noqa: E731
    reasons = row.get("gen_ai.response.finish_reasons")
    return {"span": row["id"], "finish_reasons": json.loads(reasons) if reasons else None,
            "output_tokens": int(n("gen_ai.usage.output_tokens") or 0), "text": row.get("gen_ai.response.text") or "",
            "tool_calls": row.get("gen_ai.response.tool_calls") or "", "reasoning_field": row.get("game.reasoning_field"),
            "reasoning_chars": int(n("game.reasoning_chars") or 0), "reasoning": row.get("game.reasoning") or ""}


def main() -> None:
    run = ROOT / sys.argv[1]
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    env, played = summary["environment"], turns(run)
    rows = chat_spans(http_get(os.environ["SENTRY_ORG"]), env)
    made = sum(t["llm_calls"] for t in played)
    if len(rows) < made:
        raise SystemExit(f"Sentry holds {len(rows)} chat spans of {made} model calls in {env}; wait and run again")
    by_trace: dict[str, list[dict]] = {}
    for r in rows:
        by_trace.setdefault(r["trace"], []).append(r)
    silent = []
    for t in played:
        if t["replied"] or t["error"]:
            continue
        spans = sorted(by_trace.get(t["trace"], []), key=lambda r: r["precise.start_ts"])
        if len(spans) != t["llm_calls"]:
            raise SystemExit(f"{t['session']} turn {t['turn']}: {len(spans)} chat spans in Sentry, {t['llm_calls']} model calls made")
        silent.append({**{k: t[k] for k in ("session", "turn", "trace", "llm_calls", "rolls")}, "last_call": call(spans[-1])})
    calls = [call(r) for r in rows]
    out = {"run": sys.argv[1].replace("\\", "/"), "environment": env, "commit": summary.get("commit"),
           "read_from": "GET /organizations/{org}/events/ (dataset=spans)", "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "turns": len(played), "chat_spans": len(rows), "model_calls_made": made,
           "with_finish_reasons": sum(1 for c in calls if c["finish_reasons"]),
           "finish_reasons": dict(Counter(r for c in calls for r in (c["finish_reasons"] or ["(none)"]))),
           "reasoning_fields": dict(Counter(c["reasoning_field"] or "(none)" for c in calls)),
           "raised": [{k: t[k] for k in ("session", "turn", "trace", "llm_calls", "error")} for t in played if t["error"]],
           "silent": silent,
           "silent_last_call_finish_reasons": dict(Counter(r for s in silent for r in (s["last_call"]["finish_reasons"] or ["(none)"])))}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print({k: v for k, v in out.items() if k not in ("silent", "raised")})
    for s in silent:
        c = s["last_call"]
        print(s["session"], "turn", s["turn"], c["finish_reasons"], c["output_tokens"], "out,", c["reasoning_chars"], "chars:",
              c["reasoning"][:160].replace("\n", " "))


if __name__ == "__main__":
    main()
