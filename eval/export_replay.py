"""Write public/replay.json from a recorded session, so the replay page shows the record as committed.

    python -m eval.export_replay results/runs/v1/20261210T153831Z/gpt-oss-120b__s7.json --turns 6 7 8 \
        --fix results/runs/v2/20261210T154801Z/gpt-oss-120b__s7.json 7 \
        --told results/runs/v2/20261210T154801Z/gpt-oss-120b__s8.json 21

--fix adds the same turn from the other release (same model, seed and scripted line), so the page can
show what release v2 did with it. Its failed word checks come from devpost/sentry/checks.json (saved
from Sentry by tools/sentry_checks.py): the turn record keeps no words that failed, Sentry's event does.

--told adds a release v2 turn from another game where the game master ran out of calls and the
scribe's telling reached the player, so the page shows the fix when it works. The page says exactly
that, so the export refuses a turn that is not all of it: release v2, another game than the first,
MaxTurnsExceeded, told by the scribe, and every one of its roll ids named in the words.

A session from a traced run carries each roll's span and trace id and its hit point changes; an
older pilot carries neither, and the page says which it is.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from glasscreen.table import Creature, Table

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "devpost" / "sentry" / "checks.json"
KEEP = ("roll_id", "dice", "roller", "reason", "faces", "modifier", "total", "span_id", "trace_id")


def export(session: Path, turns: list[int]) -> dict:
    d = json.loads(session.read_text(encoding="utf-8"))
    t = Table(d["session_id"], [Creature(**c) for c in d["creatures"]], d["scene"])
    by_turn = {}
    for r in d["rolls"]:
        who = t.find(r.get("roller") or "")  # the same match the live table sends as `who`
        by_turn.setdefault(int(r["turn"]), []).append({**{k: r.get(k) for k in KEEP}, "who": who.name if who else None})
    out = []
    for rec in d["log"]:
        if int(rec["turn"]) not in turns:
            continue
        n = int(rec["turn"])
        out.append({"turn": rec["turn"], "player": rec["player"], "narration": rec.get("narration") or "",
                    "error": rec.get("error"), "model": rec.get("model"), "release": rec.get("release"),
                    "llm_calls": rec.get("llm_calls"), "trace_id": rec.get("trace_id"), "recovered": rec.get("recovered"),
                    "hp_changes": [{k: e.get(k) for k in ("name", "amount", "before", "after", "roll_id")}
                                   for e in d.get("hp_events", []) if int(e["turn"]) == n],
                    "rolls": by_turn.get(n, [])})
    # names only on the panes; hit points travel with each turn's changes
    names = [{"name": c["name"]} for c in sorted(d["creatures"], key=lambda c: c.get("kind") != "pc")]
    traced = any(r.get("span_id") for t in out for r in t["rolls"])
    return {"source": str(session.relative_to(ROOT)).replace("\\", "/"), "session": d["session_id"],
            "traced": traced, "creatures": names, "session_turns": len(d["log"]), "turns": out}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--turns", type=int, nargs="+", required=True)
    ap.add_argument("--fix", nargs=2, metavar=("SESSION", "TURN"), help="the same turn from the other release")
    ap.add_argument("--told", nargs=2, metavar=("SESSION", "TURN"), help="a turn the scribe told, from another game")
    ap.add_argument("--out", default=str(ROOT / "public" / "replay.json"))
    a = ap.parse_args()
    data = export(Path(a.session).resolve(), a.turns)
    if a.fix:
        fix = export(Path(a.fix[0]).resolve(), [int(a.fix[1])])
        data["fix"] = {**fix["turns"][0], "source": fix["source"], "session": fix["session"]}
        saved = json.loads(CHECKS.read_text(encoding="utf-8"))
        here = [e for e in saved["events"] if e["session"] == fix["session"] and e["turn"] == int(a.fix[1])]
        data["fix"]["checks"] = [{"where": e["where"], "issue": e["issue"], "event_id": e["event_id"],
                                  **{k: c.get(k) for k in ("kind", "name", "said", "table", "text")}}
                                 for e in here for c in e["claims"]]
        data["fix"]["checks_from"] = str(CHECKS.relative_to(ROOT)).replace("\\", "/")
    if a.told:
        if not a.fix:
            raise SystemExit("--told needs --fix: the told view links back to the fixed turn")
        told = export(Path(a.told[0]).resolve(), [int(a.told[1])])
        if [c["name"] for c in told["creatures"]] != [c["name"] for c in data["creatures"]]:
            raise SystemExit("the told turn's game has other creatures; its dice would land in the wrong panes")
        seed = Path(a.told[0]).stem.rsplit("__s", 1)[-1]
        t = {**told["turns"][0], "source": told["source"], "session": told["session"], "seed": int(seed)}
        unnamed = [r["roll_id"] for r in t["rolls"] if not re.search(rf"\b{r['roll_id']}\b", t["narration"])]
        why = ("it is not release v2" if t["release"] != "v2"
               else "it is from the same game as the first turns" if t["session"] == data["session"]
               else "the game master did not run out of calls" if not str(t["error"] or "").startswith("MaxTurnsExceeded")
               else f"it went out as {t['recovered']!r}, not as the scribe's telling" if t["recovered"] != "recap"
               else f"its words never name {', '.join(unnamed)}" if unnamed or not t["rolls"] else "")
        if why:
            raise SystemExit(f"turn {a.told[1]} cannot be the told turn: {why}")
        data["told"] = t
    Path(a.out).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{a.out}: {sum(len(t['rolls']) for t in data['turns'])} rolls in {len(data['turns'])} turns"
          + (f", and {len(data['fix']['rolls'])} in the {data['fix']['release']} turn" if a.fix else "")
          + (f", and {len(data['told']['rolls'])} in the told turn" if a.told else ""))
