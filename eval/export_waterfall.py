"""Export one turn's spans as a small waterfall file, from a span dump.

    python -m eval.export_waterfall <spans.jsonl> <run_dir> --session <id> --turn N

Writes <run_dir>/waterfall/<session>__t<N>.json: every span under the turn, with its start and
duration in milliseconds from the turn's start, its depth, its op, the tool's name, arguments
and result, and the model call's tokens and cost. Prompts and model text are left out; the file
is what the gallery's waterfall slide draws, and it can be committed.

The dump is what GLASSCREEN_SPAN_DUMP writes (the envelopes the Sentry SDK would have sent).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

KEEP = ("sentry.op", "gen_ai.operation.name", "gen_ai.request.model", "gen_ai.tool.name", "gen_ai.tool.call.arguments",
        "gen_ai.tool.call.result", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
        "gen_ai.cost.total_tokens", "game.turn", "game.rolls", "game.gate_blocks", "game.recovered",
        "game.model", "game.release", "game.session", "game.player_text", "game.roll_id", "game.roll_total")


def items(path: Path):
    for line in path.open(encoding="utf-8"):
        p = json.loads(line).get("payload")
        if isinstance(p, dict):
            yield from p.get("items") or []


def attrs(it: dict) -> dict:
    return {k: (v.get("value") if isinstance(v, dict) else v) for k, v in (it.get("attributes") or {}).items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spans", type=Path)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--session", required=True)
    ap.add_argument("--turn", type=int, required=True)
    a = ap.parse_args()

    spans = list(items(a.spans))
    turn = next(s for s in spans if attrs(s).get("sentry.op") == "game.turn"
                and attrs(s).get("game.session") == a.session and attrs(s).get("game.turn") == a.turn)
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
    dest = a.run_dir / "waterfall" / f"{a.session}__t{a.turn}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"source": str(a.spans), "trace_id": tid, "session": a.session, "turn": a.turn,
                                "spans": out}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(dest, len(out), "spans")


if __name__ == "__main__":
    main()
