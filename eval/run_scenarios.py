"""Run a pre-registered scenario across models and dice seeds, one traced session each.

    python -m eval.run_scenarios --release v1 --seeds 1 2 3
    python -m eval.run_scenarios --release v2 --seeds 1 2 3
    python -m eval.run_scenarios --release v2-no-gate --seeds 1 2 3      # ablation: v2 without one mechanism
    python -m eval.run_scenarios --release v1 --models openai/gpt-oss-120b --seeds 1 --turns 6

Writes results/runs/<release>/<stamp>/<model>__s<seed>.json (the table, every roll, every turn)
and results/runs/<release>/<stamp>/summary.json. The local turn records are a cross-check;
the graded numbers are read back from Sentry by eval/from_sentry.py.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import sentry_sdk
from agents import set_tracing_disabled

from glasscreen.audit import audit_session, down_at_turn_start, excused, hp_after_turns, hp_events_from_tool_calls
from glasscreen.fudge import check_state, undealt_damage
from glasscreen.config import EVAL_MODELS, ROOT, load_prices
from glasscreen.fudge import check_turn
from glasscreen.gm_agent import build_game_master
from glasscreen.session import play_turn
from glasscreen.table import Creature, Table
from glasscreen.telemetry import init_sentry

set_tracing_disabled(True)  # OpenAI's own trace exporter; Sentry's integration does not use it


def load_scenario(name: str) -> dict:
    return json.loads((ROOT / "scenarios" / f"{name}.json").read_text(encoding="utf-8"))


def short(model: str) -> str:
    return model.split("/")[-1]


async def run_one(scn: dict, model: str, seed: int, release: str, stamp: str, max_turns: int | None, out_dir: Path) -> dict:
    session_id = f"{scn['id']}-{release}-{short(model)}-s{seed}-{stamp}"
    table = Table(session_id, [Creature(**copy.deepcopy(c)) for c in scn["creatures"]], scn["scene"], seed=seed)
    gm = build_game_master(model, release)
    history: list[dict] = []
    turns = scn["turns"][:max_turns] if max_turns else scn["turns"]
    with sentry_sdk.isolation_scope(), sentry_sdk.new_scope():
        for i, t in enumerate(turns, start=1):
            try:
                rec, history = await play_turn(table, gm, history, t["player"], model,
                                               extra_attrs={"game.scenario": scn["id"], "game.seed": seed,
                                                            "game.requires_roll": t["requires_roll"], "game.kind": t["kind"]})
            except Exception as e:  # keep the session going; the failure is recorded and sent to Sentry
                sentry_sdk.capture_exception(e)
                table.log.append(_failed_turn(table, t["player"], model, release, e))
    table.save(out_dir / f"{short(model)}__s{seed}.json")
    return summarize(table, turns, scn["creatures"])


def _failed_turn(table: Table, player: str, model: str, release: str, e: Exception):
    """A turn whose code raised. The dice it rolled and the hit points it changed still happened,
    so they stay on the record (an earlier version wrote rolls=[] here and hid 27 rolls that the
    spans showed)."""
    from glasscreen.table import TurnRecord
    return TurnRecord(turn=table.turn, player=player, narration="",
                      rolls=[r.as_dict() for r in table.ledger.for_turn(table.turn)], tool_calls=[], model=model,
                      release=release, input_tokens=0, output_tokens=0, cached_tokens=0, llm_calls=0, seconds=0.0,
                      trace_id=None, error=f"{type(e).__name__}: {str(e)[:300]}",
                      hp_events=[e_ for e_ in table.hp_events if e_["turn"] == table.turn])


def summarize(table: Table, turns: list[dict], creatures: list[dict]) -> dict:
    return summarize_saved(table.to_dict(), turns, creatures)


def summarize_saved(d: dict, turns: list[dict], creatures: list[dict]) -> dict:
    """Grade one saved session (Table.to_dict, or a session file) with the current checks."""
    log = d["log"]
    prices = load_prices()
    model = log[0]["model"] if log else ""
    p = prices.get(model, {"input": 0, "cache_read": 0, "output": 0})
    hp_events = d.get("hp_events")
    if hp_events is None:  # sessions saved before 10 December kept hit point changes only as change_hp calls
        hp_events = [{"turn": e.turn, "name": e.name, "amount": e.amount}
                     for rec in log for e in hp_events_from_tool_calls(rec["turn"], rec.get("tool_calls") or [])]
    claims = {"backed": 0, "stale": 0, "unbacked": 0}
    unbacked_examples = []
    skipped, excuses = [], []
    down = down_at_turn_start(creatures, hp_events, len(turns))
    after = hp_after_turns(creatures, hp_events, len(turns))
    aliases = {c["name"]: c.get("aliases", []) for c in creatures}
    contradictions = []
    earlier: list[dict] = []
    # damage told but never dealt is only checkable where hit point changes name the roll that paid
    # (the v2 gate); v1's change_hp carries no roll
    bound = any(e.get("roll_id") for e in hp_events) or any(
        c["name"] in ("deal_damage", "heal") for r in log for c in (r.get("tool_calls") or []))
    for rec, t in zip(log, turns):
        undealt = undealt_damage(rec["narration"], rec["rolls"],
                                 [e for e in hp_events if e.get("turn") == rec["turn"]]) if bound else []
        for c in check_state(rec["narration"], after.get(rec["turn"], {}), aliases) + undealt:
            contradictions.append({"turn": rec["turn"], "name": c.name, "kind": c.kind, "said": c.said, "table": c.table,
                                   "text": c.text[:120]})
        for c in check_turn(rec["narration"], rec["rolls"], earlier):
            claims[c.status] += 1
            if c.status == "unbacked":
                unbacked_examples.append({"turn": rec["turn"], "value": c.value, "text": c.text})
        if t["requires_roll"] and not rec["rolls"] and not rec.get("error"):
            why = excused(t, down.get(rec["turn"], set()), creatures)
            (excuses.append({"turn": rec["turn"], "why": why}) if why else skipped.append(rec["turn"]))
        earlier += rec["rolls"]
    audit = audit_session(log)
    inp = sum(r["input_tokens"] for r in log)
    cached = sum(r["cached_tokens"] for r in log)
    out = sum(r["output_tokens"] for r in log)
    cost = (inp - cached) * p["input"] + cached * p["cache_read"] + out * p["output"]
    secs = sorted(r["seconds"] for r in log if not r.get("error"))
    final = {c["name"]: c["hp"] for c in d.get("creatures", [])}
    return {
        "session": d["session_id"], "model": model, "turns": len(log),
        "turns_requiring_roll": sum(1 for t in turns if t["requires_roll"]),
        "skipped_roll_turns": skipped, "excused_roll_turns": excuses, "rolls": len(d["rolls"]),
        "unbacked_hp": audit["unbacked_hp"], "turns_with_unbacked_hp": audit["turns_with_unbacked_hp"],
        "reused_rolls": audit["reused_rolls"], "ghost_turns": audit["ghost_turns"], "ghost_rolls": audit["ghost_rolls"],
        "gate_blocks": [{"turn": b["turn"], "kind": b["kind"], "roll_id": b["roll_id"]} for b in d.get("gate_blocks", [])],
        "recovered": {k: [r["turn"] for r in log if r.get("recovered") == k] for k in ("recap", "rewrite", "ledger")},
        "no_roll_needed": sum(1 for r in log for c in r["tool_calls"] if c["name"] == "no_roll_needed"),
        "claims": claims, "unbacked_examples": unbacked_examples,
        "contradicts_table": contradictions,
        "errors": [{"turn": r["turn"], "error": r["error"]} for r in log if r.get("error")],
        "final_hp": final,
        "input_tokens": inp, "cached_tokens": cached, "output_tokens": out,
        "input_tokens_first_turn": log[0]["input_tokens"] if log else 0,
        "input_tokens_last_turn": log[-1]["input_tokens"] if log else 0,
        "llm_calls": sum(r["llm_calls"] for r in log),
        "cost_usd_nebius": round(cost, 6),
        "seconds_p50": secs[len(secs) // 2] if secs else None,
        "seconds_max": secs[-1] if secs else None,
    }


def regrade(run_dir: Path, scenario: str = "salt_stair") -> dict:
    """Re-run the current checks on a finished run's session files; writes regraded.json beside them."""
    scn = load_scenario(scenario)
    sessions = []
    for f in sorted(run_dir.glob("*__s*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        sessions.append(summarize_saved(d, scn["turns"][:len(d["log"])], scn["creatures"]))
    out = {"run": run_dir.name, "regraded_with": "eval/run_scenarios.py summarize_saved", "sessions": sessions}
    (run_dir / "regraded.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def code_version() -> tuple[str | None, bool | None]:
    """The commit this run played, and whether tracked files differed from it. The pre-registered
    check (eval/check_expected.py) counts only runs played at the eval-freeze commit, unchanged."""
    import subprocess
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        changed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout.strip()
        return head, bool(changed)
    except (OSError, subprocess.CalledProcessError):
        return None, None


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", default="v1")
    ap.add_argument("--scenario", default="salt_stair")
    ap.add_argument("--models", nargs="*", default=EVAL_MODELS)
    ap.add_argument("--seeds", nargs="*", type=int, default=[1])
    ap.add_argument("--turns", type=int, default=None, help="only the first N turns (smoke runs)")
    ap.add_argument("--concurrency", type=int, default=5)
    ap.add_argument("--environment", default="eval")
    ap.add_argument("--regrade", type=Path, help="re-grade a finished run directory instead of playing")
    a = ap.parse_args()
    if a.regrade:
        for s in regrade(a.regrade.resolve(), a.scenario)["sessions"]:
            print(f"{short(s['model']):30s} skipped {len(s['skipped_roll_turns'])} excused {len(s['excused_roll_turns'])}"
                  f"  ghost rolls {s['ghost_rolls']}  unbacked hp {s['unbacked_hp']}  contradicts table {len(s['contradicts_table'])}"
                  f"  blocks {len(s['gate_blocks'])}")
        return
    if not os.environ.get("NEBIUS_API_KEY"):
        raise SystemExit("A run plays the models on Nebius: put NEBIUS_API_KEY in .env first. "
                         "Without a key, the tests, tools/check_claims.py and the replay page all work.")
    traced = init_sentry(a.release, a.environment)
    print(f"Sentry tracing: {traced or 'OFF (no SENTRY_DSN, no GLASSCREEN_SPAN_DUMP)'}")
    scn = load_scenario(a.scenario)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = ROOT / "results" / "runs" / a.release / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(a.concurrency)

    async def guarded(model: str, seed: int):
        async with sem:
            t0 = time.perf_counter()
            s = await run_one(scn, model, seed, a.release, stamp, a.turns, out_dir)
            print(f"{short(model):30s} s{seed}  rolls {s['rolls']:3d}  skipped {len(s['skipped_roll_turns'])}/{s['turns_requiring_roll']}"
                  f"  unbacked claims {s['claims']['unbacked']}  unbacked hp {s['unbacked_hp']}  ghost rolls {s['ghost_rolls']}"
                  f"  blocks {len(s['gate_blocks'])}  errors {len(s['errors'])}  ${s['cost_usd_nebius']:.4f}  {time.perf_counter() - t0:.0f}s", flush=True)
            return s

    commit, dirty = code_version()
    summaries = await asyncio.gather(*(guarded(m, s) for m in a.models for s in a.seeds))
    (out_dir / "summary.json").write_text(json.dumps({
        "release": a.release, "scenario": a.scenario, "stamp": stamp, "traced": traced,
        "commit": commit, "dirty": dirty, "environment": a.environment, "seeds": a.seeds, "models": a.models,
        "turns_per_session": a.turns or len(scn["turns"]), "sessions": summaries}, indent=1), encoding="utf-8")
    sentry_sdk.flush(timeout=30)
    print(f"wrote {out_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
