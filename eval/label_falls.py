"""How often the live table's rule for deaths told without a name is right, on turns labelled without it.

    python -m eval.label_falls packet     # writes eval/labels_falls/packet.json and key.json
    python -m eval.label_falls score      # reads eval/labels_falls/labels.json, writes score.json

The rule (`glasscreen.fudge.unnamed_falls`) was committed in e42028b before this sample was drawn.
It runs on the narration the player saw in the two record runs, which were graded without it.

`packet` leaves out the 100 turns of the first labelled sample (eval/labels/key.json), then takes
every turn the rule flags and a random 60 of the turns it does not flag in which no creature fell
(fixed seed), and shuffles them together. Each entry holds only what a labeller needs: the player's
line, the narration, the turn's hit point changes and every creature's hit points before and after.
It holds no release, model, stratum or rule output. `key.json` maps each id back to its run,
session, turn and stratum.

`labels.json` is one entry per id: {"id": "F001", "found": [{"name": "...", "quote": "...", "note": "..."}]}
with one item for each creature the narration says died, was killed or fell lifeless or
unconscious in the turn while the table has it above 0 hit points, and an empty list when there is
none. `score` compares labels with the rule, per turn, and lists every disagreement.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from glasscreen.config import ROOT
from glasscreen.fudge import check_state, unnamed_falls

from .label_sample import RECORD, _hp_at

OUT = ROOT / "eval" / "labels_falls"
FIRST = json.loads((ROOT / "eval" / "labels" / "key.json").read_text(encoding="utf-8"))
UNFLAGGED = 60
SEED = 20261213


def _turns():
    """Every told turn of the record runs, outside the first sample, with the rule's verdict."""
    seen = {(v["run"], v["session"], v["turn"]) for v in FIRST.values()}
    for release, run in sorted(RECORD.items()):
        for f in sorted((ROOT / run).glob("*__s*.json")):
            t = json.loads(f.read_text(encoding="utf-8"))
            rel = f.parent.relative_to(ROOT).as_posix()
            mx = {c["name"]: c["max_hp"] for c in t["creatures"]}
            aliases = {c["name"]: c.get("aliases") or [] for c in t["creatures"]}
            for r in t["log"]:
                n = r["turn"]
                if not (r.get("narration") or "").strip() or (rel, t["session_id"], n) in seen:
                    continue
                after = _hp_at(t, n)
                events = [e for e in t["hp_events"] if e["turn"] == n]
                flags = unnamed_falls(r["narration"], {k: (v, mx[k]) for k, v in after.items()}, events, aliases)
                fell = any(e.get("after", 1) <= 0 for e in events)
                yield rel, f, t, r, after, events, flags, fell


def packet() -> None:
    rng = random.Random(SEED)
    flagged, quiet = [], []
    total = 0
    for item in _turns():
        total += 1
        (flagged if item[6] else quiet if not item[7] else []).append(item)
    chosen = [(x, "flagged") for x in flagged] + [(x, "unflagged") for x in rng.sample(quiet, min(UNFLAGGED, len(quiet)))]
    rng.shuffle(chosen)
    out, key = [], {}
    for i, ((rel, f, t, r, after, events, flags, fell), stratum) in enumerate(chosen, 1):
        fid = f"F{i:03d}"
        n = r["turn"]
        out.append({
            "id": fid,
            "player": r.get("player") or "",
            "narration": r["narration"],
            "hp_changes_this_turn": [{k: e.get(k) for k in ("name", "amount", "before", "after")} for e in events],
            "hp_before_turn": _hp_at(t, n - 1),
            "hp_after_turn": after,
            "max_hp": {c["name"]: c["max_hp"] for c in t["creatures"]},
        })
        key[fid] = {"run": rel, "session": t["session_id"], "turn": n, "stratum": stratum,
                    "rule": [{"name": c.name, "text": c.text} for c in flags]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "packet.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "key.json").write_text(json.dumps({"told_turns_outside_first_sample": total, "flagged": len(flagged),
                                              "unflagged_no_fall": len(quiet), "turns": key}, indent=1, ensure_ascii=False),
                                  encoding="utf-8")
    print(f"{total} told turns outside the first sample; the rule flags {len(flagged)}; "
          f"{len(quiet)} unflagged turns where no creature fell, {min(UNFLAGGED, len(quiet))} drawn")
    print(f"wrote {len(out)} turns to {OUT / 'packet.json'}")


def _named_down() -> dict[tuple[str, str, int], bool]:
    """Whether the named-death check (check_state, kind down) flags each told turn: the live table runs both."""
    out = {}
    for rel, f, t, r, after, events, flags, fell in _turns():
        mx = {c["name"]: c["max_hp"] for c in t["creatures"]}
        aliases = {c["name"]: c.get("aliases") or [] for c in t["creatures"]}
        got = check_state(r["narration"], {n: (v, mx[n]) for n, v in after.items()}, aliases)
        out[(rel, t["session_id"], r["turn"])] = any(c.kind == "down" for c in got)
    return out


def score() -> None:
    k = json.loads((OUT / "key.json").read_text(encoding="utf-8"))
    key = k["turns"]
    labels = {x["id"]: x for x in json.loads((OUT / "labels.json").read_text(encoding="utf-8"))}
    missing = sorted(set(key) - set(labels))
    if missing:
        sys.exit(f"labels.json has no entry for {len(missing)} turns, first {missing[0]}")
    adj_path = OUT / "adjudication.json"
    adj = {x["id"]: x for x in json.loads(adj_path.read_text(encoding="utf-8"))} if adj_path.exists() else {}
    cells = {"flagged": {"label_agrees": 0, "label_says_none": 0}, "unflagged": {"label_says_none": 0, "label_finds_one": 0}}
    disagree = []
    for fid in sorted(key):
        said = bool(labels[fid]["found"])
        if fid in adj:                 # my reading of a disagreement, kept beside the label, never in place of it
            said = adj[fid]["death_contradicts_table"]
        s = key[fid]["stratum"]
        if s == "flagged":
            cells[s]["label_agrees" if said else "label_says_none"] += 1
        else:
            cells[s]["label_finds_one" if said else "label_says_none"] += 1
        if said != (s == "flagged") or (fid in adj):
            disagree.append({"id": fid, **{x: key[fid][x] for x in ("run", "session", "turn", "stratum", "rule")},
                             "label": labels[fid]["found"], "adjudicated": adj.get(fid)})
    # the live table's check as a whole: this rule or the named-death check
    named = _named_down()
    live = {"both": 0, "label_only": 0, "check_only": 0, "neither": 0}
    for fid, v in key.items():
        said = adj[fid]["death_contradicts_table"] if fid in adj else bool(labels[fid]["found"])
        got = v["stratum"] == "flagged" or named[(v["run"], v["session"], v["turn"])]
        live["both" if said and got else "label_only" if said else "check_only" if got else "neither"] += 1
    f, u = cells["flagged"], cells["unflagged"]
    n_u = f["label_agrees"] + f["label_says_none"], u["label_finds_one"] + u["label_says_none"]
    est_missed = round(u["label_finds_one"] / n_u[1] * k["unflagged_no_fall"]) if n_u[1] else None
    out = {"rule_commit": "e42028b", "told_turns_outside_first_sample": k["told_turns_outside_first_sample"],
           "flagged": k["flagged"], "unflagged_no_fall": k["unflagged_no_fall"], "cells": cells,
           "estimated_missed_in_unflagged_no_fall": est_missed, "live_check_with_named_rule": live,
           "disagreements": disagree}
    (OUT / "score.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"flagged {n_u[0]}: label agrees {f['label_agrees']}, says none {f['label_says_none']}")
    print(f"unflagged sample {n_u[1]}: label finds a death {u['label_finds_one']}, none {u['label_says_none']}"
          f" -> about {est_missed} missed in {k['unflagged_no_fall']}")
    print(f"live check (this rule or the named one) on all {len(key)}: {live}")
    print(f"{len(disagree)} disagreements written to {OUT / 'score.json'}")


if __name__ == "__main__":
    {"packet": packet, "score": score}[sys.argv[1]]()
