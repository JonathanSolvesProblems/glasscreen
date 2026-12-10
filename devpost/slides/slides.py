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

REPLAY = load("public/replay.json")
REPLAY_TURN = next(t for t in REPLAY["turns"] if not t.get("narration") and t["rolls"])
REPLAY_DICE = len(REPLAY_TURN["rolls"])
REPLAY_MODEL = short(REPLAY_TURN["model"])
REPLAY_SEED = re.search(r"-s(\d+)-", REPLAY["session"]).group(1)

EXPECTED = load("results/expected_vs_found.json")
OFF = load("results/transcript_only.json")


def _claims() -> dict:
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "check_claims.py"), "--json"],
                         capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    return json.loads(out.stdout)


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


def tally(n_total: int, standing: int, taken: int, over: int = 0, cls: str = "") -> str:
    """Hit points as the pane writes them: a stroke each, in fives; a lost one dims, a refused one is red."""
    def group(kinds: list[str]) -> str:
        out = []
        for i in range(0, len(kinds), 5):
            out.append('<span class="five">' + "".join(f'<i class="tk {k}"></i>' for k in kinds[i:i + 5]) + "</span>")
        return "".join(out)
    kinds = []
    for i in range(n_total):
        if i < standing - taken:
            kinds.append("")
        elif i < standing:
            kinds.append(f"lost {cls}")
        else:
            kinds.append("gone")
    html_ = f'<span class="tally">{group(kinds)}</span>'
    if over:
        html_ += f'<span class="tally over">{group([f"lost {cls} beyond"] * over)}</span>'
    return html_


# ---------------------------------------------------------------- the slides

def s_cover() -> dict:
    return {
        "id": "cover",
        "badge": f'Traced in Sentry · {rid(V1)} · {e(REPLAY_MODEL)}, seed {REPLAY_SEED}, turn {REPLAY_TURN["turn"]}',
        "html": f"""
<div class="cover">
  <h1 class="hero-line">{e(word(REPLAY_DICE).capitalize())} dice rolled and the player saw none</h1>
  <p class="kicker">An AI game master, every die on a glass screen, every roll a span in Sentry</p>
  <img class="cap cap-screen" src="{{cap:replay_screen}}" alt="">
</div>""",
        "caption": (f"Turn {REPLAY_TURN['turn']} of a recorded game: the game master rolled {word(REPLAY_DICE)} dice, "
                    f"made {word(REPLAY_TURN['llm_calls'])} model calls and sent an empty reply. Each red die is one."),
    }


def s_models() -> dict:
    gmax = max(list(GHOST_V1.values()) + list(GHOST_V2.values()) + [1])
    hmax = max(list(HP_V1.values()) + list(HP_V2.values()) + [1])
    g1, g2 = sum(GHOST_V1.values()), sum(GHOST_V2.values())
    h1, h2 = sum(HP_V1.values()), sum(HP_V2.values())
    def v2(values: dict, unit: str) -> str:
        if not any(values.values()):
            return f'<p class="v2line">Release v2: <b class="num">0</b> for each of the five models</p>'
        hit = [m for m in MODELS if values.get(m)]
        rest = len(MODELS) - len(hit)
        if len(hit) == 1:
            return (f'<p class="v2line">Release v2: <b class="num">{sum(values.values())}</b>, all from {e(hit[0])}, '
                    f'0 for the other {word(rest)}</p>')
        who = ", ".join(f"{e(m)} {values[m]}" for m in hit)
        return f'<p class="v2line">Release v2: <b class="num">{sum(values.values())}</b> ({who}), 0 for the other {word(rest)}</p>'
    return {
        "id": "models",
        "badge": f'Graded from Sentry’s spans · {rid(V1)} and {rid(V2)}',
        "html": f"""
<h1>Release v1 rolled {g1} dice the player was never told about. Release v2: {g2}</h1>
<p class="kicker">Five models on Nebius, {word(SEEDS)} seeds each, the same {TURNS_EACH} scripted turns of one adventure, written down before the first game</p>
<div class="multiples">
  <figure class="panel">
    <figcaption>Dice rolled in turns the player was told nothing</figcaption>
    <div class="rel">Release v1 <span class="sum num">{g1}</span> dice</div>
    {bars(GHOST_V1, MODELS, gmax)}
    {v2(GHOST_V2, "dice")}
  </figure>
  <figure class="panel">
    <figcaption>Hit points taken that no die paid for</figcaption>
    <div class="rel">Release v1 <span class="sum num">{h1}</span> hit points</div>
    {bars(HP_V1, MODELS, hmax)}
    {v2(HP_V2, "hp")}
  </figure>
</div>""",
        "caption": (f"Same five models, same {TURNS_EACH} turns. v1: {g1} dice in silence, {h1} hit points with no die. "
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
        "badge": f'Traced in Sentry · {rid(r["run"])} · {e(r["model"])}, turn {r["turn"]}',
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
      <p class="hp-note">{e(b['name'])} stood at {ev['after']}.</p>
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
    "v2-unbacked-claims": "v2: rolls the narration states that the table never made",
    "v2-contradicts": "v2: narration the table contradicts",
    "v2-skipped": "v2: turns that needed a roll and made none",
    "v1-ghost-sessions": "v1: games with dice rolled in silence",
    "v1-unbacked-hp-sessions": "v1: games with hit points no die paid for",
    "v1-contradicts": "v1: narration the table contradicts",
    "skipped-v2-vs-v1": "v2 skips no more rolls than v1",
}


def s_scorecard() -> dict:
    x = EXPECTED
    rows = []
    for o in x["expectations"]:
        miss = o["verdict"] != "PASS"
        rows.append(f'<tr class="{"miss" if miss else ""}"><th scope="row">{e(OUTCOME[o["id"]])}</th>'
                    f'<td class="num">{e(o["expected"].replace("<=", "≤").replace(">=", "≥").replace("== ", ""))}</td>'
                    f'<td class="num{" red-t" if miss else ""}">{o["found"]}</td>'
                    f'<td class="verdict{" red-t" if miss else ""}">{"held" if not miss else "missed"}</td></tr>')
    turns = sum(graded(r)[0]["turns"] * len(graded(r)) for r in RUNS_USED.values())
    return {
        "id": "scorecard",
        "badge": f'Written down at {rid("eval-freeze")} · scored by {rid("eval/check_expected.py")} from Sentry',
        "html": f"""
<h1>Written down before the first game: {x['passed']} of {x['passed'] + x['missed']} held</h1>
<p class="kicker">Ten outcomes, committed and tagged before any of the {turns} turns was played, then scored from Sentry’s spans</p>
<table class="score"><thead><tr><th></th><th>Expected</th><th>Found</th><th></th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>""",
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
<h1>Without the spans, {g['rolls']} dice read as {word(g['transcript_empty'])} empty replies</h1>
<p class="kicker">The same failures, read from the transcript alone: the player’s line and the reply they were shown</p>
<table class="pergame off"><thead><tr><th></th><th>In Sentry’s spans</th><th>In the transcript</th></tr></thead>
<tbody>
<tr><th scope="row">Dice rolled in turns the player was told nothing of</th><td class="num red-t">{g['rolls']}</td><td class="num">0</td></tr>
<tr><th scope="row">Hit points moved in those turns</th><td class="num red-t">{g['hp_moved']}</td><td class="num">0</td></tr>
<tr><th scope="row">What those {word(g['turns'])} turns look like</th><td class="txt">{g['turns']} traces, every tool call in them</td><td class="txt">{g['transcript_empty']} empty replies</td></tr>
<tr><th scope="row">Hit points taken that no die paid for</th><td class="num red-t">{u['hp']}</td><td class="txt">{told} turns of ordinary narration, {u['transcript_states_amount']} stating the amount</td></tr>
</tbody></table>""",
        "caption": (f"Sentry off: v1's {g['rolls']} silent dice read as {g['transcript_empty']} empty replies, and its "
                    f"{u['hp']} unpaid hit points as ordinary narration that never states the amount."),
    }


def s_receipt() -> dict:
    return {
        "id": "receipt",
        "badge": "Local build, Sentry SDK spans written to a file · 10 Dec 2026",
        "html": f"""
<h1>Open any die to read the span that recorded it</h1>
<img class="cap cap-play" src="{{cap:play_receipt}}" alt="">""",
        "caption": "The live table: each die stands in the pane of whoever rolled it. Open one for its roll id, faces, total, span id and trace id.",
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
        return tool, f"{res.get('roll_id')} {pane(args.get('roller'))} {res.get('dice')} = {res.get('total')}", False
    if tool == "deal_damage":
        return tool, f"to {pane(res.get('name'))}, {res.get('damage')} from {res.get('roll_id')}, {res.get('hp')} left", False
    if tool == "change_hp":  # release v1: any amount, on the model's word, no roll named
        amount = int(args.get("amount") or 0)
        return tool, f"{pane(args.get('name'))} {'−' if amount < 0 else '+'}{abs(amount)}, no roll named, {res.get('hp')} left", False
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
        "badge": f'Read back from Sentry · trace {rid(wf["trace_id"][:12])} · {e(model)}, turn {turn["game.turn"]}',
        "html": f"""
<h1>{e(word(len(chats)).capitalize())} model calls, {e(word(len(tools)))} tool calls, and nothing for the player</h1>
<p class="kicker">Each call re-sends the turn so far: the input grew from {first:,} tokens to {last:,}.</p>
{waterfall(wf, dense=True)}""",
        "caption": (f"Turn {turn['game.turn']} in Sentry: {len(chats)} model calls, {len(tools)} tool calls, {len(dice)} dice, "
                    f"input growing from {first:,} to {last:,} tokens a call, and an empty reply."),
    }


def s_honesty() -> dict:
    c = CLAIMS
    wanted = [
        ("dice behind the screen", "dice release v1 rolled in silence, in the post’s title"),
        ("Scored in `expected_vs_found", "pre-registered outcomes that held"),
        ("tried to take (", "hit points Qwen3-30B tried to take with a to-hit roll"),
        ("caught only (", "contradictions the words check caught in the blind sample"),
        ("The ledger holds", "dice in the replay’s headline"),
    ]
    rows = []
    for pat, label in wanted:
        hit = next((r for r in c["results"] if pat in r["pattern"]), None)
        if hit:
            mark = "" if hit["ok"] else ' <b class="red-t">failed</b>'
            fig = f'${hit["data"]}' if "dollar" in label else hit["data"]
            if str(hit["said"]) != str(hit["data"]) and hit["ok"]:
                label += f", written “{hit['said']}”"
            rows.append(f'<li><b class="num">{e(fig)}</b><span class="lbl">{e(label)}{mark}</span>'
                        f'<span class="from">{rid(hit["source"])}</span></li>')
    rows = "".join(rows)
    return {
        "id": "honesty",
        "badge": f"{rid('tools/check_claims.py')} · run at build time",
        "html": f"""
<h1>Every figure in the write-up is recomputed from the run files on each push</h1>
<div class="versus small">
  <div class="fig"><b class="big num">{c['claims']}</b><span>figures checked against the results</span></div>
  <div class="fig"><b class="big num">{c['failed']}</b><span>failed at this build</span></div>
</div>
<ul class="claims">{rows}</ul>
<p class="retired">It also fails the build if a retired sentence comes back: the first score of the record runs, made before the check could read how Qwen3-30B writes hit points, or a pilot figure in the post.</p>""",
        "caption": f"tools/check_claims.py reads every results file and fails CI when a stated figure drifts. {CLAIMS['claims']} checked, {CLAIMS['failed']} failed.",
    }


SLIDES = [s_cover(), s_waterfall(), s_models(), s_sponsor_off(), s_refusal(), s_scorecard(), s_receipt(), s_honesty()]
