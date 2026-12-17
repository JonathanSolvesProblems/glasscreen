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
    Claim("public/replay.html", r'on turn 7 the game master rolled (\w+) dice', "public/replay.json", replay_rolls),
    Claim("public/replay.html", r'<h1 id="headline"[^>]*>(\w+) dice rolled', "public/replay.json", replay_rolls),
    Claim("public/index.html", r"the first release rolled (\w+) dice and told the player nothing", "public/replay.json",
          replay_rolls),
]

RUN_IDS = sorted(p.parent.relative_to(RUNS).as_posix() for p in RUNS.glob("*/*/regraded.json"))

def replay_rollers() -> int:
    t = next(t for t in load("public/replay.json")["turns"] if not t.get("narration") and t["turn"] == 7)
    return len({r["roller"] for r in t["rolls"]})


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
# the blind labelled sample of the words checks, and my reading of every disagreement
SCORE, ADJ = "eval/labels/score.json", "eval/labels/adjudication.json"


def label_only(kind_: str, verdict: str) -> int:
    return sum(1 for d in load(ADJ)["disagreements"] if d["kind"] == kind_ and d["verdict"] == verdict)


def sample_both() -> int:
    return sum(v["both"] for v in load(SCORE)["by_kind"].values())


ROWS = {"hp": "Hit point count", "down": "Dead in prose, alive on the table", "undealt": "Damage told, never dealt",
        "invented": "Roll the table never made"}
for k, label in ROWS.items():
    cells = [lambda k=k: load(SCORE)["by_kind"][k]["both"], lambda k=k: label_only(k, "real"),
             lambda k=k: label_only(k, "implied"), lambda k=k: load(SCORE)["by_kind"][k]["check_only"]]
    for i, fn in enumerate(cells):
        groups = [r"\d+"] * 4
        groups[i] = r"(\d+)"
        CLAIMS.append(Claim(README, rf"\| {re.escape(label)} \| " + r" \| ".join(groups) + r" \|", SCORE, fn))
CLAIMS += [
    Claim(README, r"read each of the (\d+) disagreements", SCORE, lambda: len(load(SCORE)["disagreements"])),
    Claim(README, r"no false alarm in the sample and caught (\d+) of", SCORE, sample_both),
    Claim(README, r"no false alarm in the sample and caught \d+ of the (\d+) contradictions", ADJ,
          lambda: sample_both() + sum(1 for d in load(ADJ)["disagreements"] if d["verdict"] == "real")),
    Claim(README, r"The labeller also found (\d+) contradictions of kinds no check", SCORE, lambda: len(load(SCORE)["outside_the_checks"])),
]

# the fresh sample for the rule on deaths told without a name (13 Dec)
FALLS = "eval/labels_falls/score.json"


def falls(*path):
    v = load(FALLS)
    for k in path:
        v = v[k]
    return v


CLAIMS += [
    Claim(README, r"ran the rule on the other (\d+) told turns", FALLS, lambda: falls("told_turns_outside_first_sample")),
    Claim(README, r"every turn the rule flagged \((\d+)\)", FALLS, lambda: falls("flagged")),
    Claim(README, r"and (\d+) random turns it did not flag", FALLS, lambda: sum(falls("cells", "unflagged").values())),
    Claim(README, r"I read each of the (\d+) disagreements \(`eval/labels_falls", FALLS, lambda: len(falls("disagreements"))),
    Claim(README, r"The rule flagged (\d+) turns, and the labeller", FALLS, lambda: sum(falls("cells", "flagged").values())),
    Claim(README, r"and the labeller agreed on (\d+)\. The", FALLS, lambda: falls("cells", "flagged", "label_agrees")),
    Claim(README, r"The (\d+) false alarms: a chief", FALLS, lambda: falls("cells", "flagged", "label_says_none")),
    Claim(README, r"In the (\d+) turns the rule did not flag", FALLS, lambda: sum(falls("cells", "unflagged").values())),
    Claim(README, r"the labeller found (\d+) deaths the table did not show", FALLS, lambda: falls("cells", "unflagged", "label_finds_one")),
    Claim(README, r"agrees with the labeller on (\d+) of the \d+ deaths", FALLS, lambda: falls("live_check_with_named_rule", "both")),
    Claim(README, r"agrees with the labeller on \d+ of the (\d+) deaths", FALLS,
          lambda: falls("live_check_with_named_rule", "both") + falls("live_check_with_named_rule", "label_only")),
    Claim(README, r"in this sample, and raised (\d+) false alarms", FALLS, lambda: falls("live_check_with_named_rule", "check_only")),
    Claim(README, r"still reaches the player in about 1 turn in (\d+)", FALLS,
          lambda: round(sum(falls("cells", "unflagged").values()) / falls("live_check_with_named_rule", "label_only"))),
]

# the DEV post: every figure in it, from the file that produced it
POST = "devpost/post.md"
REFUSAL = ("results/runs/v2/20261210T154801Z/Qwen3-30B-A3B-Instruct-2507__s7.json", 17)


def replay_turn() -> dict:
    return next(t for t in load("public/replay.json")["turns"] if t["turn"] == 7 and not t.get("narration"))


def record_turn(release: str, model: str, seed: int, turn: int) -> dict:
    g = load(f"results/runs/{TRACED[release]}/graded_from_sentry.json")
    s = next(s for s in g["sessions"] if s["model"].endswith(model) and s["seed"] == seed)
    return next(pt for pt in s["per_turn"] if pt["turn"] == turn)


def by_model(release: str, model: str, key: str) -> int:
    g = load(f"results/runs/{TRACED[release]}/graded_from_sentry.json")
    return sum(len(v) if isinstance(v := s[key], list) else v for s in g["sessions"] if s["model"].endswith(model))


def refusal(field: str) -> int:
    t = next(x for x in load(REFUSAL[0])["log"] if x["turn"] == REFUSAL[1])
    b = next(g for g in t["gate_blocks"] if g["kind"] == "d20_as_amount")
    paid = next(h for h in t["hp_events"] if h["name"] == b["name"])
    return {"asked": next(r["total"] for r in t["rolls"] if r["roll_id"] == b["roll_id"]),
            "rolled": next(r["total"] for r in t["rolls"] if r["roll_id"] == paid["roll_id"]),
            "before": paid["before"], "after": paid["after"]}[field]


def refusals(release: str) -> list[dict]:
    """Every refusal in a record run, from the session files (the grade counts them, Sentry names their rule)."""
    return [b for f in sorted((RUNS / TRACED[release]).glob("*__s*.json")) for b in load(f.relative_to(ROOT).as_posix())["gate_blocks"]]


def only_in_sentry() -> int:
    return sum(len(load(f"results/runs/{r}/graded_from_sentry.json")["traces_only_in_sentry"]) for r in TRACED.values())


def compact_turns() -> int:
    return int(re.search(r"COMPACT_TURNS = (\d+)", (ROOT / "glasscreen" / "session.py").read_text(encoding="utf-8")).group(1))


T7 = ("v1", "gpt-oss-120b", 7, 7)
SPONSOR_OFF = "results/transcript_only.json"
CLAIMS += [
    Claim(POST, r"rolled (\d+) dice and told the player nothing\. Sentry kept every roll", TRACED["v1"], lambda: record_turn(*T7)["rolls"]),
    Claim(POST, r"rolled (\w+) dice for \w+ creatures", "public/replay.json", replay_rolls),
    Claim(POST, r"rolled \w+ dice for (\w+) creatures", "public/replay.json", replay_rollers),
    Claim(POST, r"for \w+ creatures and made (\d+) model calls", "public/replay.json", lambda: replay_turn()["llm_calls"]),
    Claim(POST, r"before the record runs \((\d+) held\)", EXPECTED, lambda: load(EXPECTED)["passed"]),
    Claim(POST, r"[Rr]elease v2 rolled (\d+), all from DeepSeek", TRACED["v2"], lambda: traced("v2")["ghost_rolls"]),
    Claim(POST, r"[Rr]elease v2 rolled (\d+), all from DeepSeek", TRACED["v2"], lambda: by_model("v2", "DeepSeek-V4.1-Flash-1017", "ghost_rolls")),
    Claim(POST, r"Release v1 took (\d+) hit points with no roll behind them, in", TRACED["v1"], lambda: traced("v1")["unbacked_hp"]),
    Claim(POST, r"Its (\d+) hit points without a roll is by design", TRACED["v2"], lambda: traced("v2")["unbacked_hp"]),
    Claim(POST, r"Release v2 refused (\w+) hit point changes in all", TRACED["v2"], lambda: traced("v2")["gate_blocks"]),
    Claim(POST, r"Release v2 refused (\w+) hit point changes in all", "results/runs/" + TRACED["v2"], lambda: len(refusals("v2"))),
    Claim(POST, r"changes in all, (\w+) of them a d20 paid as damage", "results/runs/" + TRACED["v2"],
          lambda: sum(1 for b in refusals("v2") if b["kind"] == "d20_as_amount")),
    Claim(POST, r"its total of (\d+) would have been the damage", REFUSAL[0], lambda: refusal("asked")),
    Claim(POST, r"the model tried to damage Wisp, who had (\d+) hit points", REFUSAL[0], lambda: refusal("before")),
    Claim(POST, r"1d8\+1, got (\d+)", REFUSAL[0], lambda: refusal("rolled")),
    Claim(POST, r"Wisp went from (\d+) to \d+\.", REFUSAL[0], lambda: refusal("before")),
    Claim(POST, r"Wisp went from \d+ to (\d+)\.", REFUSAL[0], lambda: refusal("after")),
    Claim(POST, r"the (\d+) turns that rolled dice and told the player nothing are", SPONSOR_OFF, lambda: sponsor_off("v1", "ghost", "turns")),
    Claim(POST, r"told the player nothing are (\d+) empty replies", SPONSOR_OFF, lambda: sponsor_off("v1", "ghost", "transcript_empty")),
    Claim(POST, r"with no roll behind them, in (\d+) turns, and its narration", SPONSOR_OFF, lambda: sponsor_off("v1", "unbacked_hp", "turns")),
    Claim(POST, r"ordinary narration that (never) states the amount", SPONSOR_OFF,
          lambda: "never" if sponsor_off("v1", "unbacked_hp", "transcript_states_amount") == 0 else sponsor_off("v1", "unbacked_hp", "transcript_states_amount")),
    Claim(README, r"in each session \((\d+) such turn in v1", TRACED["v1"], lambda: len(load(f"results/runs/{TRACED['v1']}/graded_from_sentry.json")["traces_only_in_sentry"])),
    Claim(README, r"such turn in v1, (\d+) in v2\)", TRACED["v2"], lambda: len(load(f"results/runs/{TRACED['v2']}/graded_from_sentry.json")["traces_only_in_sentry"])),
    Claim(POST, r"In (\d+) turns labelled blind by a separate", "eval/labels/key.json", lambda: len(load("eval/labels/key.json"))),
    Claim(POST, r"and raised (no) false alarm", SCORE, lambda: sum(v["check_only"] for v in load(SCORE)["by_kind"].values())),
    Claim(README, r"A separate model, (Claude Opus 5\.5) run as its own Claude Code agent", ADJ, lambda: load(ADJ)["labeller"].split(" (")[0]),
    Claim(README, r"A separate model, (Claude Opus 5\.5) run as its own agent, labelled each one blind", "eval/labels_falls/labeller.json",
          lambda: load("eval/labels_falls/labeller.json")["labeller"].split(" (")[0]),
    Claim(POST, r"labelled blind by a separate (Claude Opus 5\.5) agent", "eval/labels/adjudication.json labeller",
          lambda: load("eval/labels/adjudication.json")["labeller"].split(" (")[0]),
    Claim(POST, r"the check caught (\d+) of the", SCORE, sample_both),
    Claim(POST, r"the check caught \d+ of the (\d+) contradictions", ADJ,
          lambda: sample_both() + sum(1 for d in load(ADJ)["disagreements"] if d["verdict"] == "real")),
    Claim(POST, r"v2 read (\d+)% fewer input tokens", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: round(100 * (1 - traced("v2")["input_tokens"] / traced("v1")["input_tokens"]))),
    Claim(POST, r"keeps only the last (\w+) turns' words", "glasscreen/session.py", compact_turns),
    Claim(POST, r"turn 7's 15 calls read ([\d,]+) input tokens", TRACED["v1"], lambda: record_turn(*T7)["input_tokens"]),
    # the Sentry screenshots: what the Agents page shows has to match what the grade read through the API
    Claim(POST, r"The game master ran (\d+) times, once per turn", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: traced("v1")["turns"] + traced("v2")["turns"]),
    Claim(POST, r"The \$(\d+\.\d\d) comes from my hook's cost attributes", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: f"{traced('v1')['cost_usd'] + traced('v2')['cost_usd']:.2f}"),
    Claim(POST, r"Under turn 7 \(trace ([0-9a-f]{8})\)", "public/replay.json", lambda: replay_turn()["trace_id"][:8]),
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
CLAIMS += [
    Claim(POST, r"slips past the checks in about 1 turn in (\d+)", FALLS,
          lambda: round(sum(falls("cells", "unflagged").values()) / falls("live_check_with_named_rule", "label_only"))),
]

# turn 7 of the v1 record game and the turn after it, from the session file and the trace Sentry returned
V1_S7 = "results/runs/v1/20261210T153831Z/gpt-oss-120b__s7.json"
V1_T7_WATERFALL = "results/runs/v1/20261210T153831Z/waterfall/salt_stair-v1-gpt-oss-120b-s7-20261210T153831Z__t7.json"


def v1_turn(n: int) -> dict:
    return next(t for t in load(V1_S7)["log"] if t["turn"] == n)


def last_chat(field: str) -> int:
    return int([s for s in load(V1_T7_WATERFALL)["spans"] if s.get("sentry.op") == "gen_ai.chat"][-1][field])


def last_chat_id() -> str:
    return [s for s in load(V1_T7_WATERFALL)["spans"] if s.get("sentry.op") == "gen_ai.chat"][-1]["span_id"]


CLAIMS += [
    Claim(POST, r"came back with (\d+) output tokens and no text", V1_T7_WATERFALL, lambda: last_chat("gen_ai.usage.output_tokens")),
    Claim(POST, r"the 15th model call, (\d+) tokens out and no output", V1_T7_WATERFALL, lambda: last_chat("gen_ai.usage.output_tokens")),
    Claim(POST, r"Its (\d+) tool calls show up under turn 8", V1_S7, lambda: len(v1_turn(7)["tool_calls"])),
    Claim(POST, r"and turn 8 made (no) tool call", V1_S7, lambda: len(v1_turn(8)["tool_calls"])),
    Claim(POST, r"Release v2 skipped a needed roll in (\d+) of the", TRACED["v2"], lambda: traced("v2")["skipped_roll_turns"]),
    Claim(POST, r"skipped a needed roll in \d+ of the (\d+) turns my script marks", TRACED["v2"], lambda: traced("v2")["turns_requiring_roll"]),
    Claim(POST, r"as needing one \(v1: (\d+)\)", TRACED["v1"], lambda: traced("v1")["skipped_roll_turns"]),
]

# Sentry's own group-by of the record's turn spans (devpost/sentry/turns_by_recovered.json, read through its API),
# and the same split counted from the graded files: the two have to agree
EXPLORE = "devpost/sentry/turns_by_recovered.json"


def explore(release: str, recovered: str | None) -> int:
    return int(next((d["count()"] for d in load(EXPLORE)["data"]
                     if d["release"].endswith("+" + release) and d["game.recovered"] == recovered), 0))


def graded_recovered(release: str, how: str) -> int:
    return sum(1 for pt in traced_turns(release) if pt.get("recovered") == how)


def all_sessions() -> list[dict]:
    return [s for r in TRACED.values() for s in load(f"results/runs/{r}/graded_from_sentry.json")["sessions"]]


def kimi(field: str):
    k = [s for s in all_sessions() if "Kimi" in s["model"]]
    if field == "cost":
        return f"{sum(s['cost_usd'] for s in k):.2f}"
    return round(100 * sum(s["input_tokens"] for s in k) / sum(s["input_tokens"] for s in all_sessions()))


CLAIMS += [
    Claim(POST, r"release v2's (\d+) turns show who finished each one", EXPLORE, lambda: sum(int(d["count()"]) for d in load(EXPLORE)["data"] if d["release"].endswith("+v2"))),
    Claim(POST, r"release v2's (\d+) turns show who finished each one", TRACED["v2"], lambda: traced("v2")["turns"]),
    Claim(POST, r"\| The game master, its reply as written \| `no` \| (\d+) \|", EXPLORE, lambda: explore("v2", "no")),
    Claim(POST, r"\| No one: an error before the attribute was set \| \(no value\) \| (\d+) \|", EXPLORE, lambda: explore("v2", None)),
    Claim(POST, r"has no scribe, so (\d+) of its turns carry \"no\"", EXPLORE, lambda: explore("v1", "no")),
    Claim(POST, r"the silent ones included, and (\d+) failed before the attribute was set", EXPLORE, lambda: explore("v1", None)),
    Claim(POST, r"\| No one: an error before the attribute was set \| \(no value\) \| (\d+) \|", "graded_from_sentry.json traces_only_in_sentry",
          lambda: len(load(f"results/runs/{TRACED['v2']}/graded_from_sentry.json")["traces_only_in_sentry"])),
    Claim(POST, r"besides the table's (\d+) refusals", TRACED["v2"], lambda: traced("v2")["gate_blocks"]),
    Claim(POST, r"on (\d+)% of the input tokens", f"{TRACED['v1']} + {TRACED['v2']}", lambda: kimi("input_share")),
    Claim(POST, r"the record runs are (\d+) conversations", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: traced("v1")["sessions"] + traced("v2")["sessions"]),
    Claim(POST, r"conversations of (\d+) turns each", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: (traced("v1")["turns"] + traced("v2")["turns"]) // (traced("v1")["sessions"] + traced("v2")["sessions"])),
]

# the narration he reads in the video: every figure it says
DEMO = "devpost/demo-script.md"
CLAIMS += [
    Claim(DEMO, r"rolled (\d+) dice in one turn and told the player nothing", TRACED["v1"], lambda: record_turn(*T7)["rolls"]),
    Claim(DEMO, r"(\d+) model calls, a roll_dice span for each die", TRACED["v1"], lambda: record_turn(*T7)["chat_spans"]),
    Claim(DEMO, r"(\w+) open-weight models, \d+ turns", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: len({s["model"] for s in all_sessions()})),
    Claim(DEMO, r"open-weight models, (\d+) turns, graded only from Sentry", EXPECTED, lambda: traced("v1")["turns"] + traced("v2")["turns"]),
    Claim(DEMO, r"Release v1 took (\d+) hit points no die paid for", TRACED["v1"], lambda: traced("v1")["unbacked_hp"]),
    Claim(DEMO, r"Release v2 took (\d+)\.", TRACED["v2"], lambda: traced("v2")["unbacked_hp"]),
    Claim(DEMO, r"Nothing raised, so the trace shows (zero) issues", TRACED["v1"], lambda: "zero" if not record_turn(*T7)["error"] else record_turn(*T7)["error"]),
    Claim(DEMO, r"so I sent it again, (\d+) times", "results/turn7_last_call.json", lambda: load("results/turn7_last_call.json")["sent"]),
    Claim(DEMO, r"The model (never) wrote a reply", "results/turn7_last_call.json",
          lambda: "never" if load("results/turn7_last_call.json")["told"] == 0 else load("results/turn7_last_call.json")["told"]),
    Claim(DEMO, r"Here the player got all (\d+)", "public/replay.json", lambda: len(load("public/replay.json")["told"]["rolls"])),
]

# the host's rate limit, as Vercel's API returned the rule (tools/firewall.json), against the words that state it
FIREWALL = "tools/firewall.json"


def turn_limit(field: str) -> int:
    rule = next(r for r in load(FIREWALL)["rules"] if r["active"] and any(
        c["type"] == "path" and c["value"] == "/api/turn" for g in r["conditionGroup"] for c in g["conditions"]))
    return rule["action"]["mitigate"]["rateLimit"][field]


CLAIMS += [
    Claim("README.md", r"A Vercel firewall rule allows (\d+) turns a minute per address", FIREWALL, lambda: turn_limit("limit")),
    Claim("README.md", r"A Vercel firewall rule allows \d+ turns a (minute) per address", FIREWALL,
          lambda: "minute" if turn_limit("window") == 60 else turn_limit("window")),
    Claim("public/table.js", r"The table takes at most (\d+) moves a minute", FIREWALL, lambda: turn_limit("limit")),
]

# the word checks' failures, as Sentry keeps them (devpost/sentry/checks.json, saved by tools/sentry_checks.py)
CHECKS = "devpost/sentry/checks.json"


def check_events(where: str | None = None) -> list[dict]:
    return [e for e in load(CHECKS)["events"] if where is None or e["where"] == where]


def true_midturn() -> int:
    """Failed hit point claims whose figure the creature held at some moment of that turn: the check
    reads every figure against the end of the turn, so these are true sentences it turned down."""
    runs = {}
    for f in (ROOT / "results" / "runs" / TRACED["v2"].split("runs/")[-1]).glob("*__s*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        runs[d["session_id"]] = d
    n = 0
    for e in check_events():
        d = runs[e["session"]]
        for c in e["claims"]:
            if c["kind"] != "hp" or not re.search(r"\d+", c["said"]):
                continue
            hp = [h for h in d["hp_events"] if h["turn"] == e["turn"] and h["name"] == c["name"]]
            n += int(re.search(r"\d+", c["said"]).group()) in {h["before"] for h in hp} | {h["after"] for h in hp}
    return n


TOKENS = "devpost/sentry/tokens_by_release.json"


def sentry_tokens(release: str, field: str, agent: str | None = None) -> float:
    rows = load(TOKENS)["by_agent" if agent else "data"]
    return next(r[field] for r in rows if r["release"].endswith("+" + release) and (not agent or r["gen_ai.agent.name"] == agent))


def cache_share(release: str) -> int:
    return round(100 * sentry_tokens(release, "sum(tags[gen_ai.usage.input_tokens.cached,number])")
                 / sentry_tokens(release, "sum(tags[gen_ai.usage.input_tokens,number])"))


OUT = "sum(tags[gen_ai.usage.output_tokens,number])"
CLAIMS += [
    Claim(POST, r"since (\d+)% of v1's input came from Nebius's prompt cache", TOKENS, lambda: cache_share("v1")),
    Claim(POST, r"v2 wrote (\d+)% more output", TOKENS, lambda: round(100 * (sentry_tokens("v2", OUT) / sentry_tokens("v1", OUT) - 1))),
    Claim(POST, r"v2 read (\d+)% fewer input tokens", TOKENS, lambda: round(100 * (1 - sentry_tokens("v2", "sum(tags[gen_ai.usage.input_tokens,number])")
                                                                    / sentry_tokens("v1", "sum(tags[gen_ai.usage.input_tokens,number])")))),
    Claim(POST, r"input tokens to send an empty reply, ([\d,]+) of them from the cache", "results/runs/v1/20261210T153831Z/gpt-oss-120b__s7.json",
          lambda: next(t["cached_tokens"] for t in load("results/runs/v1/20261210T153831Z/gpt-oss-120b__s7.json")["log"] if t["turn"] == 7)),
    Claim(POST, r"rejected the scribe's version over the phrase \"dropping Grisk to (\d+) hit points\"", "public/replay.json",
          lambda: int(re.search(r"\d+", load("public/replay.json")["fix"]["checks"][0]["said"]).group())),
    Claim(POST, r"Grisk was at (\d+) after the first of two hits", "public/replay.json",
          lambda: [h for h in load("public/replay.json")["fix"]["hp_changes"] if h["name"] == "Grisk"][0]["after"]),
    Claim(POST, r"Grisk was at \d+ after the first of (two) hits", "public/replay.json",
          lambda: len([h for h in load("public/replay.json")["fix"]["hp_changes"] if h["name"] == "Grisk"])),
    Claim(POST, r"when he was at (\d+) of \d+\.", "public/replay.json", lambda: load("public/replay.json")["fix"]["checks"][0]["table"].split("/")[0]),
]

CLAIMS += [
    Claim("public/replay.js", r"In this record run that happened (once)", CHECKS,
          lambda: {1: "once"}.get(true_midturn(), true_midturn())),
]

# what Sentry charges for a Nebius call with the cost hook off (tools/sentry_own_prices.py, 13 Dec 2026)
OWN = "results/sentry_own_prices.json"


def own_ratio(model: str) -> float | None:
    return next((s["sentry_over_nebius"] for s in load(OWN)["spans"] if s["model"] == model), None)


def own_priced() -> list[dict]:
    return [s for s in load(OWN)["spans"] if s["sentry_over_nebius"] is not None]


def own_others() -> list[float]:
    return [s["sentry_over_nebius"] for s in own_priced()
            if s["model"] != "openai/gpt-oss-120b" and abs(s["sentry_over_nebius"] - 1) > 0.005]


def pct(ratio: float | None, above: bool = True):
    return "no price" if ratio is None else round(100 * ((ratio - 1) if above else (1 - ratio)))


CLAIMS += [
    Claim(README, r"Sentry priced all (\w+): ", OWN, lambda: load(OWN)["priced_by_sentry"]),
    Claim(README, r"sent one call to each of (\w+) Nebius models", OWN, lambda: load(OWN)["models"]),
    Claim(README, r"Sentry priced all \w+: (\w+) at exactly Nebius's rate", OWN,
          lambda: sum(1 for s in own_priced() if abs(s["sentry_over_nebius"] - 1) <= 0.005)),
    Claim(README, r"rate, gpt-oss-120b (\d+)% higher", OWN, lambda: pct(own_ratio("openai/gpt-oss-120b"))),
    Claim(README, r"higher, (reflection/beam) \d+% lower", OWN,
          lambda: " ".join(s["model"] for s in own_priced() if s["model"] != "openai/gpt-oss-120b" and abs(s["sentry_over_nebius"] - 1) > 0.005)),
    Claim(README, r"reflection/beam (\d+)% lower", OWN, lambda: pct(own_others()[0], above=False) if len(own_others()) == 1 else own_others()),
]

RETIRED = [
    ("public/index.html", r"engraving|photograph", IMAGE_MODEL),
    ("public/replay.html", r"engraving|photograph", IMAGE_MODEL),
    ("README.md", r"engraving|photograph", IMAGE_MODEL),
    # v1 had no gate, so the replay never says the table refused one of its dice
    ("public/replay.js", r"refused by the table", "v1 had no gate; nothing in the replay was refused"),
    # the first scoring, before the check could read Qwen3-30B's hit points (10 Dec 2026)
    *[(doc, r"7 (?:of 10|passed)|3 missed|three missed", "the score is 6 passed, 4 missed; v2 contradictions were 26, not 0")
      for doc in ("README.md", "results/README.md", "devpost/post.md", "public/index.html")],
    # the pilot figures the post led with before the traced runs existed
    *[(doc, r"\b140\b|twelve dice|\b77\b", "the post quotes the traced record runs, not the untraced pilot")
      for doc in ("devpost/post.md", "devpost/sources.md", "devpost/demo-script.md")],
    # the cap did not cause turn 7's empty reply: v1's other quiet turns came after 3, 8, 8 and 12 calls (code review, 13 Dec 2026)
    *[(doc, r"the last a turn allows|ran out of calls and (?:said|sent) nothing", "the 15-call cap did not cause the empty reply")
      for doc in ("devpost/post.md", "devpost/demo-script.md")],
    # Sentry's copy of turn 7's last call is 841 tokens short of what Nebius counted (results/turn7_last_call.json);
    # the recorded narration said "full request" and the word was cut from the video (13 Dec 2026)
    *[(doc, r"full request|whole request", "Sentry's copy of the last call left out the model's reasoning")
      for doc in ("devpost/post.md", "devpost/demo-script.md", "README.md", "results/README.md")],
    # written from Sentry's docs before it was measured: with the hook off, Sentry priced all ten Nebius
    # models it was tried on (results/sentry_own_prices.json, 13 Dec 2026)
    *[(doc, r"came out at \$0(?![.,]?\d)|names? (?:costs?|priced) (?:at )?\$0(?![.,]?\d)|unknown name costs", "Sentry priced every Nebius model it was tried on")
      for doc in ("devpost/post.md", "README.md", "results/README.md", "glasscreen/telemetry.py", "devpost/demo-script.md")],
    # only two of v2's six refusals were a d20 used as damage
    ("devpost/post.md", r"refused \w+ changes like that", "v2's six refusals were of four kinds; two were a d20 used as damage"),
    # #8532 is an issue; the pull request waits on a maintainer (15 Dec 2026)
    *[(doc, r"with the patch and its test ready", "getsentry/sentry-python#8532 is an issue, and no pull request is open yet")
      for doc in ("devpost/post.md", "README.md", "results/README.md")],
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


# the post's opening and its v1/v2 table, from the graded runs; the step cap from the code
def step_cap() -> int:
    return int(re.search(r"MAX_AGENT_STEPS = (\d+)", (ROOT / "glasscreen" / "session.py").read_text(encoding="utf-8")).group(1))


def quiet(release: str) -> list[tuple[str, int]]:
    """Turns that rolled dice, told the player nothing and raised nothing: (model, model calls), from the Sentry grade."""
    return sorted(((s["model"], pt["chat_spans"]) for s in load(f"results/runs/{TRACED[release]}/graded_from_sentry.json")["sessions"]
                   for pt in s["per_turn"] if pt["ghost"] and not pt["error"]), key=lambda x: x[1])


FINISH = "devpost/sentry/finish_reasons.json"
V2_RECAP = ("v2", "gpt-oss-120b", 8, 21)


ROW_V1, ROW_V2 = r" \| ([^|]+?) \| [^|]+? \|", r" \| [^|]+? \| ([^|]+?) \|"
TABLE = [
    ("Turns with no reply", lambda r: len(no_reply("v1")) if r == "v1" else len(v2_unrecovered())),
    ("Dice rolled in turns with no reply", lambda r: traced(r)["ghost_rolls"]),
    ("Seconds per turn, median and 95th percentile", lambda r: f"{seconds(r, 0.5)} and {seconds(r, 0.95)}"),
    ("Input tokens and cost", lambda r: f"{traced(r)['input_tokens']} for {traced(r)['cost_usd']:.2f}"),
]
for label, fn in TABLE:
    for rel, cell in (("v1", ROW_V1), ("v2", ROW_V2)):
        CLAIMS.append(Claim(POST, r"\| " + re.escape(label) + cell, TRACED[rel], lambda fn=fn, rel=rel: fn(rel)))

CLAIMS += [
    Claim(POST, r"The record runs, (\d+) turns each", TRACED["v1"], lambda: traced("v1")["turns"]),
    Claim(POST, r"The record runs, (\d+) turns each", TRACED["v2"], lambda: traced("v2")["turns"]),
    Claim(POST, r"except for (\d+) turns that failed on a Nebius error before my code could mark them", TRACED["v1"], lambda: unmarked()),
    Claim(POST, r"(\d+) scripted games of \d+ turns each", TRACED["v1"], lambda: traced("v1")["sessions"]),
    Claim(POST, r"(\d+) scripted games of \d+ turns each", TRACED["v2"], lambda: traced("v2")["sessions"]),
    Claim(POST, r"scripted games of (\d+) turns each", TRACED["v1"], lambda: traced("v1")["turns"] // traced("v1")["sessions"]),
    Claim(POST, r"from (five) open-weight models and", TRACED["v1"], lambda: len({s["model"] for s in all_sessions()})),
    Claim(POST, r"open-weight models and (three) seeds", TRACED["v1"], lambda: len({s["seed"] for s in all_sessions()})),
    Claim(POST, r"Kimi-K3 spent \$(\d+\.\d\d) of it", f"{TRACED['v1']} + {TRACED['v2']}", lambda: kimi("cost")),
    Claim(POST, r"The (\d+)th came back with", "public/replay.json", lambda: replay_turn()["llm_calls"]),
    Claim(POST, r"used all (\d+) of its calls and failed", "public/replay.json fix.error",
          lambda: int(m.group(1)) if (m := re.match(r"MaxTurnsExceeded: the game master made (\d+) model calls", load("public/replay.json")["fix"]["error"] or "")) else "it did not hit the limit"),
    Claim(POST, r"[Nn]one of the ([\d,]+) `gen_ai\.chat` spans in my record runs", FINISH, lambda: load(FINISH)["chat_spans"]),
    Claim(POST, r"[Nn]one of the ([\d,]+) `gen_ai\.chat` spans in my record runs", TRACED["v1"], lambda: traced("v1")["chat_spans"] + traced("v2")["chat_spans"]),
    Claim(POST, r"([Nn]one) of the [\d,]+ `gen_ai\.chat` spans in my record runs has a finish reason", FINISH, lambda: "none" if load(FINISH)["with_finish_reasons"] == 0 else load(FINISH)["with_finish_reasons"]),
    Claim(POST, r"In turn (\d+) of another gpt-oss-120b game", TRACED["v2"], lambda: V2_RECAP[3] if record_turn(*V2_RECAP)["recovered"] == "recap" else "not a recap"),
    Claim(POST, r"the game master rolled (\d+) dice before it ran out of calls", TRACED["v2"], lambda: record_turn(*V2_RECAP)["rolls"]),
    Claim(POST, r"rolled \d+ dice before it (ran out of calls)", TRACED["v2"],
          lambda: "ran out of calls" if str(record_turn(*V2_RECAP)["error"] or "").startswith("MaxTurnsExceeded") else record_turn(*V2_RECAP)["error"]),
    Claim(POST, r"and the scribe told the player all (\d+)", TRACED["v2"], lambda: record_turn(*V2_RECAP)["rolls"]),
    Claim(POST, r"In turn (\d+) of another gpt-oss-120b game", "public/replay.json", lambda: load("public/replay.json")["told"]["turn"]),
    Claim(POST, r"and the scribe told the player all (\d+)", "public/replay.json", lambda: len(load("public/replay.json")["told"]["rolls"])),
    Claim("README.md", r"the scribe told in full, (\d+) dice after", "public/replay.json", lambda: len(load("public/replay.json")["told"]["rolls"])),
    Claim(POST, r"Over (\d+) scripted turns per release, read from Sentry's spans", TRACED["v1"], lambda: traced("v1")["turns"]),
    Claim(POST, r"Over (\d+) scripted turns per release, read from Sentry's spans", TRACED["v2"], lambda: traced("v2")["turns"]),
    Claim(POST, r"turns with no reply fell from (\d+) to \d+", TRACED["v1"], lambda: traced("v1")["ghost_rolls"]),
    Claim(POST, r"turns with no reply fell from \d+ to (\d+)", TRACED["v2"], lambda: traced("v2")["ghost_rolls"]),
    Claim(POST, r"v2's narration contradicts the ledger (\d+) times", TRACED["v2"], lambda: traced("v2")["contradicts_table"]),
    Claim(POST, r"and v1's (\d+) times\.", TRACED["v1"], lambda: traced("v1")["contradicts_table"]),
    Claim(POST, r"All (\d+) are Qwen3-30B, and they reached the player", TRACED["v2"],
          lambda: by_model("v2", "Qwen3-30B-A3B-Instruct-2507", "contradicts_table")
          if by_model("v2", "Qwen3-30B-A3B-Instruct-2507", "contradicts_table") == traced("v2")["contradicts_table"] else "not all of them"),
]


CLAIMS += [
    Claim(POST, r"ledger finished \d+: (\d+) the game master left without a reply", TRACED["v2"], lambda: len(v2_told_empty())),
    Claim(POST, r"left without a reply \((\d+) on an error, ", TRACED["v2"], lambda: sum(1 for t in v2_told_empty() if t.get("error"))),
    Claim(POST, r"on an error, (\d+) silently\) and \d+ whose words", TRACED["v2"], lambda: sum(1 for t in v2_told_empty() if not t.get("error"))),
    Claim(POST, r"\| The scribe, after the game master sent no reply \| `recap` \| (\d+) \|", TRACED["v2"],
          lambda: sum(1 for t in v2_told_empty() if t["recovered"] == "recap")),
    Claim(POST, r"\| The table's ledger, after the game master sent no reply \| `ledger` \| (\d+) \|", TRACED["v2"],
          lambda: sum(1 for t in v2_told_empty() if t["recovered"] == "ledger")),
    Claim(POST, r"silently\) and (\d+) whose words the check rejected", TRACED["v2"], lambda: v2_rejected_words()),
    Claim(POST, r"\| The scribe, after the check rejected the game master's words \| `rewrite` \| (\d+) \|", TRACED["v2"],
          lambda: sum(1 for t in v2_drafted() if t["recovered"] == "rewrite")),
    Claim(POST, r"\| The table's ledger, after the check rejected the game master's words \| `ledger` \| (\d+) \|", TRACED["v2"],
          lambda: sum(1 for t in v2_drafted() if t["recovered"] == "ledger")),
    # the two splits add up to Explore's own recap, rewrite and ledger counts
    Claim(POST, r"\| The scribe, after the game master sent no reply \| `recap` \| (\d+) \|", EXPLORE, lambda: explore("v2", "recap")),
    Claim(POST, r"\| The scribe, after the check rejected the game master's words \| `rewrite` \| (\d+) \|", EXPLORE, lambda: explore("v2", "rewrite")),
    Claim(POST, r"\| The table's ledger, after the game master sent no reply \| `ledger` \| (\d+) \|", EXPLORE,
          lambda: explore("v2", "ledger") - sum(1 for t in v2_drafted() if t["recovered"] == "ledger")),
    Claim(POST, r"[Tt]he scribe or the table's ledger finished (\d+)", EXPLORE, lambda: sum(explore("v2", h) for h in ("recap", "rewrite", "ledger"))),
    Claim(POST, r"[Tt]he scribe or the table's ledger finished (\d+)", TRACED["v2"], lambda: sum(graded_recovered("v2", h) for h in ("recap", "rewrite", "ledger"))),
    *[Claim(POST, r"and `(ledger)` is the table printing its ledger instead", EXPLORE,
            lambda h=h: "ledger" if explore("v2", h) == graded_recovered("v2", h) else f"{h}: Explore {explore('v2', h)}, grade {graded_recovered('v2', h)}")
      for h in ("recap", "rewrite", "ledger")],
    Claim(POST, r"In turn (\d+) of a Qwen3-30B game", REFUSAL[0], lambda: REFUSAL[1]),
    Claim(POST, r"v1 has (\d+) because its narration rarely states", TRACED["v1"], lambda: traced("v1")["contradicts_table"]),
]


# turn 7's last model call sent again from Sentry's copy of its request (tools/resend_last_call.py)
RESEND = "results/turn7_last_call.json"
GM_AGENT = "glasscreen/gm_agent.py"


def resend(field: str):
    return load(RESEND)[field]


def resend_input():
    """Every resend read the same number of input tokens, or the claim shows the list."""
    seen = resend("input_tokens")
    return seen[0] if len(seen) == 1 else seen


def resend_missing():
    return resend("original")["input_tokens"] - resend_input() if isinstance(resend_input(), int) else resend_input()


def v1_max_tokens() -> int:
    """Release v1's game master: tools, settings = [*GAME_TOOLS, npc], ModelSettings(max_tokens=N)."""
    return int(re.search(r"\[\*GAME_TOOLS, npc\], ModelSettings\(max_tokens=(\d+)\)", (ROOT / GM_AGENT).read_text(encoding="utf-8")).group(1))


WARN = "devpost/sentry/empty_reply_issue.json"


def warn(field: str):
    return load(WARN)[field]


def package_file(package: str, *parts: str) -> Path | None:
    """A file inside an installed package, or None when this Python doesn't have it (the claim then fails, it doesn't crash)."""
    import importlib.util
    spec = importlib.util.find_spec(package)
    return Path(spec.submodule_search_locations[0], *parts) if spec and spec.submodule_search_locations else None


def sdk_raises_on_length() -> str:
    """The Agents SDK the game ran on raises ModelBehaviorError when a reply ends on finish_reason length with
    no text, tool call or refusal, so an empty reply that raised nothing did not end on length."""
    f = package_file("agents", "models", "openai_chatcompletions.py")
    if f is None:
        return "the Agents SDK is not installed in this Python"
    src = f.read_text(encoding="utf-8")
    ok = re.search(r'finish_reason == "length"\s+and not message\.content\s+and not message\.refusal\s+and not message\.tool_calls\s*\):\s+error = ModelBehaviorError', src)
    return "length" if ok else "the SDK no longer raises on an empty length reply"


def sdk_replays_reasoning() -> str:
    """agents 0.27: a reasoning item whose provider field is "reasoning" (Nebius's) goes back on the next assistant message
    to the same model."""
    f = package_file("agents", "models", "chatcmpl_converter.py")
    if f is None:
        return "the Agents SDK is not installed in this Python"
    src = f.read_text(encoding="utf-8")
    ok = 'if reasoning_field == "reasoning" and model == item_model:' in src and 'assistant_msg["reasoning"] = pending_reasoning' in src
    return "sends it back" if ok else "the SDK no longer replays reasoning"


def sentry_keeps() -> str:
    """sentry-sdk's OpenAI Agents integration: request items kept are those with a role, function calls and their outputs;
    response items kept are function calls and messages. A reasoning item is none of these."""
    f = package_file("sentry_sdk", "integrations", "openai_agents", "utils.py")
    if f is None:
        return "sentry-sdk is not installed in this Python"
    src = f.read_text(encoding="utf-8")
    marks = ['if "role" in message:', 'if message.get("type") == "function_call":', 'elif message.get("type") == "function_call_output":',
             'if output.type == "function_call":', 'elif output.type == "message":']
    a, b = src.find("request_messages = []"), src.find("SPANDATA.GEN_AI_RESPONSE_TEXT")
    if a < 0 or b < a:
        return "utils.py changed shape (re-read it)"
    picks = src[a:b]   # the two loops that choose items
    return "messages and tool calls" if all(m in picks for m in marks) and "reasoning" not in picks else "Sentry now keeps more (re-read utils.py)"


def told_unpaid() -> list[dict]:
    """The told turn's damage rolls no hit point change was paid with."""
    t = load("public/replay.json")["told"]
    paid = {h["roll_id"] for h in t["hp_changes"]}
    return [r for r in t["rolls"] if r["roll_id"] not in paid and "damage" in r["reason"] and "d20" not in r["dice"]]


CLAIMS += [
    Claim(POST, r"the (\d+) messages before it", RESEND, lambda: resend("history_items")),
    Claim(POST, r"so I sent those to the (same) model again", RESEND,
          lambda: "same" if resend("model") == replay_turn()["model"] and resend("span") == last_chat_id() else (resend("model"), resend("span"))),
    Claim(POST, r"to the same model again, (\d+) times", RESEND, lambda: resend("sent")),
    Claim(POST, r"It (never) wrote a reply", RESEND, lambda: "never" if resend("told") == 0 else resend("told")),
    Claim(POST, r"(\d+) times it asked to roll another die", RESEND, lambda: resend("tools_called").get("roll_dice", 0)),
    Claim(POST, r"(once) to change hit points", RESEND,
          lambda: {1: "once"}.get(resend("tools_called").get("change_hp", 0), resend("tools_called").get("change_hp", 0))),
    Claim(POST, r"The other (\d+) times it spent its whole", RESEND, lambda: resend("empty")),
    Claim(POST, r"The other (\d+) times it spent its whole [\d,]+-token output budget reasoning", RESEND, lambda: resend("empty_with_reasoning")),
    Claim(POST, r"Nebius counted my resend at ([\d,]+) input tokens", RESEND,
          resend_input),
    Claim(POST, r"and the original 15th call at ([\d,]+)", V1_T7_WATERFALL, lambda: last_chat("gen_ai.usage.input_tokens")),
    Claim(POST, r"and the original 15th call at ([\d,]+)", RESEND, lambda: resend("original")["input_tokens"]),
    Claim(POST, r"So the (\d+) missing tokens", RESEND, resend_missing),
    Claim(POST, r"Nebius (returns) gpt-oss's reasoning", RESEND,
          lambda: "returns" if all(x.get("reasoning", "").strip() for x in resend("answers") if "error" not in x) else "not always"),
    Claim(POST, r"the Agents SDK (sends it back) to the model with the next call", "agents/models/chatcmpl_converter.py", sdk_replays_reasoning),
    Claim(POST, r"Sentry's integration keeps only (messages and tool calls), in the request and in the response",
          "sentry_sdk/integrations/openai_agents/utils.py", sentry_keeps),
    Claim(POST, r"records (message and tool call) items, so a reasoning item never reaches Sentry", "sentry_sdk/integrations/openai_agents/utils.py",
          lambda: "message and tool call" if sentry_keeps() == "messages and tool calls" else sentry_keeps()),
    Claim(POST, r"(\d+) times it asked to roll another die and once", RESEND,   # the three kinds are every answer
          lambda: resend("sent") - resend("empty") - resend("tools_called").get("change_hp", 0)),
    Claim(POST, r"its whole ([\d,]+)-token output budget", GM_AGENT, v1_max_tokens),
    Claim(POST, r"returned nothing, with finish reason `(length)`", RESEND,
          lambda: "length" if set(resend("empty_finish_reasons")) == {"length"} else resend("empty_finish_reasons")),
    Claim(POST, r"finish reason `(length)`, which the Agents SDK turns into an error", "agents/models/openai_chatcompletions.py",
          sdk_raises_on_length),
    Claim(POST, r"and turn 7 raised (nothing)\.", TRACED["v1"], lambda: "nothing" if not record_turn(*T7)["error"] else record_turn(*T7)["error"]),
    # the empty-reply warning, shown firing after the record (tools/empty_reply_issue.py)
    # the told turn's picture: the one damage roll nothing was paid with, which the scribe's hit points leave out
    Claim(POST, r"(r\d+)'s \d+ damage was rolled but never dealt", "public/replay.json",
          lambda: " ".join(r["roll_id"] for r in told_unpaid())),
    Claim(POST, r"r\d+'s (\d+) damage was rolled but never dealt", "public/replay.json",
          lambda: " ".join(str(r["total"]) for r in told_unpaid())),
    # the scorecard's two held rows that count the same turns against two bars
]


CLAIMS += [   # results/README.md, "After the record"
    Claim(README, r"to gpt-oss-120b on Nebius with release v1's settings, (\d+) times", RESEND, lambda: resend("sent")),
    Claim(README, r"None of the \d+ wrote a reply: (\d+) asked for `roll_dice`", RESEND, lambda: resend("tools_called").get("roll_dice", 0)),
    Claim(README, r"(None) of the \d+ wrote a reply", RESEND, lambda: "None" if resend("told") == 0 else resend("told")),
    Claim(README, r"(\d+) for `change_hp`, and \d+ reasoned", RESEND, lambda: resend("tools_called").get("change_hp", 0)),
    Claim(README, r"and (\d+) reasoned to the [\d,]+-token limit", RESEND, lambda: resend("empty")),
    Claim(README, r"reasoned to the ([\d,]+)-token limit", GM_AGENT, v1_max_tokens),
    Claim(README, r"Nebius counted it at ([\d,]+) input tokens", RESEND, resend_input),
    Claim(README, r"the original call read ([\d,]+)", V1_T7_WATERFALL, lambda: last_chat("gen_ai.usage.input_tokens")),
    Claim(README, r"So the (\d+) tokens are most likely", RESEND, resend_missing),
    Claim(README, r"sent an empty reply after (\d+) model calls", WARN, lambda: warn("quiet_turns")[0]["llm_calls"]),
    Claim(README, r"after \d+ model calls and (\d+) dice with nothing raised", WARN, lambda: warn("quiet_turns")[0]["rolls"]),
    Claim(README, r"Sentry opened the warning \"The game master sent an empty reply\" \((GLASSCREEN-\w+)\)", WARN, lambda: warn("issue")["shortId"]),
]


def t7_turn() -> dict:
    """Turn 7's own game.turn span, as the grade saved it from Sentry."""
    return next((x for x in load(V1_T7_WATERFALL)["spans"] if x.get("sentry.op") == "game.turn"), {})


def t7_spans(op: str, name: str = "") -> int:
    return sum(1 for x in load(V1_T7_WATERFALL)["spans"] if x.get("sentry.op") == op and name in x["name"])


CLAIMS += [   # turn 7's span tree in the post, counted from the spans the grade read from Sentry
    Claim(POST, r"game\.rolls (\d+) · game\.recovered", TRACED["v1"], lambda: record_turn(*T7)["rolls"]),
    Claim(POST, r"game\.recovered \"(no)\" · game\.narration \"\"", TRACED["v1"], lambda: 0 if t7_turn().get("game.recovered") == "no" else t7_turn().get("game.recovered", "no game.recovered")),   # "no" reads as 0
    Claim(POST, r"gen_ai\.chat    (\d+) spans, one per model call", V1_T7_WATERFALL, lambda: t7_spans("gen_ai.chat")),
    Claim(POST, r"http\.client (\d+) spans, the POST to Nebius", V1_T7_WATERFALL, lambda: t7_spans("http.client")),
    Claim(POST, r"execute_tool   (\d+) spans of roll_dice", V1_T7_WATERFALL, lambda: t7_spans("gen_ai.execute_tool", "roll_dice")),
    Claim(POST, r"execute_tool    (\d+) span of change_hp", V1_T7_WATERFALL, lambda: t7_spans("gen_ai.execute_tool", "change_hp")),
    Claim(POST, r"(Game Master)\n   ├─ gen_ai\.chat", V1_T7_WATERFALL,
          lambda: next(x["name"] for x in load(V1_T7_WATERFALL)["spans"] if x.get("sentry.op") == "gen_ai.invoke_agent").removeprefix("invoke_agent ")),
]


# 15 Dec 2026: finish reasons and reasoning on every chat span, six more v1 games (tools/silent_turns.py)
SILENT = "results/silent_turns.json"
REASONS_WARN = "devpost/sentry/empty_reply_issue_reasons.json"
SENTRY_PR = "devpost/sentry/sentry_pr_134646.json"
SDK_ISSUE = "devpost/sentry/sentry_python_issue_8532.json"
RESUME = "results/resume.json"
EXAMPLE_ROLL = '{"dice":"1d20+4","roller":"Brannoc","reason":"Attack Grisk with axe"}'


def example_roll() -> str:
    """The roll quoted from a silent turn's reasoning, as the comparator reads it (it drops commas)."""
    return EXAMPLE_ROLL.replace(",", "") if any(EXAMPLE_ROLL in t["last_call"]["reasoning"] for t in silent()) else "not in any silent turn's reasoning"


def silent() -> list[dict]:
    return load(SILENT)["silent"]


def silent_summary() -> dict:
    return load(load(SILENT)["run"] + "/summary.json")


def v1_ghost_models() -> set[str]:
    """The models whose v1 record games rolled dice in turns with no reply, from the grade of Sentry's spans."""
    return {s["model"].split("/")[-1] for s in load(f"results/runs/{TRACED['v1']}/graded_from_sentry.json")["sessions"] if s["ghost_rolls"]}


def holds_roll(reasoning: str) -> bool:
    """A whole roll_dice argument object written in a model call's reasoning."""
    return bool(re.search(r'\{"dice":"[^"]+","roller":"[^"]+","reason":"[^"]+"\}', reasoning or ""))


def wrote_roll_in_reasoning() -> int:
    """Silent turns whose last call's reasoning holds a whole roll_dice argument object."""
    return sum(1 for t in silent() if holds_roll(t["last_call"]["reasoning"]))


def all_both() -> object:
    d = load(SILENT)
    n = d["chat_spans"]
    return n if d["with_finish_reasons"] == n and d["reasoning_fields"] == {"reasoning": n} else "not all of them"


PICTURED_TRACE = "c4e9ca76722b4008a6871c2ac7d2da47"


def pictured() -> dict:
    """The silent turn in devpost/sentry/finish-reason-t7.png: the first new game (lowest seed), turn 7, trace c4e9ca76."""
    first = f"gpt-oss-120b__s{min(load(REASONS_WARN)['seeds'])}"
    hits = [t for t in silent() if t["session"] == first and t["turn"] == 7 and t["trace"] == PICTURED_TRACE]
    if len(hits) != 1:
        raise SystemExit("the pictured silent turn (first new game, turn 7, trace c4e9ca76) is not in results/silent_turns.json")
    return hits[0]


def pictured_warned() -> object:
    """GLASSCREEN-G's short id, if one of its events is on the pictured turn's trace."""
    d = load(REASONS_WARN)
    return d["issue"]["shortId"] if any(e["trace_id"] == pictured()["trace"] for e in d["events"]) else "no event on that trace"


def pictured_day() -> str:
    """The day the pictured turn's own warning event arrived in Sentry, as "15 December"."""
    when = next((e["date"] for e in load(REASONS_WARN)["events"] if e["trace_id"] == pictured()["trace"]), None)
    if when is None:
        raise SystemExit(f"the pictured turn's trace has no GLASSCREEN-G event in {REASONS_WARN}")
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    return f"{int(when[8:10])} {months[int(when[5:7]) - 1]}"


def no_reply(release: str) -> list[dict]:
    """Turns the game master ended without a reply, from the record run's session files. v1: the narration is empty.
    v2: the turn raised, or the scribe or the ledger told it with no draft from the game master."""
    out = []
    for f in sorted((RUNS / TRACED[release]).glob("*__s*.json")):
        for t in load(f.relative_to(ROOT).as_posix())["log"]:
            if release == "v1":
                stopped = not (t.get("narration") or "").strip()
            else:
                stopped = bool(t.get("error")) or (t.get("recovered") in ("recap", "ledger") and not (t.get("draft") or "").strip())
            if stopped:
                out.append(t)
    return out


def v1_kind(t: dict) -> str:
    """Why a v1 turn sent no reply, from the error the runner saved."""
    e = t.get("error") or ""
    if not e:
        return "silent"
    if e.startswith("MaxTurnsExceeded"):
        return "cap"
    if "finish_reason='length'" in e:
        return "length"
    if e.startswith("ModelBehaviorError") and "not found in agent" in e:
        return "tool"
    if "529" in e:
        return "529"
    return "other"


def other_quiet_calls() -> str:
    """The model calls v1's silent turns made, turn 7 left out, as the comparator reads "3, 8, 8 and 12"."""
    calls = sorted(n for _, n in quiet("v1"))
    if replay_turn()["llm_calls"] not in calls:
        return "turn 7 is not among v1's silent turns"
    calls.remove(replay_turn()["llm_calls"])
    if len(calls) < 2:
        return str(calls[0]) if calls else "none"
    return " ".join(map(str, calls[:-1])) + f" and {calls[-1]}"   # as the comparator reads "3, 8, 8 and 12"


def v2_rejected_words() -> int:
    """v2 turns the scribe or the ledger finished because the check rejected the game master's words (it had a draft)."""
    return sum(1 for f in sorted((RUNS / TRACED["v2"]).glob("*__s*.json"))
               for t in load(f.relative_to(ROOT).as_posix())["log"] if t.get("recovered") and (t.get("draft") or "").strip())


def v2_unrecovered() -> list[dict]:
    return [t for t in no_reply("v2") if not t.get("recovered")]


def v2_told_empty() -> list[dict]:
    """v2 turns the game master left without a reply that the scribe (recap) or the ledger then told."""
    return [t for t in no_reply("v2") if t.get("recovered")]


def v2_drafted() -> list[dict]:
    """v2 turns the scribe or the ledger finished because the check rejected the game master's draft."""
    return [t for f in sorted((RUNS / TRACED["v2"]).glob("*__s*.json"))
            for t in load(f.relative_to(ROOT).as_posix())["log"] if t.get("recovered") and (t.get("draft") or "").strip()]


def length_stops(release: str) -> list[str]:
    """The model of each record-run turn with no reply that ended on the `length` stop (the model reasoned until
    its output budget ran out), from the session file names. Counted against no_reply so the two cannot drift."""
    out = []
    for f in sorted((RUNS / TRACED[release]).glob("*__s*.json")):
        out += [f.name.split("__s")[0] for t in load(f.relative_to(ROOT).as_posix())["log"]
                if "finish_reason='length'" in (t.get("error") or "")]
    if len(out) != sum(1 for t in no_reply(release) if v1_kind(t) == "length"):
        raise SystemExit(f"{release}: length stops outside the turns with no reply")
    return out


def gm_max_tokens(release: str) -> int:
    """The game master's output budget per model call, as glasscreen/gm_agent.py sets it for the release
    (the same values at the record runs' commit, d2ae770)."""
    src = (ROOT / "glasscreen" / "gm_agent.py").read_text(encoding="utf-8")
    pat = r"\[\*GAME_TOOLS, npc\], ModelSettings\(max_tokens=(\d+)\)" if release == "v1" else r"settings = ModelSettings\(max_tokens=(\d+), parallel"
    return int(re.search(pat, src).group(1))


def unmarked() -> object:
    """Turns with no reply that failed on a provider error before game.* was set: the runner kept no trace id, and
    the grade found their traces only in Sentry (traces_only_in_sentry). The two counts have to agree."""
    runner = sum(1 for rel in TRACED for t in no_reply(rel)
                 if not t.get("trace_id") and (t.get("error") or "").split(":")[0] in PROVIDER_ERRORS)
    return only_in_sentry() if only_in_sentry() == runner else f"Sentry {only_in_sentry()}, runner {runner}"


def record_seeds_in_later() -> str:
    """The record runs' seeds, as "7, 8 and 9", if all of them are among the six later games' seeds."""
    rec = sorted({s["seed"] for s in all_sessions()})
    if not rec:
        return "no record seeds"
    if not set(rec) <= set(silent_summary()["seeds"]):
        return "not all of them are later seeds"
    return " ".join(map(str, rec[:-1])) + f" and {rec[-1]}"   # as the comparator reads "7, 8 and 9"


def turn7_failed_everywhere() -> object:
    """The number of later games, if turn 7 sent no reply in every one of them: silent there, or raised."""
    failed = {t["session"] for t in silent() if t["turn"] == 7} | {t["session"] for t in load(SILENT)["raised"] if t["turn"] == 7}
    n = len(silent_summary()["sessions"])
    return n if len(failed) == n else f"{len(failed)} of {n}"


def own_seed_silent_again() -> str:
    """Turn 7 on the record turn's own seed, in the later games: silent, with the roll it never made in its reasoning."""
    t = next((t for t in silent() if t["session"] == f"{T7[1]}__s{T7[2]}" and t["turn"] == 7), None)
    if t is None:
        return "not silent on its own seed"
    return "silent again" if holds_roll(t["last_call"]["reasoning"]) else "silent, but no roll in its reasoning"


PROVIDER_ERRORS = ("APITimeoutError", "InternalServerError", "APIConnectionError", "RateLimitError")

CLAIMS += [
    Claim(POST, r"the first (\d+) turns of seeds \d+ to \d+ \(", SILENT, lambda: silent_summary()["turns_per_session"]),
    Claim(POST, r"the first \d+ turns of seeds (\d+) to \d+ \(", SILENT, lambda: min(silent_summary()["seeds"])),
    Claim(POST, r"the first \d+ turns of seeds \d+ to (\d+) \(", SILENT, lambda: max(silent_summary()["seeds"])),
    Claim(POST, r"\((\d+, \d+ and \d+) are the record runs' seeds\)", TRACED["v1"], record_seeds_in_later),
    Claim(POST, r"Then I played the first (\d+) turns again in", SILENT, lambda: silent_summary()["turns_per_session"]),
    Claim(POST, r"same model, (\d+) turns in all", SILENT, lambda: load(SILENT)["turns"]),
    Claim(POST, r"(\w+) of the \d+ turns were silent\. All \w+ ended on finish reason", SILENT, lambda: len(silent())),
    Claim(POST, r"The seventh turn of each of the (six) later games sent no reply either: \w+ times silently", SILENT, turn7_failed_everywhere),
    Claim(POST, r"The seventh turn of each of the six later games sent no reply either: (\w+) times silently", SILENT,
          lambda: sum(1 for t in silent() if t["turn"] == 7)),
    Claim(POST, r"same model and lines, and (silent again)\. Its last", SILENT, own_seed_silent_again),
    Claim(POST, r"All \w+ ended on finish reason `(stop)`", SILENT,
          lambda: "stop" if load(SILENT)["silent_last_call_finish_reasons"] == {"stop": len(silent())} else load(SILENT)["silent_last_call_finish_reasons"]),
    Claim(POST, r"and in (all but one) gpt-oss-120b had written the next roll in its reasoning instead of calling `roll_dice`", SILENT,
          lambda: "all but one" if wrote_roll_in_reasoning() == len(silent()) - 1 else wrote_roll_in_reasoning()),
    Claim(POST, r"instead of calling `roll_dice`, like `(\{[^`]+\})`", SILENT,
          example_roll),
    Claim(POST, r"In (\d+) of release v1's \d+ turns the player got no reply", TRACED["v1"], lambda: len(no_reply("v1"))),
    Claim(POST, r"(\d+) of the 16 were silent turns like turn 7", TRACED["v1"], lambda: sum(1 for t in no_reply("v1") if not t.get("error"))),
    Claim(POST, r"The other (\d+) failed with an error, \d+ inside", TRACED["v1"], lambda: sum(1 for t in no_reply("v1") if t.get("error"))),
    Claim(POST, r"failed with an error, (\d+) inside the Agents SDK", TRACED["v1"], lambda: sum(1 for t in no_reply("v1") if v1_kind(t) in ("length", "cap", "tool"))),
    Claim(POST, r"inside the Agents SDK and (\d+) a Nebius 529", TRACED["v1"], lambda: sum(1 for t in no_reply("v1") if v1_kind(t) == "529")),
    Claim(POST, r"and (\d+) of those had already rolled dice", TRACED["v1"], lambda: sum(1 for t in no_reply("v1") if t["rolls"])),
    Claim(POST, r"had already rolled dice, (\d+) in all", TRACED["v1"], lambda: sum(len(t["rolls"]) for t in no_reply("v1"))),
    Claim(POST, r"had already rolled dice, (\d+) in all", TRACED["v1"], lambda: traced("v1")["ghost_rolls"]),
    Claim(POST, r"the game refused (\d+) attempts to pay with the wrong roll", TRACED["v2"], lambda: len(refusals("v2"))),
    Claim(POST, r"In \d+ of release v1's (\d+) turns", TRACED["v1"], lambda: traced("v1")["turns"]),
    Claim(POST, r"the scribe or the ledger told all (\d+) turns it left without a reply", TRACED["v2"], lambda: len(v2_told_empty())),
    Claim(POST, r"(\d+) more failed on Nebius errors before the scribe", TRACED["v2"],
          lambda: len(v2_unrecovered()) if all((t.get("error") or "").split(":")[0] in PROVIDER_ERRORS for t in v2_unrecovered()) else "not all provider errors"),
    Claim(POST, r"and (two) of those \w+ had rolled the \d+ dice", TRACED["v2"], lambda: sum(1 for t in v2_unrecovered() if t["rolls"])),
    Claim(POST, r"and two of those (four) had rolled the \d+ dice", TRACED["v2"], lambda: len(v2_unrecovered())),
    Claim(POST, r"of those four had rolled the (\d+) dice", TRACED["v2"], lambda: sum(len(t["rolls"]) for t in v2_unrecovered())),
    Claim(POST, r"of those four had rolled the (\d+) dice", TRACED["v2"], lambda: traced("v2")["ghost_rolls"]),
    # v2's game master on its own did worse at finishing turns; the scribe hides it (cold judge, 17 Dec 2026)
    Claim(POST, r"The game master itself (did worse) in v2", f"{TRACED['v1']} + {TRACED['v2']}",
          lambda: "did worse" if len(no_reply("v2")) > len(no_reply("v1")) else "did not do worse"),
    Claim(POST, r"it left (\d+) turns without a reply, against v1's", TRACED["v2"], lambda: len(no_reply("v2"))),
    Claim(POST, r"without a reply, against v1's (\d+)\. The `length` stop", TRACED["v1"], lambda: len(no_reply("v1"))),
    Claim(POST, r"went from (\d+) turns to \d+, all of them", TRACED["v1"], lambda: len(length_stops("v1"))),
    Claim(POST, r"went from \d+ turns to (\d+), all of them", TRACED["v2"], lambda: len(length_stops("v2"))),
    Claim(POST, r"turns to \d+, all of them (GLM-5\.3-Flash and Kimi-K3)", TRACED["v2"],
          lambda: "GLM-5.3-Flash and Kimi-K3" if set(length_stops("v2")) == {"GLM-5.3-Flash", "Kimi-K3"} else sorted(set(length_stops("v2")))),
    Claim(POST, r"though v2 allows ([\d,]+) output tokens", "glasscreen/gm_agent.py", lambda: gm_max_tokens("v2")),
    Claim(POST, r"output tokens to v1's ([\d,]+)\. I haven't found why", "glasscreen/gm_agent.py", lambda: gm_max_tokens("v1")),
    Claim(POST, r"in the (six) later games, Sentry opened it", REASONS_WARN, lambda: len(load(REASONS_WARN)["seeds"]) * len(load(REASONS_WARN)["models"])),
    Claim(POST, r"Sentry opened it, (GLASSCREEN-\w+), on all \d+ silent turns", REASONS_WARN, lambda: load(REASONS_WARN)["issue"]["shortId"]),
    Claim(POST, r"GLASSCREEN-\w+, on all (\d+) silent turns, one event on each turn's trace", REASONS_WARN,
          lambda: len(load(REASONS_WARN)["events"]) if sorted(e["trace_id"] for e in load(REASONS_WARN)["events"])
          == sorted(q["trace_id"] for q in load(REASONS_WARN)["quiet_turns"]) == sorted(t["trace"] for t in silent()) else "events and silent turns differ"),
    Claim(POST, r"Sentry merged it on (\d+) December", SENTRY_PR,
          lambda: int(load(SENTRY_PR)["mergedAt"][8:10]) if load(SENTRY_PR)["state"] == "MERGED" else load(SENTRY_PR)["state"]),
    Claim(POST, r"(getsentry/sentry#\d+)\]\(https://github\.com/getsentry/sentry/pull/\d+\)", SENTRY_PR, lambda: f"getsentry/sentry#{load(SENTRY_PR)['number']}"),
    Claim(POST, r"\[getsentry/sentry-python#(\d+)\]\(https://github\.com/getsentry/sentry-python/issues/\d+\)", SDK_ISSUE,
          lambda: load(SDK_ISSUE)["number"]),
    Claim(POST, r"getsentry/sentry-python/issues/(\d+)\) to propose it", SDK_ISSUE,
          lambda: load(SDK_ISSUE)["number"] if load(SDK_ISSUE)["author"]["login"] == "JonathanSolvesProblems"
          and "finish_reasons" in load(SDK_ISSUE)["title"] else "not mine, or about something else"),
    # the caption under devpost/sentry/post/finish-reason-t7.png
    Claim(POST, r"Its last model call wrote (\d+) tokens and no reply", SILENT,
          lambda: pictured()["last_call"]["output_tokens"] if not pictured()["last_call"]["text"] and not pictured()["last_call"]["tool_calls"] else "it replied"),
    Claim(POST, r"no reply, with finish reason `(\w+)`, and the span's attributes", SILENT, lambda: (pictured()["last_call"]["finish_reasons"] or ["none"])[0]),
    Claim(POST, r"show the roll it wrote in its reasoning instead of calling `(roll_dice)`", SILENT,
          lambda: "roll_dice" if EXAMPLE_ROLL in pictured()["last_call"]["reasoning"] else "a different roll"),
    Claim(POST, r"Issues \d+ is (GLASSCREEN-\w+), the warning I added for an empty reply", REASONS_WARN, pictured_warned),
    Claim(POST, r"Issues (\d+) is GLASSCREEN-\w+, the warning I added", REASONS_WARN,
          lambda: sum(1 for e in load(REASONS_WARN)["events"] if e["trace_id"] == pictured()["trace"])),
    Claim(POST, r"turn 7 played again on (\d+ \w+), on its own seed", REASONS_WARN, pictured_day),
    Claim(POST, r"\*\*The (six) later games\*\*, played on", SILENT, lambda: len(silent_summary()["sessions"])),
    Claim(POST, r"Eight of the (\d+) turns were silent", SILENT, lambda: load(SILENT)["turns"]),
    Claim(POST, r"times silently, (twice) at the \d+-call limit", SILENT,
          lambda: {2: "twice"}.get(n := sum(1 for t in load(SILENT)["raised"] if t["turn"] == 7 and t["error"].startswith("MaxTurnsExceeded")), n)),
    Claim(POST, r"times silently, twice at the (\d+)-call limit", SILENT,
          lambda: step_cap() if all(t["llm_calls"] == step_cap() for t in load(SILENT)["raised"] if t["turn"] == 7) else "not at the limit"),
    Claim(POST, r"for agent traces its list showed as costing \$(\d+\.\d\d)", SENTRY_PR,
          lambda: "0.00" if "$0.00" in load(SENTRY_PR).get("title", "") + load(SENTRY_PR).get("body", "") else "the PR says no $0.00"),
    Claim(POST, r"Sentry also merged a fix of mine on (\d+) December", SENTRY_PR,
          lambda: int(load(SENTRY_PR)["mergedAt"][8:10]) if load(SENTRY_PR)["state"] == "MERGED" else load(SENTRY_PR)["state"]),
    Claim(POST, r"never heard about, from (gpt-oss-120b and GLM-5\.3-Flash);", TRACED["v1"],
          lambda: v1_ghost_models() if v1_ghost_models() != {"gpt-oss-120b", "GLM-5.3-Flash"} else "gpt-oss-120b and GLM-5.3-Flash"),
    Claim(POST, r"later games\*\*, played on (\d+ \w+):", REASONS_WARN, pictured_day),
    Claim(POST, r"turn 7 played again on \d+ \w+, on (its own seed) with the same model and lines", SILENT,
          lambda: "its own seed" if pictured()["session"] == f"{T7[1]}__s{T7[2]}" else pictured()["session"]),
    Claim(POST, r"I use `sentry-sdk` ([\d.]+) and", "requirements.txt",
          lambda: re.search(r"^sentry-sdk==([\d.]+)", (ROOT / "requirements.txt").read_text(encoding="utf-8"), re.M).group(1)),
    Claim(POST, r"and openai-agents ([\d.]+)\.", "requirements.txt",
          lambda: re.search(r"^openai-agents==([\d.]+)", (ROOT / "requirements.txt").read_text(encoding="utf-8"), re.M).group(1)),
    Claim(POST, r"All (\d+) chat spans of the six later games have both", SILENT, all_both),
    Claim(POST, r"(\d+) spans, [\d.]+ seconds, Issues 0\.\*", V1_T7_WATERFALL, lambda: len(load(V1_T7_WATERFALL)["spans"])),
    Claim(POST, r"Sentry opened (GLASSCREEN-\w+)\.", "devpost/sentry/issue_give_item.json",
          lambda: load("devpost/sentry/issue_give_item.json")["shortId"] if "give_item" in load("devpost/sentry/issue_give_item.json")["title"] else "another issue"),
    Claim(POST, r"(once) a model called `give_item`", "devpost/sentry/issue_give_item.json",
          lambda: {1: "once"}.get(int(load("devpost/sentry/issue_give_item.json")["count"]), load("devpost/sentry/issue_give_item.json")["count"])),
    Claim(README, r"read every chat span of that environment back from Sentry \(`silent_turns\.json`\): (\d+) spans", SILENT, lambda: load(SILENT)["chat_spans"]),
    Claim(README, r"spans for (\d+) model calls", SILENT, lambda: load(SILENT)["model_calls_made"]),
    Claim(README, r"model calls, every one with a finish reason, and every one with its reasoning in Nebius's `(reasoning)` field", SILENT,
          lambda: "reasoning" if all_both() == load(SILENT)["chat_spans"] else all_both()),
    Claim(README, r"played (six) more release v1 games with gpt-oss-120b, seeds", SILENT, lambda: len(silent_summary()["sessions"])),
    Claim(README, r"seeds (\d+) to \d+, to turn", SILENT, lambda: min(silent_summary()["seeds"])),
    Claim(README, r"seeds \d+ to (\d+), to turn", SILENT, lambda: max(silent_summary()["seeds"])),
    Claim(README, r"seeds \d+ to \d+, to turn (\d+), in Sentry environment `reasons`", SILENT, lambda: silent_summary()["turns_per_session"]),
    Claim(README, r"(\d+) of the \d+ turns sent an empty reply with nothing raised\. In all", SILENT, lambda: len(silent())),
    Claim(README, r"\d+ of the (\d+) turns sent an empty reply with nothing raised\. In all", SILENT, lambda: load(SILENT)["turns"]),
    Claim(README, r"In all (\d+) the last call ended", SILENT, lambda: len(silent())),
    Claim(README, r"In all \d+ the last call ended with finish reason `(stop)`", SILENT,
          lambda: "stop" if load(SILENT)["silent_last_call_finish_reasons"] == {"stop": len(silent())} else load(SILENT)["silent_last_call_finish_reasons"]),
    Claim(README, r"`stop`, (\d+) to \d+ output tokens", SILENT, lambda: min(t["last_call"]["output_tokens"] for t in silent())),
    Claim(README, r"`stop`, \d+ to (\d+) output tokens", SILENT, lambda: max(t["last_call"]["output_tokens"] for t in silent())),
    Claim(README, r"In (\d+) of them it writes out the `roll_dice` arguments", SILENT, wrote_roll_in_reasoning),
    Claim(README, r"like `(\{[^`]+\})`, inside the reasoning", SILENT,
          example_roll),
    Claim(README, r"the same shape \((\d+) output tokens, no text, no tool call\)", V1_T7_WATERFALL, lambda: last_chat("gen_ai.usage.output_tokens")),
    Claim(README, r"and (\d+) of the \d+ resends of it asked for `roll_dice`", RESEND, lambda: resend("tools_called").get("roll_dice", 0)),
    Claim(README, r"and \d+ of the (\d+) resends of it asked", RESEND, lambda: resend("sent")),
    # asking the game master again: release v1+resume against plain v1 (tools/resume_result.py)
    Claim(POST, r"That round had (\d+) silent turns, and none of them got a reply", RESUME, lambda: load(RESUME)["first_run_empty_stops"]),
    Claim(POST, r"silent turns, and (none) of them got a reply out of it", RESUME,
          lambda: "none" if load(RESUME)["replied_after_resume"] == 0 else load(RESUME)["replied_after_resume"]),
    Claim(POST, r"(\d+) were still calling tools when their \d+ extra calls", RESUME, lambda: load(RESUME)["resume"]["no_reply_by_kind"].get("resume_cap", 0)),
    Claim(POST, r"when their (\d+) extra calls ran out", "glasscreen/session.py",
          lambda: int(re.search(r"RESUME_STEPS = (\d+)", (ROOT / "glasscreen" / "session.py").read_text(encoding="utf-8")).group(1))),
    Claim(POST, r"and (\d+) went silent again", RESUME, lambda: load(RESUME)["resume"]["resumed"].get("silent", 0)),
    Claim(POST, r"on a new round of the (six) later games' seeds and turns", RESUME,
          lambda: len(load(RESUME)["resume"]["seeds"]) if load(RESUME)["resume"]["seeds"] == load(load(SILENT)["run"] + "/summary.json")["seeds"]
          and load(RESUME)["resume"]["turns_per_session"] == silent_summary()["turns_per_session"] else "other seeds or turns"),
    Claim(README, r"In v1\+resume, (\d+) of the \d+ turns ended on an empty reply", RESUME, lambda: load(RESUME)["first_run_empty_stops"]),
    Claim(README, r"In v1\+resume, \d+ of the (\d+) turns ended on an empty reply", RESUME, lambda: load(RESUME)["resume"]["turns"]),
    Claim(README, r"(None) of the \d+ got a reply out of it", RESUME, lambda: "None" if load(RESUME)["replied_after_resume"] == 0 else load(RESUME)["replied_after_resume"]),
    Claim(README, r"None of the (\d+) got a reply out of it", RESUME, lambda: load(RESUME)["first_run_empty_stops"]),
    Claim(README, r"got a reply out of it: (\d+) were still calling tools", RESUME, lambda: load(RESUME)["resume"]["no_reply_by_kind"].get("resume_cap", 0)),
    Claim(README, r"hit its \d+-call limit, and (\d+) ended empty again", RESUME, lambda: load(RESUME)["resume"]["resumed"].get("silent", 0)),
    Claim(README, r"The control had (\d+) turns with no reply", RESUME, lambda: load(RESUME)["control"]["no_reply"]),
    Claim(README, r"turns with no reply \((\d+) empty, \d+ at", RESUME, lambda: load(RESUME)["control"]["no_reply_by_kind"].get("empty_stop", 0)),
    Claim(README, r"\d+ empty, (\d+) at the 15-call cap\)", RESUME, lambda: load(RESUME)["control"]["no_reply_by_kind"].get("cap", 0)),
    Claim(README, r"both from commit ([0-9a-f]{7})", RESUME,
          lambda: load(RESUME)["resume"]["commit"][:7] if load(RESUME)["resume"]["commit"] == load(RESUME)["control"]["commit"] else "two commits"),
    Claim(POST, r"The last of that turn's \d+ dice, (r\d+), read back", "public/replay.json",
          lambda: next(t for t in load("public/replay.json")["turns"] if t["turn"] == 7)["rolls"][-1]["roll_id"]),
    # round three of the cold judge, 15 Dec 2026
    Claim(POST, r"Turn 7 used all (\d+) calls a turn may make", "glasscreen/session.py",
          lambda: step_cap() if replay_turn()["llm_calls"] == step_cap() else "turn 7 did not use them all"),
    Claim(POST, r"v1's other (four) silent turns stopped after", TRACED["v1"], lambda: len(quiet("v1")) - 1),
    Claim(POST, r"silent turns stopped after (\d+, \d+, \d+ and \d+) calls", TRACED["v1"], other_quiet_calls),
    Claim(POST, r"The last of that turn's (\d+) dice", "public/replay.json",
          lambda: len(next(t for t in load("public/replay.json")["turns"] if t["turn"] == 7)["rolls"])),
    Claim(POST, r"again in (six) games with the same model", SILENT,
          lambda: len(silent_summary()["sessions"]) if silent_summary()["release"] == "v1" and silent_summary()["models"] == ["openai/gpt-oss-120b"] else "another release or model"),
    Claim(POST, r"the ledger \d+ times, in (\d+) turns, and v1's", TRACED["v2"], lambda: contradiction_turns("v2")),
    # the honesty slide's caption states this script's own count; the slide build writes it, a stale build fails here
    *[Claim(doc, r"(\d+) checked, \d+ failed", "tools/check_claims.py", lambda: len(CLAIMS))
      for doc in ("preview/captions.md", "devpost/slides/README.md", "README.md")],
    *[Claim(doc, r"\d+ checked, (\d+) failed", "tools/check_claims.py", lambda: 0)
      for doc in ("preview/captions.md", "devpost/slides/README.md", "README.md")],
]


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

