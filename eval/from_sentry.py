"""Grade a run from what Sentry recorded, not from what my code kept.

    python -m eval.from_sentry results/runs/v2/<stamp>           # writes graded_from_sentry.json
    python -m eval.from_sentry results/runs/v2/<stamp> --keep    # also keeps Sentry's rows, spans_from_sentry.jsonl

The run's session files give only the trace id of each turn. Every span of those traces comes
from Sentry's spans API (events, dataset=spans), is turned back into the flat span that
eval/grade_traces.py grades, and is graded by that same code, the code that grades a local
span dump. Afterwards the ledger is read once more, as a cross-check: a turn where Sentry and
the ledger disagree on the number of rolls, or a turn whose trace Sentry does not hold, is
reported, never resolved.

Needs SENTRY_AUTH_TOKEN (org:read, project:read, event:read), SENTRY_ORG and SENTRY_PROJECT.
SENTRY_API overrides the API root (https://de.sentry.io/api/0 for an organization in the EU).

Sentry types the custom attributes in its spans dataset: a number set on a span is asked for
as tags[name,number], a string by its name. Before the first query this probes each attribute's
forms on one real span of the run and keeps the form that returns a value. An attribute no form
returns is reported by name, so a wrong guess about the API cannot turn into a column of zeros.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Callable

from eval.grade_traces import grade_spans, totals
from glasscreen.config import ROOT

API = os.environ.get("SENTRY_API", "https://sentry.io/api/0")

# the fields every span row has, and the key grade_traces.py reads them under
BASE = {"id": "span_id", "trace": "trace_id", "span.op": "sentry.op", "span.description": "name",
        "span.status": "status", "precise.start_ts": "start", "precise.finish_ts": "end"}

# the attributes the grader reads, each with the span op that carries it (for the probe) and
# the order to try its forms in
WANT: dict[str, tuple[str, tuple[str, ...]]] = {
    "game.session": ("game.turn", ("string",)),
    "game.turn": ("game.turn", ("number", "string")),
    "game.scenario": ("game.turn", ("string",)),
    "game.mechanisms": ("game.turn", ("string",)),
    "game.model": ("game.turn", ("string",)),
    "game.release": ("game.turn", ("string",)),
    "game.seed": ("game.turn", ("number", "string")),
    "game.requires_roll": ("game.turn", ("boolean", "string", "number")),
    "game.player_text": ("game.turn", ("string",)),
    "game.narration": ("game.turn", ("string",)),
    "game.error": ("game.turn", ("string",)),
    "game.recovered": ("game.turn", ("string",)),
    "game.rolls": ("game.turn", ("number", "string")),
    "game.gate_blocks": ("game.turn", ("number", "string")),
    "gen_ai.tool.name": ("gen_ai.execute_tool", ("string",)),
    "gen_ai.tool.call.arguments": ("gen_ai.execute_tool", ("string",)),
    "gen_ai.tool.call.result": ("gen_ai.execute_tool", ("string",)),
    "gen_ai.request.model": ("gen_ai.chat", ("string",)),
    "gen_ai.usage.input_tokens": ("gen_ai.chat", ("number", "string")),
    "gen_ai.usage.output_tokens": ("gen_ai.chat", ("number", "string")),
    "gen_ai.cost.total_tokens": ("gen_ai.chat", ("number", "string")),
}


def forms_of(attr: str, kinds: tuple[str, ...]) -> list[str]:
    """The field expressions to try for one attribute, in order."""
    out = []
    for k in kinds:
        out += [attr] if k == "string" else []
        out.append(f"tags[{attr},{k}]")
    return list(dict.fromkeys(out))


Get = Callable[[list[tuple[str, str]]], dict]


def http_get(org: str) -> Get:
    import httpx
    client = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {os.environ['SENTRY_AUTH_TOKEN']}"}, timeout=60)

    def get(params: list[tuple[str, str]]) -> dict:
        for attempt in range(6):
            r = client.get(f"/organizations/{org}/events/", params=params)
            if r.status_code == 429:
                time.sleep(float(r.headers.get("Retry-After", "5")))
                continue
            if r.status_code == 400:
                raise ValueError(f"Sentry refused the query: {r.text[:400]}")
            r.raise_for_status()
            body = r.json()
            nxt = r.links.get("next", {})
            body["_next"] = nxt.get("cursor") if nxt.get("results") == "true" else None
            return body
        raise RuntimeError("Sentry kept answering 429")
    return get


def _params(query: str, fields: list[str], per_page: int = 100, cursor: str | None = None) -> list[tuple[str, str]]:
    p = [("dataset", "spans"), ("query", query), ("per_page", str(per_page)), ("statsPeriod", "30d"),
         ("sort", "precise.start_ts")] + [("field", f) for f in fields]
    return p + ([("cursor", cursor)] if cursor else [])


def probe(get: Get, scope: str) -> tuple[dict[str, str], list[str]]:
    """Pick, for each attribute, the field form that returns a value on a real span of this run."""
    chosen, missing = {}, []
    for op in sorted({op for op, _ in WANT.values()}):
        attrs = [a for a, (o, _) in WANT.items() if o == op]
        exprs = [f for a in attrs for f in forms_of(a, WANT[a][1])]
        head = ["id", "precise.start_ts"]   # the API sorts by start and refuses a sort column it was not asked for
        try:
            rows = get(_params(f"{scope} span.op:{op}", head + exprs, per_page=5)).get("data", [])
        except ValueError:  # one form the API will not take sinks the whole query: try them one by one
            rows, ok = [], []
            for f in exprs:
                try:
                    get(_params(f"{scope} span.op:{op}", head + [f], per_page=1))
                    ok.append(f)
                except ValueError:
                    pass
            rows = get(_params(f"{scope} span.op:{op}", head + ok, per_page=5)).get("data", []) if ok else []
        for a in attrs:
            hit = next((f for f in forms_of(a, WANT[a][1]) if any(r.get(f) not in (None, "") for r in rows)), None)
            if hit is None:
                hit = next((f for f in forms_of(a, WANT[a][1]) if any(f in r for r in rows)), None)
            if hit is None:
                missing.append(a)
            else:
                chosen[a] = hit
    return chosen, missing


def flatten(row: dict, forms: dict[str, str]) -> dict:
    """One row of Sentry's spans API, as the flat span grade_traces.py reads."""
    s = {plain: row.get(expr) for expr, plain in BASE.items()}
    for attr, expr in forms.items():
        v = row.get(expr)
        if isinstance(v, float) and v.is_integer() and expr.endswith(",number]") and "cost" not in attr:
            v = int(v)  # the spans dataset returns every number as a float: a seed of 7 comes back 7.0
        if v is not None:
            s[attr] = v
    return s


def fetch(get: Get, scope: str, trace_ids: list[str], forms: dict[str, str], batch: int = 20) -> list[dict]:
    fields = list(BASE) + sorted(set(forms.values()))
    rows: list[dict] = []
    for i in range(0, len(trace_ids), batch):
        q = f"{scope} trace:[{','.join(trace_ids[i:i + batch])}]"
        cursor = None
        while True:
            body = get(_params(q, fields, cursor=cursor))
            rows += body.get("data", [])
            cursor = body.get("_next")
            if not cursor:
                break
    return rows


def cross_check(run_dir: Path, graded: list[dict], found: set[str]) -> list[dict]:
    """Turns where Sentry and the ledger disagree, or whose trace Sentry does not hold."""
    by_trace = {t["trace_id"]: t for s in graded for t in s["per_turn"]}
    out = []
    for f in sorted(run_dir.glob("*__s*.json")):
        table = json.loads(f.read_text(encoding="utf-8"))
        for rec in table["log"]:
            tid = rec.get("trace_id")
            if not tid:
                continue
            if tid not in found:
                out.append({"session": table["session_id"], "turn": rec["turn"], "trace_id": tid, "why": "no spans in Sentry"})
            elif tid in by_trace and by_trace[tid]["rolls"] != len(rec["rolls"]):
                out.append({"session": table["session_id"], "turn": rec["turn"], "trace_id": tid,
                            "why": f"Sentry holds {by_trace[tid]['rolls']} rolls, the ledger {len(rec['rolls'])}"})
    return out


def session_traces(get: Get, project: str, sessions: list[str]) -> set[str]:
    """Every trace Sentry holds a turn span for, per session. A turn whose code raised is saved by
    the runner with no trace id, and its spans are exactly the ones worth grading."""
    out: set[str] = set()
    for s in sessions:
        cursor = None
        while True:
            body = get(_params(f"project:{project} span.op:game.turn game.session:{s}", ["trace", "precise.start_ts"], cursor=cursor))
            out |= {r["trace"] for r in body.get("data", []) if r.get("trace")}
            cursor = body.get("_next")
            if not cursor:
                break
    return out


def grade_run(run_dir: Path, get: Get, project: str, keep: bool = False) -> dict:
    trace_ids, sessions = [], []
    for f in sorted(run_dir.glob("*__s*.json")):
        table = json.loads(f.read_text(encoding="utf-8"))
        sessions.append(table["session_id"])
        trace_ids += [r["trace_id"] for r in table["log"] if r.get("trace_id")]
    if not trace_ids:
        raise SystemExit(f"{run_dir}: no turn carries a trace id; was this run traced?")
    only_in_sentry = sorted(session_traces(get, project, sessions) - set(trace_ids))
    scope = f"project:{project} trace:[{','.join(trace_ids[:20])}]"
    forms, missing = probe(get, scope)
    rows = fetch(get, f"project:{project}", trace_ids + only_in_sentry, forms)
    spans = [flatten(r, forms) for r in rows]
    graded = grade_spans(spans)
    found = {s["trace_id"] for s in spans}
    if keep:
        (run_dir / "spans_from_sentry.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return {"source": f"Sentry spans API, {API}, project {project}", "run": run_dir.relative_to(ROOT).as_posix(),
            "fields": forms, "attributes_not_found": missing, "spans": len(spans), "traces_asked": len(trace_ids),
            "traces_found": len(found & set(trace_ids)), "traces_only_in_sentry": only_in_sentry,
            "disagreements": cross_check(run_dir, graded, found),
            "totals": totals(graded), "sessions": graded}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--keep", action="store_true", help="keep Sentry's raw rows beside the result")
    a = ap.parse_args()
    run = a.run_dir.resolve()
    org, project = os.environ["SENTRY_ORG"], os.environ.get("SENTRY_PROJECT", "glasscreen")
    report = grade_run(run, http_get(org), project, keep=a.keep)
    out = run / "graded_from_sentry.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("spans", "traces_asked", "traces_found", "traces_only_in_sentry",
                                             "attributes_not_found", "totals")}, indent=1))
    if report["disagreements"]:
        print(f"{len(report['disagreements'])} turns where Sentry and the ledger disagree; see {out.name}")
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
