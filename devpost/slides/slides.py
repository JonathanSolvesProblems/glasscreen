"""The gallery slides: every figure read from the results files, one HTML string per slide.

build.py renders these. Nothing here types a number a file can give: the counts come from the
record runs' graded_from_sentry.json (graded from Sentry's spans API), expected_vs_found.json,
transcript_only.json, a waterfall exported from Sentry and the session files, and the honesty
slide runs tools/check_claims.py itself.
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "results" / "runs"
SITE = "glasscreen.jonathansolvesproblems.com"

# which run each slide reads: the pre-registered record runs, played at eval-freeze and traced
RUNS_USED = {
    "v1": "v1/20261210T153831Z",
    "v2": "v2/20261210T154801Z",
}
REFUSAL = ("v2/20261210T154801Z", "Qwen3-30B-A3B-Instruct-2507__s7.json", 17)   # a d20 passed as damage
WATERFALL = "results/runs/v1/20261210T153831Z/waterfall/salt_stair-v1-gpt-oss-120b-s7-20261210T153831Z__t7.json"

WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def load(path: Path | str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def graded(run: str) -> list[dict]:
    """The run's games, graded from Sentry's spans API."""
    return load(f"results/runs/{run}/graded_from_sentry.json")["sessions"]


def session(run: str, name: str) -> dict:
    return load(f"results/runs/{run}/{name}")


def short(model: str) -> str:
    name = model.split("/")[-1]
    return {"DeepSeek-V4.1-Flash-1017": "DeepSeek-V4.1-Flash", "Qwen3-30B-A3B-Instruct-2507": "Qwen3-30B"}.get(name, name)


def count(v) -> int:
    return len(v) if isinstance(v, list) else int(v or 0)


def per_model(run: str, key: str) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for s in graded(run):
        out[short(s["model"])] += count(s.get(key))
    return dict(out)


def pane(name: str) -> str:
    """The name the screen writes on a pane."""
    return re.sub(r"^Tide goblin", "Goblin", str(name))


def word(n: int) -> str:
    return WORDS[n] if 0 <= n < len(WORDS) else f"{n:,}"


def e(s: object) -> str:
    return html.escape(str(s), quote=True)


def rid(s: str) -> str:
    """An identifier a span recorded: the only place mono is used (charter law 6)."""
    return f'<span class="id">{e(s)}</span>'


# ---------------------------------------------------------------- figures, computed at import

V1 = RUNS_USED["v1"]
V2 = RUNS_USED["v2"]
GHOST_V1 = per_model(V1, "ghost_rolls")
GHOST_V2 = per_model(V2, "ghost_rolls")
HP_V1 = per_model(V1, "unbacked_hp")
HP_V2 = per_model(V2, "unbacked_hp")
MODELS = sorted(GHOST_V1, key=lambda m: (-GHOST_V1[m], -HP_V1.get(m, 0), m))
SEEDS = len({s["seed"] for s in graded(V1)})
TURNS_EACH = graded(V1)[0]["turns"]
GHOST_TURNS_V2 = sum(count(s["ghost_turns"]) for s in graded(V2))
CONTRA_V2 = per_model(V2, "contradicts_table")

REPLAY = load("public/replay.json")
REPLAY_TURN = next(t for t in REPLAY["turns"] if not t.get("narration") and t["rolls"])
REPLAY_DICE = len(REPLAY_TURN["rolls"])
# the DEV cover is 1000 px wide: one line, the same number as the post's title
COVER_LINE = f"{REPLAY_DICE} dice rolled. The player was told nothing."
REPLAY_MODEL = short(REPLAY_TURN["model"])
REPLAY_SEED = re.search(r"-s(\d+)-", REPLAY["session"]).group(1)

EXPECTED = load("results/expected_vs_found.json")
OFF = load("results/transcript_only.json")


def _claims() -> dict:
    # the project's own Python: some claims read the installed Agents SDK and sentry-sdk
    venv = ROOT / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    out = subprocess.run([str(venv) if venv.exists() else sys.executable, str(ROOT / "tools" / "check_claims.py"), "--json"],
                         capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if not out.stdout.strip():
        raise SystemExit(f"tools/check_claims.py printed nothing: {out.stderr[-800:]}")
    got = json.loads(out.stdout)
    # the claims that read this build's own count caption are stale until this build rewrites it: leave them out of
    # "failed", but only when the caption was found and its number is what is stale
    own = [r for r in got["results"] if not r["ok"] and r["source"] == "tools/check_claims.py" and r["said"] is not None]
    got["failed"] -= len(own)
    return got


CLAIMS = _claims()


def _refusal() -> dict:
    run, name, turn = REFUSAL
    s = session(run, name)
    t = next(x for x in s["log"] if x["turn"] == turn)
    block = next(b for b in t["gate_blocks"] if b["kind"] == "d20_as_amount")
    asked = next(r for r in t["rolls"] if r["roll_id"] == block["roll_id"])
    paid_ev = next(h for h in t["hp_events"] if h["name"] == block["name"])
    paid = next(r for r in t["rolls"] if r["roll_id"] == paid_ev["roll_id"])
    who = next(c for c in s["creatures"] if c["name"] == block["name"])
    model = short(t["model"])
    return {"run": run, "file": name, "turn": turn, "model": model, "block": block, "asked": asked,
            "paid": paid, "event": paid_ev, "max_hp": who["max_hp"], "trace": t.get("trace_id")}


REF = _refusal()
WF = load(WATERFALL)
# the same turn 7 in release v2 (same model, seed and line), from Sentry; why the scribe was turned down
# is Sentry's check event, carried in public/replay.json from devpost/sentry/checks.json
WATERFALL_V2 = "results/runs/v2/20261210T154801Z/waterfall/salt_stair-v2-gpt-oss-120b-s7-20261210T154801Z__t7.json"
WF2 = load(WATERFALL_V2)
FIX = load("public/replay.json")["fix"]


# ---------------------------------------------------------------- drawing helpers

def bars(values: dict[str, int], order: list[str], vmax: int, red: bool = True) -> str:
    rows = []
    for m in order:
        v = values.get(m, 0)
        w = 0 if not vmax else v / vmax * 100
        bar = f'<i class="bar{" red" if red else ""}" style="width:{w:.2f}%"></i>' if v else '<i class="zero"></i>'
        rows.append(f'<div class="brow"><span class="bname">{e(m)}</span><span class="btrack">{bar}'
                    f'<b class="bval num">{v}</b></span></div>')
    return "".join(rows)


def paired(v1: dict[str, int], v2: dict[str, int], order: list[str], vmax: int, red: bool = True) -> str:
    """Each model's release v1 and v2 counts as two bars on one scale; the count is written at the bar's end."""
    rows = []
    for m in order:
        cells = []
        for rel, values in (("v1", v1), ("v2", v2)):
            v = values.get(m, 0)
            w = v / vmax * 100 if vmax else 0
            bar = f'<i class="bar{" red" if red else ""} {rel}" style="width:{w:.2f}%"></i>' if v else ""
            cells.append(f'<span class="ptrack"><span class="prel">{rel}</span>{bar}<b class="bval num">{v}</b></span>')
        rows.append(f'<div class="prow"><span class="bname">{e(m)}</span><span class="pair">{"".join(cells)}</span></div>')
    return "".join(rows)


def tally(n_total: int, standing: int, taken: int, over: int = 0, cls: str = "") -> str:
    """Hit points as the pane writes them: a stroke each, in fives; a lost one dims, a refused one is red."""
    def group(kinds: list[str]) -> str:
        out = []
        for i in range(0, len(kinds), 5):
            out.append('<span class="five">' + "".join(f'<i class="tk {k}"></i>' for k in kinds[i:i + 5]) + "</span>")
        return "".join(out)
    kinds = [f"lost {cls}"] * taken + [""] * (standing - taken) + ["gone"] * (n_total - standing)   # damage first, then what is left
    html_ = f'<span class="tally">{group(kinds)}</span>'
    if over:
        html_ += f'<span class="tally over">{group([f"lost {cls} beyond"] * over)}</span>'
    return html_


# ---------------------------------------------------------------- the slides

def s_cover() -> dict:
    return {
        "id": "cover",
        "badge": f'Sentry trace {rid(REPLAY_TURN["trace_id"][:8])} · 10 Dec 2026',
        "html": f"""
<div class="cover">
  <h1 class="hero-line">My AI game master rolled {e(word(REPLAY_DICE))} dice and told the player nothing</h1>
  <p class="kicker">A game master’s screen hides the dice. Mine is glass: Sentry’s spans recorded every die, and the table refuses a wound no die paid for.</p>
  <img class="cap cap-screen" src="{{cap:replay_screen}}" alt="">
</div>""",
        "caption": (f"Turn {REPLAY_TURN['turn']} of a recorded game: the game master rolled {word(REPLAY_DICE)} dice, "
                    f"made {word(REPLAY_TURN['llm_calls'])} model calls and sent an empty reply. Each red die is one."),
    }


def s_models() -> dict:
    vmax = max(list(GHOST_V1.values()) + list(GHOST_V2.values()) + list(HP_V1.values()) + list(HP_V2.values()) + [1])
    g1, g2 = sum(GHOST_V1.values()), sum(GHOST_V2.values())
    h1, h2 = sum(HP_V1.values()), sum(HP_V2.values())
    hit = [m for m in MODELS if GHOST_V2.get(m)]
    why = (f'v2’s {g2} came from {word(GHOST_TURNS_V2)} {e(" and ".join(hit))} turns where the provider failed '
           f'after the dice were rolled, so no reply came back.') if g2 else ""
    return {
        "id": "models",
        "badge": f'Graded from Sentry’s spans · {rid(V1)} and {rid(V2)}',
        "html": f"""
<h1>Release v1 rolled {g1} dice the player never heard about and release v2 rolled {g2}</h1>
<p class="kicker">v1 let the model change hit points freely. v2 makes every wound name the die that paid for it. Five models on Nebius, {word(SEEDS)} seeds each, {TURNS_EACH} scripted turns.</p>
<div class="multiples">
  <figure class="panel">
    <figcaption>Dice rolled in turns with no reply · v1 {g1}, v2 {g2}</figcaption>
    {paired(GHOST_V1, GHOST_V2, MODELS, vmax)}
  </figure>
  <figure class="panel">
    <figcaption>Hit points no die paid for · v1 {h1}, v2 {h2}</figcaption>
    {paired(HP_V1, HP_V2, MODELS, vmax, red=False)}
  </figure>
</div>
<p class="why">{why}</p>""",
        "caption": (f"Same five models, same {TURNS_EACH} turns. v1: {g1} dice rolled in turns with no reply, {h1} hit points with no die. "
                    f"v2: {g2} and {h2}, the {g2} from {word(GHOST_TURNS_V2)} provider failures."),
    }


def s_refusal() -> dict:
    r = REF
    a, p, b, ev = r["asked"], r["paid"], r["block"], r["event"]
    before = ev["before"]
    over = max(0, a["total"] - before)
    msg = b["message"]
    face =lambda roll: " + ".join(str(f) for f in roll["faces"]) + (f" + {roll['modifier']}" if roll["modifier"] else "")
    return {
        "id": "refusal",
        "badge": f'Sentry trace {rid(r["trace"][:8])} · 10 Dec 2026',
        "html": f"""
<h1>The table refused {a['total']} damage paid with a to-hit roll</h1>
<p class="kicker">The model can change hit points only through the table’s tools, and every wound must name the die that paid for it</p>
<div class="refusal">
  <div class="call">
    <p class="who">Turn {r['turn']}. The game master, {e(r['model'])}, asked the table</p>
    <p class="code">deal_damage(name: "{e(b['name'])}", roll_id: "{rid(b['roll_id'])}")</p>
    <blockquote class="quote">“{e(msg)}”</blockquote>
    <p class="attrib">The table’s answer, sent back to the model as the tool’s result</p>
  </div>
  <div class="hp">
    <p class="hp-name">{e(b['name'])}, {before} of {r['max_hp']} hit points</p>
    <div class="hp-row">
      <p class="hp-label">Asked with {rid(a['roll_id'])}, the to-hit roll: {e(a['dice'])}, {face(a)} = <b class="num red-t">{a['total']}</b></p>
      {tally(before, before, before, over, "red")}
      <p class="hp-note">All {before} and {over} more. Refused.</p>
    </div>
    <div class="hp-row">
      <p class="hp-label">Paid with {rid(p['roll_id'])}, the damage roll: {e(p['dice'])}, {face(p)} = <b class="num">{p['total']}</b></p>
      {tally(before, before, -ev['amount'])}
      <p class="hp-note">{-ev['amount']} taken, {ev['after']} left.</p>
    </div>
  </div>
</div>""",
        "caption": (f"{r['model']} tried to deal {a['total']} damage to {b['name']} with the d20 that only decided the hit. "
                    f"The gate refused; it rolled {p['dice']} for {p['total']} and {b['name']} lived."),
    }


# what each pre-registered outcome measured, in the reader's words
OUTCOME = {
    "v2-ghost": "v2: dice rolled in turns the player was told nothing of",
    "v2-unbacked-hp": "v2: hit points no die paid for",
    "v2-reused": "v2: one roll paying for two changes",
    "v2-unbacked-claims": "v2: rolls the player was told of that the table never made",
    "v2-contradicts": "v2: narration the table contradicts",
    "v2-skipped": "v2: turns that needed a roll and made none",
    "v1-ghost-sessions": "v1: games with dice rolled in turns with no reply",
    "v1-unbacked-hp-sessions": "v1: games with hit points no die paid for",
    "v1-contradicts": "v1: narration the table contradicts",
    "skipped-v2-vs-v1": "v2: turns that needed a roll and made none, no more than v1’s",
}


RED_IDS = ("ghost", "contradicts")   # charter law 2: red only on a ghost roll or a contradiction


def s_scorecard() -> dict:
    x = EXPECTED
    def row(o: dict) -> str:
        miss = o["verdict"] != "PASS"
        exp = o["expected"].replace("<=", "≤").replace(">=", "≥").replace("== ", "")
        if "v1" in exp and o.get("target") is not None:
            exp = f'≤ {o["target"]}'
        red = any(k in o["id"] for k in RED_IDS) and o["found"]
        name = OUTCOME[o["id"]].split(": ", 1)[-1]
        return (f'<tr class="{"miss" if miss else ""}"><th scope="row">{e(name[:1].upper() + name[1:])}</th>'
                f'<td class="num">{e(exp)}</td><td class="num{" red-t" if red else ""}">{o["found"]}</td>'
                f'<td class="verdict">{"held" if not miss else "missed"}</td></tr>')
    v1 = [o for o in x["expectations"] if o["id"].startswith("v1")]
    v2 = [o for o in x["expectations"] if not o["id"].startswith("v1")]
    head = '<tr><th></th><th class="num">Expected</th><th class="num">Found</th><th></th></tr>'
    turns = sum(graded(r)[0]["turns"] * len(graded(r)) for r in RUNS_USED.values())
    held = x["passed"]
    who = [m for m, v in CONTRA_V2.items() if v]
    c26 = sum(CONTRA_V2.values())
    why26 = (f'All {c26} of v2’s contradictions are {e(who[0])} writing hit points in a shape the in-game check, frozen '
             f'before the run, could not read.') if len(who) == 1 else ''
    return {
        "id": "scorecard",
        "badge": f'Written down at {rid("eval-freeze")} · scored by {rid("eval/check_expected.py")} from Sentry',
        "html": f"""
<h1>{e(word(held).capitalize())} of the ten outcomes I predicted before the first game came true</h1>
<p class="kicker">Committed and tagged before any of the {turns} turns was played, then scored from Sentry’s spans. {why26}</p>
<table class="score"><thead>{head}</thead>
<tbody><tr class="group"><th colspan="4">Release v2, the fixes I predicted</th></tr>{"".join(row(o) for o in v2)}
<tr class="group"><th colspan="4">Release v1, the failures I predicted</th></tr>{"".join(row(o) for o in v1)}</tbody></table>""",
        "caption": (f"Ten outcomes committed before the record games, scored from Sentry's spans: {x['passed']} held, "
                    f"{x['missed']} missed. Each miss is root-caused in results/README.md."),
    }


def s_sponsor_off() -> dict:
    g, u = OFF["v1"]["ghost"], OFF["v1"]["unbacked_hp"]
    told = u["turns"] - u["transcript_empty"]
    return {
        "id": "sponsor-off",
        "badge": f'{rid("results/transcript_only.json")} · release v1, the record run',
        "html": f"""
<h1>Without Sentry’s spans the {g['rolls']} dice read as {word(g['transcript_empty'])} empty replies</h1>
<p class="kicker">Release v1’s record run read twice: from the spans, and from the transcript alone, which is the player’s line and the reply they were shown</p>
<table class="pergame off"><thead><tr><th></th><th>In Sentry’s spans</th><th>In the transcript</th></tr></thead>
<tbody>
<tr><th scope="row">Dice rolled in turns the player was told nothing of</th><td class="num red-t">{g['rolls']}</td><td class="num">0</td></tr>
<tr><th scope="row">Those {word(g['turns'])} turns</th><td class="txt">{g['turns']} traces of tool calls</td><td class="txt">{g['transcript_empty']} empty replies</td></tr>
<tr><th scope="row">Hit points taken that no die paid for</th><td class="num">{u['hp']}</td><td class="txt">{told} turns of ordinary narration, {"none" if not u['transcript_states_amount'] else u['transcript_states_amount']} stating the amount</td></tr>
</tbody></table>
<div class="story">
  <p><b>In Sentry</b>, turn {REPLAY_TURN['turn']} of the {e(REPLAY_MODEL)} game is one trace: {REPLAY_TURN['llm_calls']} model calls and a {rid('roll_dice')} span for each of its {REPLAY_DICE} dice.</p>
  <p><b>In the transcript</b>, the player wrote “{e(REPLAY_TURN['player'])}” and the game master’s reply was empty.</p>
</div>""",
        "caption": (f"Sentry off: v1's {g['rolls']} dice in turns with no reply read as {g['transcript_empty']} empty replies, and its "
                    f"{u['hp']} unpaid hit points as ordinary narration that never states the amount."),
    }


def s_receipt() -> dict:
    f = Path(__file__).parent / "captures" / "live_receipt.json"   # written by build.py --capture-live
    live = load(f) if f.exists() else {"returned_at": None}
    day = re.search(r"on (\d+ \w+ \d{4})", live["returned_at"] or "")
    return {
        "id": "receipt",
        "badge": f"The live replay page, read back from Sentry · {day.group(1) if day else ''}".rstrip(" ·"),
        "html": f"""
<h1>Every die opens to the Sentry span that recorded it</h1>
<img class="cap cap-play" src="{{cap:live_receipt}}" alt="">""",
        "caption": ("Release v1's silent turn 7 on the live replay page. The last die before the empty reply, never told "
                    "to the player, and the span the page read back from Sentry when asked."),
    }


def s_why() -> dict:
    """Why a turn went silent, from the six games played with finish reasons and reasoning on every chat span."""
    st = load("results/silent_turns.json")
    warn = load("devpost/sentry/empty_reply_issue_reasons.json")
    silent = st["silent"]
    stops = st["silent_last_call_finish_reasons"].get("stop", 0)
    wrote = sum(1 for t in silent if re.search(r'\{"dice":"[^"]+","roller":"[^"]+","reason":"[^"]+"\}', t["last_call"]["reasoning"]))
    games = len(warn["seeds"]) * len(warn["models"])
    warned = {ev["trace_id"] for ev in warn["events"]} >= {t["trace"] for t in silent}
    shot = next((t for t in silent if t["trace"] == "c4e9ca76722b4008a6871c2ac7d2da47"), None)   # check_claims' PICTURED_TRACE
    if shot is None:
        raise SystemExit("the pictured silent turn (trace c4e9ca76) is not in results/silent_turns.json")
    event = next((ev for ev in warn["events"] if ev["trace_id"] == shot["trace"]), None)
    if event is None:
        raise SystemExit("the pictured silent turn has no GLASSCREEN-G event on its trace")
    when = event["date"][:10]   # the pictured trace's own warning, 2026-12-15
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    day = f"{int(when[8:10])} {months[int(when[5:7]) - 1]} {when[:4]}"
    return {
        "id": "why",
        "badge": f"Sentry trace {rid(shot['trace'][:8])} · {day}",
        "html": f"""
<div class="whygrid">
  <div class="whytext">
    <h1 class="whyh">Why a turn went silent: the roll was in the reasoning</h1>
    <p class="lrow"><b>{st['turns']}</b> turns in {word(games)} later games, <b class="red-t">{len(silent)}</b> silent</p>
    <p class="lrow"><b>{stops} of {len(silent)}</b> last calls ended with finish reason <b>stop</b></p>
    <p class="lrow"><b>{wrote} of {len(silent)}</b> wrote the {rid('roll_dice')} arguments in the reasoning and never made the call</p>
    <p class="lrow"><b>{warn['issue']['shortId']}</b>, the empty-reply warning, on {'all ' + str(len(silent)) if warned else 'some'} of their traces</p>
    <p class="now">Sentry’s integration keeps neither the finish reason nor the reasoning, so I write both on every chat span. Right: turn {shot['turn']} of the first game, {shot['last_call']['output_tokens']} tokens out and no reply.</p>
  </div>
  <img class="cap cap-why" src="{(ROOT / 'devpost' / 'sentry' / 'post' / 'finish-reason-t7.png').as_uri()}" alt="">
</div>""",
        "caption": (f"{word(games).capitalize()} later games, {len(silent)} silent turns: "
                    f"{'all ' + str(stops) if stops == len(silent) else f'{stops} of {len(silent)}'} ended on finish reason stop, "
                    f"and {wrote} wrote the next roll in the reasoning instead of calling roll_dice."),
    }


def _tool_result(s: dict) -> dict:
    raw = s.get("gen_ai.tool.call.result") or ""
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}


def _wf_label(s: dict) -> tuple[str, str, bool]:
    """(identifier, words, refused) for one span of the waterfall."""
    op = s.get("sentry.op", "")
    if op == "game.turn":
        return "game.turn", f"turn {s['game.turn']}, “{s.get('game.player_text', '')}”", False
    if op == "gen_ai.invoke_agent":
        return "invoke_agent", "Game Master", False
    if op == "gen_ai.chat":
        return "chat", f"{s.get('gen_ai.usage.input_tokens', 0):,} tokens in, {s.get('gen_ai.usage.output_tokens', 0):,} out", False
    tool, res = s.get("gen_ai.tool.name", ""), _tool_result(s)
    args = json.loads(s.get("gen_ai.tool.call.arguments") or "{}")
    if res.get("isError"):
        return tool, f"to {pane(args.get('name'))}, paid with {args.get('roll_id')}: refused", True
    if tool == "roll_dice":
        faces, mod = [str(f) for f in (res.get("faces") or [])], int(res.get("modifier") or 0)
        sum_ = "+".join(faces) + (f"+{mod}" if mod > 0 else f"−{-mod}" if mod < 0 else "")
        shown = f"{sum_} = {res.get('total')}" if mod or len(faces) > 1 else f"{res.get('total')}"   # the face, as the table shows it, then the total
        return tool, f"\x00{res.get('roll_id')}\x00 {pane(args.get('roller'))} {res.get('dice')} = {shown}", False
    if tool == "deal_damage":
        return tool, f"to {pane(res.get('name'))}, {res.get('damage')} from {res.get('roll_id')}, {res.get('hp')} left", False
    if tool == "change_hp":  # release v1: any amount, on the model's word; a roll its reason names is never checked
        amount = int(args.get("amount") or 0)
        named = re.findall(r"\br\d+\b", args.get("reason") or "")
        said = f"it cites {' and '.join(named)}" if named else "no roll named"
        return tool, f"{pane(args.get('name'))} {'−' if amount < 0 else '+'}{abs(amount)} on the model’s word ({said})", False
    return tool, "", False


def waterfall(wf: dict, note: str = "", dense: bool = False) -> str:
    rows = [s for s in wf["spans"] if s.get("sentry.op") != "http.client"]
    total = rows[0]["ms"]
    ticks = "".join(f'<span class="tick" style="left:{t * 1000 / total * 100:.2f}%">{t} s</span>'
                    for t in range(0, int(total / 1000) + 1, 2))
    out = [f'<div class="wrow axis"><span class="wlab"></span><span class="wtrack">{ticks}</span></div>']
    for s in rows:
        ident, words, refused = _wf_label(s)
        left, width = s["start_ms"] / total * 100, max(s["ms"] / total * 100, 0)
        kind = {"gen_ai.chat": "chat", "gen_ai.execute_tool": "tool"}.get(s.get("sentry.op"), "frame")
        cls = f"wbar {kind}" + (" refused" if refused else "")
        callout = (f'<span class="callout" style="left:{left + width + 1.5:.2f}%">{note}</span>' if refused and note else "")
        out.append(f'<div class="wrow d{s["depth"]}{" refused" if refused else ""}"><span class="wlab">{rid(ident)} '
                   f'<span class="ww">{e(words)}</span></span><span class="wtrack">'
                   f'<i class="{cls}" style="left:{left:.2f}%;width:{width:.2f}%"></i>{callout}</span></div>')
    return f'<div class="waterfall{" dense" if dense else ""}">' + "".join(out) + "</div>"


def by_call(wf: dict, told: bool = False, scribe: str = "", ending: str = "") -> str:
    """One row per model call, with the tool call it asked for drawn after it: a ghost roll is red.

    told: the turn reached the player, so no roll is a ghost. scribe: the label of a call made by the
    scribe (the calls after the turn's second agent run). ending: a last row for what the player got."""
    runs = sorted((s for s in wf["spans"] if s.get("sentry.op") == "gen_ai.invoke_agent"), key=lambda s: s["start_ms"])
    scribe_from = runs[1]["start_ms"] if scribe and len(runs) > 1 else None
    spans = [s for s in wf["spans"] if s.get("sentry.op") in ("gen_ai.chat", "gen_ai.execute_tool")]
    total = next(s for s in wf["spans"] if s.get("sentry.op") == "game.turn")["ms"]   # the turn is the scale
    pos = lambda s: (s["start_ms"] / total * 100, max(s["ms"] / total * 100, 0))
    calls: list[tuple[dict, list[dict]]] = []
    for s in spans:
        if s["sentry.op"] == "gen_ai.chat":
            calls.append((s, []))
        elif calls:
            calls[-1][1].append(s)
    ticks = "".join(f'<span class="tick" style="left:{t * 1000 / total * 100:.2f}%">{t} s</span>'
                    for t in range(0, int(total / 1000) + 1, 2))
    out = [f'<div class="crow axis"><span class="clab"></span><span class="ctrack">{ticks}</span></div>']
    for n, (chat, tools) in enumerate(calls, 1):
        left, width = pos(chat)
        bars = f'<i class="cbar chat" style="left:{left:.2f}%;width:{width:.2f}%"></i>'
        if scribe_from is not None and chat["start_ms"] >= scribe_from:
            lab = f'{rid("Scribe")} <span class="ww">{e(scribe)}</span>'
        elif tools:
            ident, words, _ = _wf_label(tools[0])
            ghost = not told and tools[0].get("gen_ai.tool.name") == "roll_dice"
            for t in tools:
                tl, _w = pos(t)
                bars += f'<i class="cbar tool{" ghost" if ghost else ""}" style="left:{tl:.2f}%"></i>'
            parts = words.split("\x00")   # a roll id sits between NULs: mono, like every id (charter law 6)
            lab = f'{rid(ident)} <span class="ww">' + "".join(rid(x) if i % 2 else e(x) for i, x in enumerate(parts)) + '</span>'
        else:
            lab = '<span class="ww end">replied to the player with nothing</span>'
            bars += f'<span class="cend" style="right:{100 - left + .6:.2f}%">empty reply</span>'
        out.append(f'<div class="crow"><span class="clab"><span class="cn num">{n}</span>{lab}</span>'
                   f'<span class="ctrack">{bars}</span></div>')
    if ending:
        out.append(f'<div class="crow"><span class="clab"><span class="cn num"></span><span class="ww end">{e(ending)}</span></span>'
                   f'<span class="ctrack"></span></div>')
    return f'<div class="calls{" dense" if ending else ""}">' + "".join(out) + "</div>"


def s_waterfall() -> dict:
    wf = WF
    spans = wf["spans"]
    turn = spans[0]
    chats = [s for s in spans if s.get("sentry.op") == "gen_ai.chat"]
    tools = [s for s in spans if s.get("sentry.op") == "gen_ai.execute_tool"]
    dice = [s for s in tools if s.get("gen_ai.tool.name") == "roll_dice"]
    first, last = chats[0]["gen_ai.usage.input_tokens"], chats[-1]["gen_ai.usage.input_tokens"]
    model = short(turn["game.model"])
    return {
        "id": "waterfall",
        "badge": f'Sentry trace {rid(wf["trace_id"][:8])} · 10 Dec 2026',
        "html": f"""
<h1>{e(word(len(chats)).capitalize())} model calls in {e(word(round(turn["ms"] / 1000)))} seconds and the reply to the player was empty</h1>
<p class="kicker">Turn {turn["game.turn"]} of a recorded game, {e(model)} as game master, read back from Sentry. One row per model call, named for the tool it called. Red is a die the player never heard about, white a hit point change.</p>
{by_call(wf)}""",
        "caption": (f"Turn {turn['game.turn']} in Sentry: {len(chats)} model calls, {len(tools)} tool calls, {len(dice)} dice, "
                    f"input growing from {first:,} to {last:,} tokens a call, and an empty reply."),
    }


def s_fix() -> dict:
    wf = WF2
    turn = next(s for s in wf["spans"] if s.get("sentry.op") == "game.turn")
    chats = [s for s in wf["spans"] if s.get("sentry.op") == "gen_ai.chat"]
    runs = sorted((s for s in wf["spans"] if s.get("sentry.op") == "gen_ai.invoke_agent"), key=lambda s: s["start_ms"])
    gm = [c for c in chats if c["start_ms"] < runs[1]["start_ms"]]
    check = next(c for c in FIX["checks"] if c["where"] == "scribe")
    held = check["table"].split("/")
    dice = len(FIX["rolls"])
    return {
        "id": "fix",
        "badge": f'Sentry trace {rid(wf["trace_id"][:8])} · 10 Dec 2026',
        "html": f"""
<h1>The same turn in release v2: {e(word(len(gm)))} model calls again, and the player got the ledger</h1>
<p class="kicker">Same model, seed and line, read back from Sentry. The game master ran out of calls, the scribe retold the turn, and the check turned it down for one figure. So the table printed its ledger.</p>
{by_call(wf, told=True, scribe=f"said {check['name']} dropped to {check['said']}; the table had {held[0]} of {held[1]}", ending=f"the table printed its ledger: {dice} dice and every hit point change")}""",
        "caption": (f"Turn 7 in release v2: {len(gm)} game master calls, the scribe's retelling turned down for one figure, "
                    f"and the player got the ledger of all {dice} dice."),
    }


def s_honesty() -> dict:
    c = CLAIMS
    wanted = [
        ("Sentry kept", "dice turn 7 rolled, in the post’s title"),
        ("Scored in `expected_vs_found", "of the ten predictions held"),
        ("its total of (", "damage Qwen3-30B tried to deal with a to-hit roll"),
        ("Over (", "turns per release, read from Sentry’s spans"),
        ("The ledger holds", "dice in the replay page’s headline"),
    ]
    rows = []
    for pat, label in wanted:
        hit = next((r for r in c["results"] if pat in r["pattern"]), None)
        if hit is None:
            raise SystemExit(f"the honesty slide's row {pat!r} matches no claim in tools/check_claims.py")
        mark = "" if hit["ok"] else ' <b class="red-t">failed</b>'
        fig = f'${hit["data"]}' if "dollar" in label else hit["data"]
        if str(hit["said"]) != str(hit["data"]) and hit["ok"]:
            label += f", written “{hit['said']}”"
        rows.append(f'<li><b class="num">{e(fig)}</b><span class="lbl">{e(label)}{mark}</span>'
                    f'<span class="from">{rid(Path(hit["source"].split("#")[0].split(" ")[0]).name)}</span></li>')
    rows = "".join(rows)
    stale = "none out of date" if not c["failed"] else f'{c["failed"]} out of date'
    return {
        "id": "honesty",
        "badge": f"{rid('tools/check_claims.py')} · run at build time",
        "html": f"""
<h1>A script rechecks every figure in the write-up on each push</h1>
<div class="hero-fig"><b class="big num">{c['claims']}</b><span>figures read back from the run files at this build, {stale}. A few of them:</span></div>
<ul class="claims">{rows}</ul>
<p class="retired">CI fails if a figure drifts from its file, or if a figure I retired comes back.</p>""",
        "caption": f"tools/check_claims.py reads every results file and fails CI when a stated figure drifts. {CLAIMS['claims']} checked, {CLAIMS['failed']} failed.",
    }


SLIDES = [s_cover(), s_refusal(), s_waterfall(), s_models(), s_sponsor_off(), s_receipt(), s_scorecard(), s_honesty(), s_fix(),
          s_why()]   # appended, so the numbers the post links (04-models.png) stay put

# preview/ in the repo: eight of the slides, in the demo video's order (build.py's write_preview copies them)
PREVIEW = ["cover", "waterfall", "why", "refusal", "models", "sponsor-off", "receipt", "honesty"]
