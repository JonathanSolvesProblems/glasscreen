"""Write public/replay.json from a recorded session, so the replay page shows the record as committed.

    python -m eval.export_replay results/runs/v1/20261210T003055Z/gpt-oss-120b__s1.json --turns 7 8 9
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from glasscreen.table import Creature, Table

ROOT = Path(__file__).resolve().parent.parent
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
        out.append({"turn": rec["turn"], "player": rec["player"], "narration": rec.get("narration") or "",
                    "error": rec.get("error"), "model": rec.get("model"), "release": rec.get("release"),
                    "rolls": by_turn.get(int(rec["turn"]), [])})
    # names only: this pilot kept no hit point record, so the panes show none
    names = [{"name": c["name"]} for c in sorted(d["creatures"], key=lambda c: c.get("kind") != "pc")]
    return {"source": str(session.relative_to(ROOT)).replace("\\", "/"), "session": d["session_id"],
            "creatures": names, "session_turns": len(d["log"]), "turns": out}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--turns", type=int, nargs="+", required=True)
    ap.add_argument("--out", default=str(ROOT / "public" / "replay.json"))
    a = ap.parse_args()
    data = export(Path(a.session).resolve(), a.turns)
    Path(a.out).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{a.out}: {sum(len(t['rolls']) for t in data['turns'])} rolls in {len(data['turns'])} turns")
