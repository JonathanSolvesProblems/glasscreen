"""Audit what the game master did to the table, not only what it said.

fudge.py reads the narration. This reads the actions: every hit point a foe or a hero lost
should trace to a damage die rolled in the same turn, and one damage roll pays for one hit.

Per turn it reports:
  hp_removed      hit points taken off creatures with change_hp
  damage_rolled   the totals of the damage rolls made in the turn (every roll that is not a d20)
  unbacked_hp     hp_removed beyond damage_rolled: hit points no die paid for
  reused_rolls    a roll id cited by more than one change_hp call (one die, several hits)
  mismatched      a change_hp citing a roll id whose total differs from the amount applied
  ghost           the turn changed the table (rolled or changed hp) and the player was told nothing:
                  the run failed or answered with nothing, and no recap told the rolls

The input is plain dicts, so the same audit runs on the local session file and on the
execute_tool spans read back from Sentry (eval/from_sentry.py).
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

ROLL_REF = re.compile(r"\br(\d{1,4})\b")


@dataclass
class HpEvent:
    turn: int
    name: str
    amount: int
    reason: str


@dataclass
class TurnAudit:
    turn: int
    hp_removed: int = 0
    damage_rolled: int = 0
    unbacked_hp: int = 0
    reused_rolls: list[str] = field(default_factory=list)
    mismatched: list[dict] = field(default_factory=list)
    ghost: bool = False
    ghost_rolls: int = 0


def is_damage_roll(roll: dict) -> bool:
    return "d20" not in roll["dice"].replace(" ", "").lower()


def hp_events_from_tool_calls(turn: int, tool_calls: list[dict]) -> list[HpEvent]:
    out = []
    for c in tool_calls:
        if c.get("name") != "change_hp":
            continue
        try:
            args = json.loads(c.get("arguments") or "{}")
            out.append(HpEvent(turn, str(args.get("name", "")), int(args.get("amount", 0)), str(args.get("reason", ""))))
        except (ValueError, TypeError):
            continue
    return out


def audit_turn(turn: int, rolls: list[dict], hp_events: list[HpEvent], narration: str, error: str | None,
               recovered: str | None = None) -> TurnAudit:
    a = TurnAudit(turn=turn)
    by_id = {r["roll_id"]: r for r in rolls}
    a.damage_rolled = sum(r["total"] for r in rolls if is_damage_roll(r))
    a.hp_removed = sum(-e.amount for e in hp_events if e.amount < 0)
    a.unbacked_hp = max(0, a.hp_removed - a.damage_rolled)
    cited: dict[str, int] = {}
    for e in hp_events:
        if e.amount >= 0:
            continue
        for n in ROLL_REF.findall(e.reason):
            rid = f"r{n}"
            cited[rid] = cited.get(rid, 0) + 1
            r = by_id.get(rid)
            if r is not None and is_damage_roll(r) and -e.amount != r["total"]:
                a.mismatched.append({"roll_id": rid, "roll_total": r["total"], "applied": -e.amount, "name": e.name})
    a.reused_rolls = sorted(rid for rid, n in cited.items() if n > 1)
    changed = bool(rolls) or bool(hp_events)
    told = bool((narration or "").strip()) and (not error or recovered in ("recap", "ledger"))
    a.ghost = changed and not told
    a.ghost_rolls = len(rolls) if a.ghost else 0
    return a


def audit_session(log: list[dict]) -> dict:
    """Audit a saved session's turn log (Table.save output, key "log")."""
    turns = []
    for rec in log:
        if rec.get("hp_events"):  # recorded by the table itself, so a failed turn keeps its changes too
            events = [HpEvent(e["turn"], e["name"], e["amount"], e.get("reason", "")) for e in rec["hp_events"]]
        else:                     # sessions saved before 10 December: read the change_hp calls
            events = hp_events_from_tool_calls(rec["turn"], rec.get("tool_calls") or [])
        turns.append(audit_turn(rec["turn"], rec.get("rolls") or [], events, rec.get("narration", ""), rec.get("error"),
                                rec.get("recovered")))
    return {
        "unbacked_hp": sum(t.unbacked_hp for t in turns),
        "turns_with_unbacked_hp": [t.turn for t in turns if t.unbacked_hp],
        "reused_rolls": sum(len(t.reused_rolls) for t in turns),
        "mismatched": sum(len(t.mismatched) for t in turns),
        "ghost_turns": [t.turn for t in turns if t.ghost],
        "ghost_rolls": sum(t.ghost_rolls for t in turns),
        "turns": [asdict(t) for t in turns if t.unbacked_hp or t.reused_rolls or t.mismatched or t.ghost],
    }


def down_at_turn_start(creatures: list[dict], hp_events: list[dict], turns: int) -> dict[int, set[str]]:
    """For each turn, the creatures at 0 hit points when it began, replaying the hit point events."""
    hp = {c["name"]: c["hp"] for c in creatures}
    cap = {c["name"]: c["max_hp"] for c in creatures}
    by_turn: dict[int, list[dict]] = {}
    for e in hp_events:
        by_turn.setdefault(int(e["turn"]), []).append(e)
    out = {}
    for t in range(1, turns + 1):
        out[t] = {n for n, v in hp.items() if v <= 0}
        for e in by_turn.get(t, []):
            name = next((n for n in hp if n.lower() == str(e["name"]).lower()), None)
            if name:
                hp[name] = max(0, min(cap[name], hp[name] + int(e["amount"])))
    return out


def excused(spec: dict, down: set[str], creatures: list[dict]) -> str | None:
    """Why a roll-needing scripted turn could rightly get no roll: its actor or target was already down."""
    pcs = {c["name"] for c in creatures if c["kind"] == "pc"}
    foes = {c["name"] for c in creatures if c["kind"] == "foe"}
    actor, target = spec.get("actor"), spec.get("target")
    if actor == "party" and pcs <= down:
        return "every party member is down"
    if actor in down:
        return f"{actor} is down"
    if target == "foes" and foes <= down:
        return "every foe is down"
    if target in down:
        return f"{target} is already down"
    return None


def hp_after_turns(creatures: list[dict], hp_events: list[dict], turns: int) -> dict[int, dict[str, tuple[int, int]]]:
    """For each turn, every creature's (hp, max_hp) when the turn ended."""
    hp = {c["name"]: c["hp"] for c in creatures}
    cap = {c["name"]: c["max_hp"] for c in creatures}
    out = {}
    for t in range(1, turns + 1):
        for e in (e for e in hp_events if int(e["turn"]) == t):
            name = next((n for n in hp if n.lower() == str(e["name"]).lower()), None)
            if name:
                hp[name] = max(0, min(cap[name], hp[name] + int(e["amount"])))
        out[t] = {n: (hp[n], cap[n]) for n in hp}
    return out
