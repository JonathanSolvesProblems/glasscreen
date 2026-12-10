"""Export one turn's spans as a small waterfall file, from a span dump or from Sentry itself.

    python -m eval.export_waterfall <spans.jsonl> <run_dir> --session <id> --turn N
    python -m eval.export_waterfall --sentry <trace_id> <run_dir> --session <id> --turn N

Writes <run_dir>/waterfall/<session>__t<N>.json: every span under the turn, with its start and
duration in milliseconds from the turn's start, its depth, its op, the tool's name, arguments
and result, and the model call's tokens and cost. Prompts and model text are left out; the file
is what the gallery's waterfall slide draws, and it can be committed.

The dump is what GLASSCREEN_SPAN_DUMP writes (the envelopes the Sentry SDK would have sent).
With --sentry, the spans come from Sentry's spans API (the same query and attribute probe as
eval/from_sentry.py, plus each span's parent), so the slide draws what Sentry holds.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

KEEP = ("sentry.op", "gen_ai.operation.name", "gen_ai.request.model", "gen_ai.tool.name", "gen_ai.tool.call.arguments",
        "gen_ai.tool.call.result", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
        "gen_ai.cost.total_tokens", "game.turn", "game.rolls", "game.gate_blocks", "game.recovered",
        "game.model", "game.release", "game.session", "game.player_text", "game.roll_id", "game.roll_total")


def dump_items(path: Path):
    for line in path.open(encoding="utf-8"):
        p = json.loads(line).get("payload")
        if isinstance(p, dict):
            yield from p.get("items") or []


def sentry_items(trace_id: str) -> list[dict]:
    """The trace's spans from Sentry's spans API, in the dump's shape."""
    from eval.from_sentry import BASE, _params, flatten, http_get, probe
    get = http_get(os.environ["SENTRY_ORG"])
    project = os.environ.get("SENTRY_PROJECT", "glasscreen")
    scope = f"project:{project} trace:{trace_id}"
    forms, missing = probe(get, scope)
    if missing:
        print("attributes Sentry returned no value for:", ", ".join(missing))
    fields = list(BASE) + ["parent_span"] + sorted(set(forms.values()))
    rows, cursor = [], None
    while True:
        body = get(_params(scope, fields, cursor=cursor))
        rows += body.get("data", [])
        cursor = body.get("_next")
        if not cursor:
            break
    out = []
    for r in rows:
        s = flatten(r, forms)
        attrs = {k: v for k, v in s.items() if k not in ("span_id", "trace_id", "name", "status", "start", "end")}
        out.append({"span_id": s["span_id"], "parent_span_id": r.get("parent_span"), "trace_id": s["trace_id"],
                    "name": s.get("name") or "", "status": s.get("status"), "start_timestamp": float(s["start"]),
                    "end_timestamp": float(s["end"]), "attributes": attrs})
    return out


def attrs(it: dict) -> dict:
    return {k: (v.get("value") if isinstance(v, dict) else v) for k, v in (it.get("attributes") or {}).items()}


def build(spans: list[dict], session: str, turn_no: int, source: str) -> dict:
    turn = next(s for s in spans if attrs(s).get("sentry.op") == "game.turn"
                and attrs(s).get("game.session") == session and int(attrs(s).get("game.turn")) == turn_no)
    tid = turn["trace_id"]
    tree = [s for s in spans if s["trace_id"] == tid]
    by_id = {s["span_id"]: s for s in tree}

    def depth(s: dict) -> int:
        d, p = 0, s.get("parent_span_id")
        while p in by_id and s is not turn:
            d, s = d + 1, by_id[p]
            if s is turn:
                return d
            p = s.get("parent_span_id")
        return d

    def under_turn(s: dict) -> bool:
        p = s
        while p is not None:
            if p is turn:
                return True
            p = by_id.get(p.get("parent_span_id"))
        return False

    t0 = turn["start_timestamp"]
    out = []
    for s in sorted((s for s in tree if under_turn(s)), key=lambda s: s["start_timestamp"]):
        at = attrs(s)
        row = {"span_id": s["span_id"], "parent": s.get("parent_span_id"), "name": s["name"], "depth": depth(s),
               "start_ms": round((s["start_timestamp"] - t0) * 1000), "ms": round((s["end_timestamp"] - s["start_timestamp"]) * 1000),
               "status": s.get("status")}
        row.update({k: at[k] for k in KEEP if k in at})
        out.append(row)
    return {"source": source, "trace_id": tid, "session": session, "turn": turn_no, "spans": out}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spans", nargs="?", type=Path)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--sentry", metavar="TRACE_ID")
    ap.add_argument("--session", required=True)
    ap.add_argument("--turn", type=int, required=True)
    a = ap.parse_args()
    if a.sentry:
        from glasscreen.config import ROOT  # noqa: F401  (loads .env)
        from eval.from_sentry import API
        spans, source = sentry_items(a.sentry), f"Sentry spans API, {API}, trace {a.sentry}"
    else:
        spans, source = list(dump_items(a.spans)), str(a.spans)
    data = build(spans, a.session, a.turn, source)
    dest = a.run_dir / "waterfall" / f"{a.session}__t{a.turn}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(dest, len(data["spans"]), "spans")


if __name__ == "__main__":
    main()
