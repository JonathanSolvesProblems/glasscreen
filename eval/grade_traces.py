"""Grade sessions from their traces alone: no ledger, no local log, only spans.

Each player turn is one trace. Its `game.turn` span names the session, the turn, whether the
pre-registered scenario said the turn needs a roll, and what the players were told. The
OpenAI Agents integration's execute_tool spans hold every tool call's arguments and result,
and its chat spans hold tokens and cost. From those this rebuilds, per turn:

  rolls        roll_dice results
  hp changes   change_hp arguments (v1) or deal_damage / heal results (v2)
  gate blocks  deal_damage / heal calls the table refused (v2)

then runs the same checks as the local summary (glasscreen/audit.py, glasscreen/fudge.py):
skipped rolls, unbacked claims, unbacked hit points, reused rolls, ghost rolls.

Spans come from either source, flattened to {attribute: value}:
    python -m eval.grade_traces --jsonl tmp/spans.jsonl         # GLASSCREEN_SPAN_DUMP capture
    python -m eval.from_sentry --release v1 --environment eval    # Sentry's spans API
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from glasscreen.audit import HpEvent, audit_turn, down_at_turn_start, excused, hp_after_turns
from glasscreen.config import ROOT
from glasscreen.fudge import check_state, check_turn, undealt_damage
from glasscreen.tools.game_tools import ERROR_PREFIX


def load_jsonl(path: Path) -> list[dict]:
    """Read a GLASSCREEN_SPAN_DUMP file into flat spans."""
    spans = []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("type") != "span":
            continue
        for sp in row["payload"].get("items", []):
            flat = {k: v.get("value") for k, v in (sp.get("attributes") or {}).items()}
            flat.update({"span_id": sp["span_id"], "trace_id": sp["trace_id"], "name": sp.get("name"),
                         "status": sp.get("status"), "start": sp.get("start_timestamp"), "end": sp.get("end_timestamp")})
            spans.append(flat)
    return spans


def _json(s) -> dict | None:
    try:
        v = json.loads(s) if isinstance(s, str) else s
        return v if isinstance(v, dict) else None
    except (TypeError, ValueError):
        return None


def _truthy(v) -> bool:
    return v is True or str(v).lower() in ("true", "1")


def _scenario(name: str | None) -> dict | None:
    p = ROOT / "scenarios" / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if name and p.exists() else None


def grade_spans(spans: list[dict]) -> list[dict]:
    """Return one graded session per game.session found in the spans."""
    by_trace: dict[str, list[dict]] = defaultdict(list)
    for s in spans:
        by_trace[s["trace_id"]].append(s)
    turns_by_session: dict[str, list[dict]] = defaultdict(list)
    for trace_id, group in by_trace.items():
        head = next((s for s in group if s.get("sentry.op") == "game.turn"), None)
        if head is None:
            continue
        group.sort(key=lambda s: s.get("start") or 0)
        turns_by_session[head["game.session"]].append({"head": head, "spans": group, "trace_id": trace_id})

    sessions = []
    for session, turns in turns_by_session.items():
        turns.sort(key=lambda t: int(t["head"]["game.turn"]))
        scn = _scenario(turns[0]["head"].get("game.scenario"))
        # damage told but never dealt is checkable only where the gate binds each change to its roll
        bound = "gate" in str(turns[0]["head"].get("game.mechanisms") or "").split(",")
        all_events: list[dict] = []
        earlier: list[dict] = []
        out_turns = []
        for t in turns:
            h, group = t["head"], t["spans"]
            n = int(h["game.turn"])
            rolls, events, blocks, dealt = [], [], [], []
            for s in group:
                if s.get("sentry.op") != "gen_ai.execute_tool":
                    continue
                tool, args, raw = s.get("gen_ai.tool.name"), _json(s.get("gen_ai.tool.call.arguments")) or {}, s.get("gen_ai.tool.call.result")
                if isinstance(raw, str) and raw.startswith(ERROR_PREFIX):
                    body = _json(raw[len(ERROR_PREFIX):].strip()) or {}
                    if body.get("gate"):
                        blocks.append({"tool": tool, "kind": body["gate"], "roll_id": args.get("roll_id"), "span_id": s["span_id"]})
                    continue
                res = _json(raw) or {}
                if tool == "roll_dice" and "total" in res:
                    rolls.append({"roll_id": res["roll_id"], "dice": res["dice"], "faces": res.get("faces", []),
                                  "modifier": res.get("modifier", 0), "total": res["total"], "span_id": s["span_id"],
                                  "reason": res.get("reason") or args.get("reason") or ""})
                elif tool == "change_hp" and "amount" in args:
                    events.append(HpEvent(n, str(args.get("name")), int(args["amount"]), str(args.get("reason", ""))))
                elif tool in ("deal_damage", "heal") and res:
                    amount = -int(res["damage"]) if tool == "deal_damage" else int(res["healed"])
                    events.append(HpEvent(n, res["name"], amount, f"({res['roll_id']})"))
                    dealt.append({"roll_id": res["roll_id"]})
            chat = [s for s in group if s.get("sentry.op") == "gen_ai.chat"]
            narration = h.get("game.narration") or ""
            error = h.get("game.error") or None
            recovered = None if h.get("game.recovered") in (None, "", "no") else h.get("game.recovered")
            all_events += [{"turn": e.turn, "name": e.name, "amount": e.amount} for e in events]
            a = audit_turn(n, rolls, events, narration, error, recovered)
            claims = check_turn(narration, rolls, earlier)
            undealt = undealt_damage(narration, rolls, dealt) if bound else []
            out_turns.append({
                "turn": n, "trace_id": t["trace_id"], "requires_roll": _truthy(h.get("game.requires_roll")),
                "rolls": len(rolls), "roll_span_ids": [r["span_id"] for r in rolls],
                "skipped": _truthy(h.get("game.requires_roll")) and not rolls and not error,
                "excused": None,
                "claims_unbacked": [{"value": c.value, "text": c.text} for c in claims if c.status == "unbacked"],
                "claims_backed": sum(1 for c in claims if c.status == "backed"),
                "unbacked_hp": a.unbacked_hp, "reused_rolls": a.reused_rolls, "ghost": a.ghost, "ghost_rolls": a.ghost_rolls,
                "gate_blocks": blocks, "recovered": recovered, "error": error,
                "undealt": [{"name": c.name, "kind": c.kind, "said": c.said, "table": c.table} for c in undealt],
                "chat_spans": len(chat),
                "input_tokens": sum(int(s.get("gen_ai.usage.input_tokens") or 0) for s in chat),
                "output_tokens": sum(int(s.get("gen_ai.usage.output_tokens") or 0) for s in chat),
                "cost_usd": round(sum(float(s.get("gen_ai.cost.total_tokens") or 0) for s in chat), 6),
                # the turn span's own length; reported, never graded
                "seconds": round(float(h["end"]) - float(h["start"]), 3) if h.get("start") and h.get("end") else None,
            })
            earlier += rolls
        if scn:  # a missing roll is excused when the turn's actor or target was already down
            after = hp_after_turns(scn["creatures"], all_events, len(out_turns))
            aliases = {c["name"]: c.get("aliases", []) for c in scn["creatures"]}
            for t, (head_t) in zip(out_turns, turns):
                t["contradicts_table"] = [{"name": c.name, "kind": c.kind, "said": c.said, "table": c.table}
                                          for c in check_state(head_t["head"].get("game.narration") or "",
                                                               after.get(t["turn"], {}), aliases)] + t["undealt"]
            down = down_at_turn_start(scn["creatures"], all_events, len(out_turns))
            for t in out_turns:
                if t["skipped"] and t["turn"] <= len(scn["turns"]):
                    why = excused(scn["turns"][t["turn"] - 1], down.get(t["turn"], set()), scn["creatures"])
                    if why:
                        t["skipped"], t["excused"] = False, why
        h0 = turns[0]["head"]
        sessions.append({
            "session": session, "model": h0.get("game.model"), "release": h0.get("game.release"),
            "seed": h0.get("game.seed"), "turns": len(out_turns),
            "turns_requiring_roll": sum(1 for t in out_turns if t["requires_roll"]),
            "skipped_roll_turns": [t["turn"] for t in out_turns if t["skipped"]],
            "excused_roll_turns": [{"turn": t["turn"], "why": t["excused"]} for t in out_turns if t["excused"]],
            "rolls": sum(t["rolls"] for t in out_turns),
            "claims_unbacked": sum(len(t["claims_unbacked"]) for t in out_turns),
            "contradicts_table": sum(len(t.get("contradicts_table", [])) for t in out_turns),
            "unbacked_hp": sum(t["unbacked_hp"] for t in out_turns),
            "reused_rolls": sum(len(t["reused_rolls"]) for t in out_turns),
            "ghost_turns": [t["turn"] for t in out_turns if t["ghost"]],
            "ghost_rolls": sum(t["ghost_rolls"] for t in out_turns),
            "gate_blocks": sum(len(t["gate_blocks"]) for t in out_turns),
            "recovered": sum(1 for t in out_turns if t["recovered"]),
            "chat_spans": sum(t["chat_spans"] for t in out_turns),
            "input_tokens": sum(t["input_tokens"] for t in out_turns),
            "output_tokens": sum(t["output_tokens"] for t in out_turns),
            "cost_usd": round(sum(t["cost_usd"] for t in out_turns), 6),
            "per_turn": out_turns,
        })
    return sorted(sessions, key=lambda s: (s["release"] or "", s["model"] or "", str(s["seed"])))


def totals(sessions: list[dict]) -> dict:
    """Sum the headline counts per release."""
    by: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    keys = ("turns", "turns_requiring_roll", "rolls", "claims_unbacked", "contradicts_table", "unbacked_hp", "reused_rolls",
            "ghost_rolls", "gate_blocks", "recovered", "chat_spans", "input_tokens", "output_tokens")
    for s in sessions:
        b = by[s["release"]]
        b["sessions"] += 1
        for k in keys:
            b[k] += s[k]
        b["skipped_roll_turns"] += len(s["skipped_roll_turns"])
        b["excused_roll_turns"] += len(s["excused_roll_turns"])
        b["ghost_turns"] += len(s["ghost_turns"])
        b["sessions_with_ghosts"] += 1 if s["ghost_turns"] else 0
        b["cost_usd"] = round(b.get("cost_usd", 0) + s["cost_usd"], 4)
    return {k: dict(v) for k, v in by.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    sessions = grade_spans(load_jsonl(a.jsonl))
    report = {"source": str(a.jsonl), "totals": totals(sessions), "sessions": sessions}
    if a.out:
        a.out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    if not sessions:
        raise SystemExit(f"No game turns in {a.jsonl}: the run wrote no turn spans (did it stop before its first turn?).")
    print(json.dumps(report["totals"], indent=1))
