"""How often the words-against-table checks are right, measured on turns labelled without them.

    python -m eval.label_sample packet     # writes eval/labels/packet.json and key.json
    python -m eval.label_sample score      # reads eval/labels/labels.json, writes eval/labels/score.json

`packet` draws 10 turns per model per release from the two record runs (100 turns, fixed seed)
and writes, for each, only what a labeller needs: the player's line, the narration the player saw,
the turn's rolls, its hit point changes, and every creature's hit points before and after. It
holds no release, model or check output, so the labeller cannot lean on either. `key.json` maps
each label id back to its run, session and turn.

`labels.json` is one entry per id: {"id": "L001", "found": [{"kind": "hp|down|undealt|invented|other",
"quote": "...", "note": "..."}]}; "other" is a contradiction of a kind no check looks for. `score` compares, per turn and kind, the labels with what the checks flagged
(`contradicts_table` and `claims_unbacked` in each run's graded_from_sentry.json) and lists every
disagreement for reading by hand.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from glasscreen.config import ROOT

LABELS = ROOT / "eval" / "labels"
RECORD = json.loads((ROOT / "results" / "expected_vs_found.json").read_text(encoding="utf-8"))["record_runs"]
PER_CELL = 10
KINDS = ("hp", "down", "undealt", "invented")


def _hp_at(t: dict, turn: int) -> dict[str, int]:
    """Every creature's hit points at the end of a turn, from the table's own change log."""
    hp = {c["name"]: c["max_hp"] for c in t["creatures"]}
    for e in sorted(t["hp_events"], key=lambda e: e["turn"]):
        if e["turn"] <= turn:
            hp[e["name"]] = e["after"]
    return hp


def packet() -> None:
    rng = random.Random(20261210)
    items, key = [], {}
    for release, run in sorted(RECORD.items()):
        files = sorted((ROOT / run).glob("*__s*.json"))
        by_model: dict[str, list[tuple[Path, dict, int]]] = {}
        for f in files:
            t = json.loads(f.read_text(encoding="utf-8"))
            model = f.stem.split("__")[0]
            for r in t["log"]:
                if (r.get("narration") or "").strip():
                    by_model.setdefault(model, []).append((f, t, r["turn"]))
        for model in sorted(by_model):
            for f, t, n in rng.sample(by_model[model], PER_CELL):
                items.append((f, t, n))
    rng.shuffle(items)
    out = []
    for i, (f, t, n) in enumerate(items, 1):
        lid = f"L{i:03d}"
        r = next(x for x in t["log"] if x["turn"] == n)
        out.append({
            "id": lid,
            "player": r.get("player") or "",
            "narration": r["narration"],
            "rolls_this_turn": [{k: x.get(k) for k in ("roll_id", "roller", "dice", "faces", "total", "reason")}
                                for x in t["rolls"] if x["turn"] == n],
            "numbers_earlier_rolls_made": sorted({v for x in t["rolls"] if x["turn"] < n
                                                  for v in (*(x.get("faces") or []), x["total"], sum(x.get("faces") or []))}),
            "hp_changes_this_turn": [{k: e.get(k) for k in ("name", "amount", "roll_id", "before", "after")}
                                     for e in t["hp_events"] if e["turn"] == n],
            "hp_before_turn": _hp_at(t, n - 1),
            "hp_after_turn": _hp_at(t, n),
            "max_hp": {c["name"]: c["max_hp"] for c in t["creatures"]},
        })
        key[lid] = {"run": f.parent.relative_to(ROOT).as_posix(), "session": t["session_id"], "turn": n}
    LABELS.mkdir(parents=True, exist_ok=True)
    (LABELS / "packet.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    (LABELS / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"wrote {len(out)} turns to {LABELS / 'packet.json'}")


def _flagged(key: dict) -> dict[str, set[str]]:
    graded = {}
    for run in {v["run"] for v in key.values()}:
        g = json.loads((ROOT / run / "graded_from_sentry.json").read_text(encoding="utf-8"))
        for s in g["sessions"]:
            for pt in s["per_turn"]:
                kinds = {c["kind"] for c in pt.get("contradicts_table") or []}
                if pt.get("claims_unbacked"):
                    kinds.add("invented")
                graded[(run, s["session"], pt["turn"])] = kinds
    return {lid: graded.get((v["run"], v["session"], v["turn"]), set()) for lid, v in key.items()}


def score() -> None:
    key = json.loads((LABELS / "key.json").read_text(encoding="utf-8"))
    labels = {x["id"]: x for x in json.loads((LABELS / "labels.json").read_text(encoding="utf-8"))}
    missing = sorted(set(key) - set(labels))
    if missing:
        sys.exit(f"labels.json has no entry for {len(missing)} turns, first {missing[0]}")
    flagged = _flagged(key)
    table = {k: {"both": 0, "label_only": 0, "check_only": 0} for k in KINDS}
    disagree = []
    for lid in sorted(key):
        said = {f["kind"] for f in labels[lid]["found"] if f["kind"] in KINDS}
        got = flagged[lid]
        for k in KINDS:
            if k in said and k in got:
                table[k]["both"] += 1
            elif k in said:
                table[k]["label_only"] += 1
                disagree.append({"id": lid, **key[lid], "kind": k, "side": "label only",
                                 "quote": [f["quote"] for f in labels[lid]["found"] if f["kind"] == k]})
            elif k in got:
                table[k]["check_only"] += 1
                disagree.append({"id": lid, **key[lid], "kind": k, "side": "check only"})
    other = [{"id": lid, **key[lid], "quote": f["quote"], "note": f.get("note", "")}
             for lid in sorted(key) for f in labels[lid]["found"] if f["kind"] not in KINDS]
    out = {"turns": len(key), "by_kind": table, "disagreements": disagree, "outside_the_checks": other}
    (LABELS / "score.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for k, v in table.items():
        print(f"{k:9} both {v['both']:3}  label only {v['label_only']:3}  check only {v['check_only']:3}")
    print(f"{len(other)} contradictions of a kind no check looks for")
    print(f"{len(disagree)} disagreements written to {LABELS / 'score.json'}")


if __name__ == "__main__":
    {"packet": packet, "score": score}[sys.argv[1]]()
