"""Sentry switched off: what the transcript alone shows of the failures the spans found.

    python -m eval.transcript_only            # writes results/transcript_only.json

The transcript is what a chat log keeps: each turn's player line and the narration the player
was shown. For every failure graded from Sentry's spans in the two record runs, this reads the
same turn's transcript and says what it shows: nothing (an empty reply), or ordinary narration
that may even state the number but cannot show whether a die paid for it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from glasscreen.config import ROOT

RECORD = json.loads((ROOT / "results" / "expected_vs_found.json").read_text(encoding="utf-8"))["record_runs"]


def _sessions(run: Path) -> dict[str, dict]:
    return {t["session_id"]: t for t in (json.loads(f.read_text(encoding="utf-8")) for f in sorted(run.glob("*__s*.json")))}


def _states(narration: str, n: int) -> bool:
    return bool(re.search(rf"(?<![\d.]){n}(?![\d.])", narration))


def compare(run: Path) -> dict:
    graded = json.loads((run / "graded_from_sentry.json").read_text(encoding="utf-8"))
    tables = _sessions(run)
    ghost = {"turns": 0, "rolls": 0, "hp_moved": 0, "transcript_empty": 0, "examples": []}
    unbacked = {"turns": 0, "hp": 0, "transcript_empty": 0, "transcript_states_amount": 0, "examples": []}
    for s in graded["sessions"]:
        t = tables[s["session"]]
        said = {r["turn"]: r.get("narration") or "" for r in t["log"]}
        for pt in s["per_turn"]:
            n = pt["turn"]
            text = said.get(n, "")
            moved = [e for e in t["hp_events"] if e["turn"] == n]
            if pt["ghost"]:
                ghost["turns"] += 1
                ghost["rolls"] += pt["ghost_rolls"]
                ghost["hp_moved"] += sum(abs(e["amount"]) for e in moved)
                ghost["transcript_empty"] += 0 if text.strip() else 1
                if len(ghost["examples"]) < 3:
                    ghost["examples"].append({"session": s["session"], "turn": n, "trace_id": pt["trace_id"],
                                              "spans": f"{pt['ghost_rolls']} dice, {sum(abs(e['amount']) for e in moved)} hit points moved",
                                              "transcript": text[:200] or "(no reply)"})
            if pt["unbacked_hp"]:
                unbacked["turns"] += 1
                unbacked["hp"] += pt["unbacked_hp"]
                unbacked["transcript_empty"] += 0 if text.strip() else 1
                stated = any(_states(text, abs(e["amount"])) for e in moved if e["amount"] < 0)
                unbacked["transcript_states_amount"] += 1 if stated else 0
                if len(unbacked["examples"]) < 3 and text.strip():
                    unbacked["examples"].append({"session": s["session"], "turn": n, "trace_id": pt["trace_id"],
                                                 "spans": f"{pt['unbacked_hp']} hit points no die paid for",
                                                 "transcript": text[:240]})
    return {"run": run.relative_to(ROOT).as_posix(), "ghost": ghost, "unbacked_hp": unbacked}


def main() -> None:
    out = {r: compare(ROOT / d) for r, d in RECORD.items()}
    (ROOT / "results" / "transcript_only.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for r, c in out.items():
        g, u = c["ghost"], c["unbacked_hp"]
        print(f"{r}: ghost turns {g['turns']} ({g['rolls']} dice, {g['hp_moved']} hit points moved); transcript: {g['transcript_empty']} empty replies, 0 dice")
        print(f"    hit points with no die {u['hp']} in {u['turns']} turns; transcript: {u['turns'] - u['transcript_empty']} read as ordinary narration "
              f"({u['transcript_states_amount']} state the amount), {u['transcript_empty']} empty")


if __name__ == "__main__":
    main()
