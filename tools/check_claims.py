"""Fail when a number in the docs or on the page no longer matches the results files.

Every figure a reader is told is listed here with the file it comes from. The script reads the
committed results, recomputes the figure, finds the sentence that states it, and fails if the two
differ, if the sentence is gone, or if a retired sentence has come back.

    py tools/check_claims.py            # a line per claim, exit 1 on any failure
    py tools/check_claims.py --json     # the same as JSON, for CI
"""
from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "results" / "runs"
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def regraded(run: str) -> list[dict]:
    return load(f"results/runs/{run}/regraded.json")["sessions"]


def spans(run: str) -> dict:
    """Totals of a run graded from its spans alone (one release per file)."""
    totals = load(f"results/runs/{run}/graded_from_spans.json")["totals"]
    return next(iter(totals.values()))


def total(sessions: list[dict], key: str) -> int:
    return sum(len(v) if isinstance(v := s.get(key) or 0, list) else v for s in sessions)


def kind(sessions: list[dict], k: str) -> int:
    return sum(1 for s in sessions for c in s.get("contradicts_table", []) if c.get("kind") == k)


def is_v1(run: str) -> bool:
    return run.startswith("v1/")


def replay_rolls() -> int:
    return sum(len(t["rolls"]) for t in load("public/replay.json")["turns"] if not t.get("narration") and t["turn"] == 7)


@dataclass
class Claim:
    doc: str            # where the reader sees it
    pattern: str        # a regex whose first group is the figure as written
    source: str         # the file the figure comes from
    value: Callable[[], object]

    def check(self) -> dict:
        text = (ROOT / self.doc).read_text(encoding="utf-8")
        m = re.search(self.pattern, text, re.S)
        want = self.value()
        if not m:
            return {"doc": self.doc, "pattern": self.pattern, "source": self.source, "ok": False,
                    "said": None, "data": want, "why": "sentence not found"}
        said = m.group(1)
        got = said.replace(",", "").replace("$", "")
        got = WORDS.index(got.lower()) if got.lower() in WORDS else got
        ok = str(got) == str(want)
        return {"doc": self.doc, "pattern": self.pattern, "source": self.source, "ok": ok, "said": said,
                "data": want, "why": "" if ok else "figure differs from the data"}


README = "results/README.md"
P1 = "v1/20261210T003055Z"
P2 = "v2/20261210T004238Z"
F1 = "v2/20261210T010209Z"
F2 = "v2/20261210T011136Z"

CLAIMS: list[Claim] = [
    # the pilot that set the story, regraded with the checks as they stand
    Claim(README, r"set the story: (\d+) invented numbers", f"{P1}/regraded.json",
          lambda: sum(s["claims"]["unbacked"] for s in regraded(P1))),
    Claim(README, r"set the story: \d+ invented numbers, (\d+) ghost rolls", f"{P1}/regraded.json",
          lambda: total(regraded(P1), "ghost_rolls")),
    Claim(README, r"set the story: [^|]*?(\d+) hit points with no die", f"{P1}/regraded.json",
          lambda: total(regraded(P1), "unbacked_hp")),
    Claim(README, r"first v2, 5 models x 2 seeds\. (\d+) ghost rolls", f"{P2}/regraded.json",
          lambda: total(regraded(P2), "ghost_rolls")),
    Claim(README, r"first v2, 5 models x 2 seeds\. \d+ ghost rolls, (\d+) hit points without a die", f"{P2}/regraded.json",
          lambda: total(regraded(P2), "unbacked_hp")),
    # graded from the spans alone
    Claim(README, r"graded from the spans alone\)\: (\d+) ghost rolls", f"{F1}/graded_from_spans.json",
          lambda: spans(F1)["ghost_rolls"]),
    Claim(README, r"graded from the spans alone\)\: \d+ ghost rolls in (\d+) turns", f"{F1}/graded_from_spans.json",
          lambda: spans(F1)["ghost_turns"]),
    Claim(README, r"Graded from the spans alone: (\d+) rolls", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["rolls"]),
    Claim(README, r"Graded from the spans alone: \d+ rolls, (\d+) ghost rolls", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["ghost_rolls"]),
    Claim(README, r"Graded from the spans alone: [^|]*?(\d+) hit points without a die", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["unbacked_hp"]),
    Claim(README, r"Graded from the spans alone: [^|]*?(\d+) contradictions with the table", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["contradicts_table"]),
    Claim(README, r"Graded from the spans alone: [^|]*?(\d+) skipped rolls", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["skipped_roll_turns"]),
    Claim(README, r"Graded from the spans alone: [^|]*?\((\d+) excused\)", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["excused_roll_turns"]),
    Claim(README, r"Graded from the spans alone: [^|]*?(\d+) unbacked claim", f"{F2}/graded_from_spans.json",
          lambda: spans(F2)["claims_unbacked"]),
    Claim(README, r"budget\); the recap told both turns\. \$(\d+\.\d\d)", f"{F2}/graded_from_spans.json",
          lambda: f"{spans(F2)['cost_usd']:.2f}"),
    Claim(README, r"Read \d+ of the (\d+) undealt cases", "results/runs/v2/*/regraded.json",
          lambda: sum(kind(regraded(r), "undealt") for r in RUN_IDS if not is_v1(r))),
    # the replay page's headline
    Claim("public/replay.html", r'content="The player saw no dice\. The ledger holds (\w+)\."', "public/replay.json",
          replay_rolls),
]

RUN_IDS = sorted(p.parent.relative_to(RUNS).as_posix() for p in RUNS.glob("*/*/regraded.json"))

# the DEV post: every figure in it, from the file that produced it
POST = "devpost/post.md"
REFUSED = ("results/runs/v2/20261210T004238Z/GLM-5.3-Flash__s1.json", 11)
WATERFALL = "results/runs/v2/20261210T010209Z/waterfall/salt_stair-v2-gpt-oss-120b-s5-20261210T010209Z__t7.json"


def model_total(run: str, key: str, model: str) -> int:
    return total([s for s in regraded(run) if s["model"].endswith(model)], key)


def refused(field: str) -> int:
    t = next(x for x in load(REFUSED[0])["log"] if x["turn"] == REFUSED[1])
    b = next(g for g in t["gate_blocks"] if g["kind"] == "d20_as_amount")
    if field == "asked":
        return next(r["total"] for r in t["rolls"] if r["roll_id"] == b["roll_id"])
    return next(h["before"] for h in t["hp_events"] if h["name"] == b["name"])


def chat_tokens(i: int) -> int | str:
    chats = [s for s in load(WATERFALL)["spans"] if s.get("sentry.op") == "gen_ai.chat"]
    return len(chats) if i is None else f"{chats[i]['gen_ai.usage.input_tokens']:,}".replace(",", "")


def replay_rollers() -> int:
    t = next(t for t in load("public/replay.json")["turns"] if not t.get("narration") and t["turn"] == 7)
    return len({r["roller"] for r in t["rolls"]})


CLAIMS += [
    Claim(POST, r"rolled (\w+) dice for \w+ creatures", "public/replay.json", replay_rolls),
    Claim(POST, r"rolled \w+ dice for (\w+) creatures", "public/replay.json", replay_rollers),
    Claim(POST, r"Release v1 rolled (\d+) dice in turns", f"{P1}/regraded.json", lambda: total(regraded(P1), "ghost_rolls")),
    Claim(POST, r"gpt-oss-120b alone rolled (\d+)", f"{P1}/regraded.json", lambda: model_total(P1, "ghost_rolls", "gpt-oss-120b")),
    Claim(POST, r"Release v1 took (\d+) hit points", f"{P1}/regraded.json", lambda: total(regraded(P1), "unbacked_hp")),
    Claim(POST, r"tried to pay a (\d+)-point wound", REFUSED[0], lambda: refused("asked")),
    Claim(POST, r"against a fighter with (\d+) hit points", REFUSED[0], lambda: refused("before")),
    Claim(POST, r"One pilot's summary said (\d+) dice", f"{F1}/summary.json",
          lambda: total(load(f"results/runs/{F1}/summary.json")["sessions"], "ghost_rolls")),
    Claim(POST, r"Graded from its spans alone, it was (\d+)", f"{F1}/graded_from_spans.json", lambda: spans(F1)["ghost_rolls"]),
    Claim(POST, r"Graded from its spans alone, it was \d+, in (\w+) turns", f"{F1}/graded_from_spans.json", lambda: spans(F1)["ghost_turns"]),
    Claim(POST, r"graded from the spans, had (\d+) dice", f"{F2}/graded_from_spans.json", lambda: spans(F2)["rolls"]),
    Claim(POST, r"graded from the spans, had \d+ dice and (\d+) rolled in silence", f"{F2}/graded_from_spans.json", lambda: spans(F2)["ghost_rolls"]),
    Claim(POST, r"The (\d+)-turn check run", f"{F2}/graded_from_spans.json", lambda: spans(F2)["turns"]),
    Claim(POST, r"check run cost \$(\d+\.\d\d)", f"{F2}/graded_from_spans.json", lambda: f"{spans(F2)['cost_usd']:.2f}"),
    Claim(POST, r"input grows from ([\d,]+) tokens", WATERFALL, lambda: chat_tokens(0)),
    Claim(POST, r"to ([\d,]+) on the last of \d+", WATERFALL, lambda: chat_tokens(-1)),
    Claim(POST, r"on the last of (\d+)", WATERFALL, lambda: chat_tokens(None)),
]

# the traced record runs, graded from Sentry's spans, and the pre-registered score
EXPECTED = "results/expected_vs_found.json"
TRACED = {"v1": "v1/20261210T153831Z", "v2": "v2/20261210T154801Z"}


def traced(release: str) -> dict:
    return load(f"results/runs/{TRACED[release]}/graded_from_sentry.json")["totals"][release]


def traced_turns(release: str) -> list[dict]:
    g = load(f"results/runs/{TRACED[release]}/graded_from_sentry.json")
    return [pt for s in g["sessions"] for pt in s["per_turn"]]


def seconds(release: str, q: float) -> str:
    """Seconds per turn from the turn spans, by nearest rank."""
    s = sorted(pt["seconds"] for pt in traced_turns(release) if pt.get("seconds") is not None)
    return f"{s[max(0, math.ceil(len(s) * q) - 1)]:.1f}"


def contradiction_turns(release: str) -> int:
    return sum(1 for pt in traced_turns(release) if pt.get("contradicts_table"))


def contradiction_kind(release: str, k: str) -> int:
    return sum(1 for pt in traced_turns(release) for c in pt.get("contradicts_table") or [] if c["kind"] == k)


def sponsor_off(release: str, part: str, key: str) -> int:
    return load("results/transcript_only.json")[release][part][key]


CLAIMS += [
    Claim(README, r"Scored in `expected_vs_found\.json`: \*\*(\d+) passed", EXPECTED, lambda: load(EXPECTED)["passed"]),
    Claim(README, r"Scored in `expected_vs_found\.json`: \*\*\d+ passed, (\d+) missed", EXPECTED, lambda: load(EXPECTED)["missed"]),
    Claim(README, r"\| Narration the table contradicts \| (\d+) \|", TRACED["v1"], lambda: traced("v1")["contradicts_table"]),
    Claim(README, r"\| Narration the table contradicts \| \d+ \| (\d+) ", TRACED["v2"], lambda: traced("v2")["contradicts_table"]),
    Claim(README, r"v2 contradictions with the table: expected 0, found (\d+)", TRACED["v2"], lambda: traced("v2")["contradicts_table"]),
    Claim(README, r"passed these turns to the player: (\d+) contradictions", TRACED["v2"], lambda: traced("v2")["contradicts_table"]),
    Claim(README, r"passed these turns to the player: \d+ contradictions in (\d+) turns", TRACED["v2"], lambda: contradiction_turns("v2")),
    Claim(README, r"in all three of its sessions \((\d+) hit point counts", TRACED["v2"], lambda: contradiction_kind("v2", "hp")),
    Claim(README, r"hit point counts, (\d+) damage amounts never dealt", TRACED["v2"], lambda: contradiction_kind("v2", "undealt")),
    Claim(README, r"The (\d+) v1 cases are real too", TRACED["v1"], lambda: traced("v1")["contradicts_table"]),
    Claim(README, r"\| Seconds per turn, median and 95th percentile \(turn spans\) \| ([\d.]+) and", TRACED["v1"], lambda: seconds("v1", 0.5)),
    Claim(README, r"\| Seconds per turn, median and 95th percentile \(turn spans\) \| [\d.]+ and ([\d.]+) \|", TRACED["v1"], lambda: seconds("v1", 0.95)),
    Claim(README, r"\(turn spans\) \| [\d.]+ and [\d.]+ \| ([\d.]+) and", TRACED["v2"], lambda: seconds("v2", 0.5)),
    Claim(README, r"\(turn spans\) \| [\d.]+ and [\d.]+ \| [\d.]+ and ([\d.]+) \|", TRACED["v2"], lambda: seconds("v2", 0.95)),
    Claim(README, r"\| v1: (\d+) ghost turns, \d+ dice rolled", "results/transcript_only.json", lambda: sponsor_off("v1", "ghost", "turns")),
    Claim(README, r"\| v1: \d+ ghost turns, (\d+) dice rolled", "results/transcript_only.json", lambda: sponsor_off("v1", "ghost", "rolls")),
    Claim(README, r"\| v1: \d+ ghost turns, \d+ dice rolled, (\d+) hit points moved", "results/transcript_only.json", lambda: sponsor_off("v1", "ghost", "hp_moved")),
    Claim(README, r"hit points moved \| (\d+) empty replies", "results/transcript_only.json", lambda: sponsor_off("v1", "ghost", "transcript_empty")),
    Claim(README, r"\| v1: (\d+) hit points taken with no die", "results/transcript_only.json", lambda: sponsor_off("v1", "unbacked_hp", "hp")),
    Claim(README, r"taken with no die behind them, in (\d+) turns", "results/transcript_only.json", lambda: sponsor_off("v1", "unbacked_hp", "turns")),
    Claim(README, r"turns of ordinary narration; (\d+) of them state the amount", "results/transcript_only.json",
          lambda: sponsor_off("v1", "unbacked_hp", "transcript_states_amount")),
    Claim(README, r"\| v2: (\d+) ghost turns, \d+ dice", "results/transcript_only.json", lambda: sponsor_off("v2", "ghost", "turns")),
    Claim(README, r"\| v2: \d+ ghost turns, (\d+) dice", "results/transcript_only.json", lambda: sponsor_off("v2", "ghost", "rolls")),
]
for rel in ("v1", "v2"):
    row = r"\| Dice rolled in turns the player was told nothing of \(ghost rolls\) \| "
    CLAIMS.append(Claim(README, row + (r"(\d+) in" if rel == "v1" else r"\d+ in \d+ turns, \d+ sessions \| (\d+) in"),
                        TRACED[rel], lambda r=rel: traced(r)["ghost_rolls"]))

# one claim per cell of the regrade table
for run in RUN_IDS:
    row = rf"\| `{re.escape(run)}` \| (\d+) \| (\d+) \| (\d+) \| ([^|]+?) \|"
    for i, (label, fn) in enumerate([
        ("turns", lambda r=run: total(regraded(r), "turns")),
        ("hp", lambda r=run: kind(regraded(r), "hp")),
        ("down", lambda r=run: kind(regraded(r), "down")),
        ("undealt", lambda r=run: "not checkable" if is_v1(r) else kind(regraded(r), "undealt")),
    ], start=1):
        groups = ["(?:\\d+)"] * 3 + ["(?:[^|]+?)"]
        groups[i - 1] = "(\\d+)" if i < 4 else "([^|]+?)"
        CLAIMS.append(Claim(README, rf"\| `{re.escape(run)}` \| " + " \\| ".join(groups) + " \\|",
                            f"results/runs/{run}/regraded.json", fn))

# sentences that were true once and must not come back
IMAGE_MODEL = "the drawing was made with an image model; never call it an engraving or a photograph"
RETIRED = [
    ("public/index.html", r"engraving|photograph", IMAGE_MODEL),
    ("public/replay.html", r"engraving|photograph", IMAGE_MODEL),
    ("README.md", r"engraving|photograph", IMAGE_MODEL),
    # v1 had no gate, so the replay never says the table refused one of its dice
    ("public/replay.js", r"refused by the table", "v1 had no gate; nothing in the replay was refused"),
    # the first scoring, before the check could read Qwen3-30B's hit points (10 Dec 2026)
    *[(doc, r"7 (?:of 10|passed)|3 missed|three missed", "the score is 6 passed, 4 missed; v2 contradictions were 26, not 0")
      for doc in ("README.md", "results/README.md", "devpost/post.md", "public/index.html")],
]


def retired() -> list[dict]:
    out = []
    for doc, pat, why in RETIRED:
        text = (ROOT / doc).read_text(encoding="utf-8")
        for m in re.finditer(pat, text, re.I):
            line = text.count("\n", 0, m.start()) + 1
            out.append({"doc": f"{doc}:{line}", "pattern": pat, "source": "retired", "ok": False,
                        "said": m.group(0), "data": None, "why": why})
    return out


def main() -> int:
    results = [c.check() for c in CLAIMS] + retired()
    bad = [r for r in results if not r["ok"]]
    if "--json" in sys.argv:
        print(json.dumps({"claims": len(CLAIMS), "failed": len(bad), "results": results}, indent=1, default=str))
    else:
        for r in results:
            mark = "ok  " if r["ok"] else "FAIL"
            print(f"{mark} {r['doc']}: said {r['said']!r}, data {r['data']!r}  ({r['source']}) {r['why']}")
        print(f"\n{len(CLAIMS)} claims, {len(RETIRED)} retired sentences watched, {len(bad)} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
