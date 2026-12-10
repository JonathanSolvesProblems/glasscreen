"""The gallery slides: every figure read from the results files, one HTML string per slide.

build.py renders these. Nothing here types a number a file can give: the counts come from
regraded.json, graded_from_spans.json, summary.json and the session files, and the honesty
slide runs tools/check_claims.py itself.

The pilot runs were not sent to Sentry, so every slide built from them says so in its badge.
When the traced runs exist, RUNS below changes and the slides re-render from them.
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

# which run each slide reads; a traced run replaces a pilot here and nowhere else
RUNS_USED = {
    "v1_pilot": "v1/20261210T003055Z",          # untraced: the run that set the story
    "v2_pilot": "v2/20261210T004238Z",          # untraced: first v2, the same 5 models x 2 seeds
    "spans": "v2/20261210T010209Z",             # spans captured locally: local summary vs spans
    "fix": "v2/20261210T011136Z",               # spans captured locally: the check of that fix
}
REFUSAL = ("v2/20261210T004238Z", "GLM-5.3-Flash__s1.json", 11)          # a d20 passed as damage
UNDEALT = ("v2/20261210T010209Z", "Qwen3-30B-A3B-Instruct-2507__s5.json", 3)  # damage told, never dealt
WATERFALL = "results/runs/v2/20261210T010209Z/waterfall/salt_stair-v2-gpt-oss-120b-s5-20261210T010209Z__t7.json"

WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def load(path: Path | str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def regraded(run: str) -> list[dict]:
    return load(f"results/runs/{run}/regraded.json")["sessions"]


def spans_total(run: str) -> dict:
    return next(iter(load(f"results/runs/{run}/graded_from_spans.json")["totals"].values()))


def session(run: str, name: str) -> dict:
    return load(f"results/runs/{run}/{name}")


def short(model: str) -> str:
    name = model.split("/")[-1]
    return {"DeepSeek-V4.1-Flash-1017": "DeepSeek-V4.1-Flash", "Qwen3-30B-A3B-Instruct-2507": "Qwen3-30B"}.get(name, name)


def count(v) -> int:
    return len(v) if isinstance(v, list) else int(v or 0)


def per_model(run: str, key: str) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for s in regraded(run):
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

V1 = RUNS_USED["v1_pilot"]
V2 = RUNS_USED["v2_pilot"]
GHOST_V1 = per_model(V1, "ghost_rolls")
GHOST_V2 = per_model(V2, "ghost_rolls")
HP_V1 = per_model(V1, "unbacked_hp")
HP_V2 = per_model(V2, "unbacked_hp")
MODELS = sorted(GHOST_V1, key=lambda m: (-GHOST_V1[m], -HP_V1.get(m, 0), m))
SEEDS = len({s["session"].rsplit("-s", 1)[-1].split("-")[0] for s in regraded(V1)})
TURNS_EACH = regraded(V1)[0]["turns"]

REPLAY = load("public/replay.json")
REPLAY_TURN = next(t for t in REPLAY["turns"] if not t.get("narration") and t["rolls"])
REPLAY_DICE = len(REPLAY_TURN["rolls"])

SPANS_RUN = RUNS_USED["spans"]
LOCAL_GHOSTS = sum(count(s.get("ghost_rolls")) for s in load(f"results/runs/{SPANS_RUN}/summary.json")["sessions"])
SPAN_TOTALS = spans_total(SPANS_RUN)
FIX_TOTALS = spans_total(RUNS_USED["fix"])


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


def _undealt() -> dict:
    run, name, turn = UNDEALT
    s = session(run, name)
    t = next(x for x in s["log"] if x["turn"] == turn)
    found = next(c for c in next(ss for ss in regraded(run) if name.split("__")[0] in ss["session"])["contradicts_table"]
                 if c["turn"] == turn and c["kind"] == "undealt")
    roll_id = re.match(r"(r\d+)", found["table"]).group(1)
    roll = next(r for r in t["rolls"] if r["roll_id"] == roll_id)
    sentence = next(p.strip() for p in re.split(r"(?<=[.!?])\s+", t["narration"]) if found["said"] in p)
    return {"run": run, "file": name, "turn": turn, "model": short(t["model"]), "said": found["said"],
            "sentence": sentence, "roll": roll, "hp_events": t["hp_events"], "rolls": len(t["rolls"])}


REF = _refusal()
UND = _undealt()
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
        "badge": f'Recorded pilot, before tracing · {rid(V1)} · turn {REPLAY_TURN["turn"]}',
        "html": f"""
<div class="cover">
  <h1 class="hero-line">{e(word(REPLAY_DICE).capitalize())} dice rolled and the player saw none</h1>
  <p class="kicker">An AI game master, every die on a glass screen, every roll a span in Sentry</p>
  <img class="cap cap-screen" src="{{cap:replay_screen}}" alt="">
</div>""",
        "caption": (f"Turn {REPLAY_TURN['turn']} of a recorded game: the game master rolled {word(REPLAY_DICE)} dice, "
                    "ran out of model calls and told the player nothing. Each red die is one of them."),
    }


def s_models() -> dict:
    gmax = max(list(GHOST_V1.values()) + list(GHOST_V2.values()) + [1])
    hmax = max(list(HP_V1.values()) + list(HP_V2.values()) + [1])
    g1, g2 = sum(GHOST_V1.values()), sum(GHOST_V2.values())
    h1, h2 = sum(HP_V1.values()), sum(HP_V2.values())
    def v2(values: dict, unit: str) -> str:
        if not any(values.values()):
            return f'<p class="v2line">Release v2: <b class="num">0</b> for each of the five models</p>'
        return f'<div class="rel v2">Release v2 <span class="sum num">{sum(values.values())}</span></div>' + bars(values, MODELS, gmax if unit == "dice" else hmax)
    return {
        "id": "models",
        "badge": f'Recorded pilots, before tracing · {rid(V1)} and {rid(V2)}',
        "html": f"""
<h1>Release v1 rolled {g1} dice the player was never told about. Release v2: {g2}</h1>
<p class="kicker">Five models on Nebius, {word(SEEDS)} seeds each, the same {TURNS_EACH} scripted turns of one adventure</p>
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
        "caption": (f"Same five models, same {TURNS_EACH} turns. v1: {g1} dice rolled in silence, {h1} hit points "
                    f"with no die behind them. v2, with the glass screen and the gate: {g2} and {h2}."),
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
        "badge": f'Recorded pilot, before tracing · {rid(r["run"])} · {e(r["model"])} turn {r["turn"]}',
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
      <p class="hp-note">All {before} he had and {over} more. Refused.</p>
    </div>
    <div class="hp-row">
      <p class="hp-label">Paid with {rid(p['roll_id'])}, the damage roll: {e(p['dice'])}, {face(p)} = <b class="num">{p['total']}</b></p>
      {tally(before, before, -ev['amount'])}
      <p class="hp-note">He stood at {ev['after']}.</p>
    </div>
  </div>
</div>""",
        "caption": (f"{r['model']} tried to deal {a['total']} damage to {b['name']} with the d20 that only decided the hit. "
                    f"The gate refused; it rolled {p['dice']} for {p['total']} and {b['name']} lived."),
    }


def per_game() -> str:
    graded = {short(s["model"]): s for s in load(f"results/runs/{SPANS_RUN}/graded_from_spans.json")["sessions"]}
    local = {short(s["model"]): s for s in load(f"results/runs/{SPANS_RUN}/summary.json")["sessions"]}
    order = sorted(graded, key=lambda m: (-graded[m]["ghost_rolls"], m))
    rows = []
    for m in order:
        g, l = graded[m], local.get(m, {})
        turns = g["ghost_turns"] if isinstance(g["ghost_turns"], list) else []
        where = ("turn " if len(turns) == 1 else "turns ") + ", ".join(map(str, turns)) if turns else ""
        red = " red-t" if g["ghost_rolls"] != count(l.get("ghost_rolls")) else ""
        rows.append(f'<tr><th scope="row">{e(m)}</th><td class="num">{count(l.get("ghost_rolls"))}</td>'
                    f'<td class="num{red}">{g["ghost_rolls"]}</td><td class="where">{e(where)}</td></tr>')
    total_l = sum(count(s.get("ghost_rolls")) for s in local.values())
    total_g = sum(s["ghost_rolls"] for s in graded.values())
    return (f'<table class="pergame"><thead><tr><th></th><th>The runner’s summary</th><th>Graded from the spans</th><th></th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody><tfoot><tr><th scope="row">Dice rolled in silence</th><td class="num">{total_l}</td>'
            f'<td class="num red-t">{total_g}</td><td></td></tr></tfoot></table>')


def s_spans() -> dict:
    t, f = SPAN_TOTALS, FIX_TOTALS
    return {
        "id": "spans",
        "badge": f'Sentry SDK spans, written to a file · {rid(SPANS_RUN)}',
        "html": f"""
<h1>My eval runner counted {LOCAL_GHOSTS}. The spans counted {t['ghost_rolls']}, and the spans were right</h1>
{per_game()}
<div class="story">
  <p>The scribe (a second model that tells a turn from the ledger) ran out of tokens, the exception escaped the turn, and the runner saved each failed turn with no rolls. The execute_tool spans had kept every die.</p>
  <p>Fixed the next commit: a failed turn keeps its rolls and the table tells it from the ledger. The check run after it, graded from the spans: {f['rolls']} dice, <b class="num">{f['ghost_rolls']}</b> rolled in silence.</p>
</div>""",
        "caption": (f"Same {t['turns']} turns, two counts: {LOCAL_GHOSTS} from my runner's summary, {t['ghost_rolls']} from the spans. "
                    "The spans were right; the fix shipped the next commit."),
    }


def s_undealt() -> dict:
    u = UND
    r = u["roll"]
    changes = "none" if not u["hp_events"] else f"{len(u['hp_events'])}"
    return {
        "id": "undealt",
        "badge": f'Sentry SDK spans, written to a file · {rid(u["run"])} · {e(u["model"])} turn {u["turn"]}',
        "html": f"""
<h1>The narration dealt {e(u['said'])} the table never took</h1>
<div class="undealt">
  <div class="said">
    <blockquote class="quote big-q">“{e(u['sentence'])}”</blockquote>
    <p class="attrib">{e(u['model'])}, the game master, turn {u['turn']}</p>
  </div>
  <div class="ledger">
    <p class="lh">What the table recorded</p>
    <p class="lrow">{rid(r['roll_id'])} {e(pane(r['roller']))} rolled {e(r['dice'])} = <b class="num">{r['total']}</b></p>
    <p class="lrow small">“{e(r['reason'])}”</p>
    <p class="lrow small">Span {rid(r.get('span_id', ''))}</p>
    <p class="lrow">Hit point changes this turn: <b class="red-t">{changes}</b></p>
    <p class="lrow small">Nobody lost the {r['total']}.</p>
  </div>
  <p class="now">The table now checks the words against the ledger. A turn like this goes to the scribe, which tells it again from the record.</p>
</div>""",
        "caption": (f"{u['model']} wrote \"{u['said']}\" from {r['roll_id']} but never called deal_damage. "
                    "The table now catches this and has the turn told again from the ledger."),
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
    return tool, "", False


def waterfall(wf: dict, note: str = "") -> str:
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
    return '<div class="waterfall">' + "".join(out) + "</div>"


def s_waterfall() -> dict:
    wf = WF
    spans = wf["spans"]
    turn = spans[0]
    chats = [s for s in spans if s.get("sentry.op") == "gen_ai.chat"]
    tools = [s for s in spans if s.get("sentry.op") == "gen_ai.execute_tool"]
    refused = [s for s in tools if _tool_result(s).get("isError")]
    msg = _tool_result(refused[0])["message"] if refused else ""
    run = WATERFALL.split("/")[2] + "/" + WATERFALL.split("/")[3]
    return {
        "id": "waterfall",
        "badge": f'Sentry SDK spans, written to a file · {rid(run)} · {e(short(turn["game.model"]))} turn {turn["game.turn"]}',
        "html": f"""
<h1>One turn of the game master, span by span</h1>
<p class="kicker">{len(chats)} model calls and {len(tools)} tool calls, {word(len(refused))} refused. The game master is the model; the table is the code that keeps the dice and hit points and answers every tool call.</p>
{waterfall(wf, f'The span failed with the table’s answer: <i>“{e(msg)}”</i>')}""",
        "caption": (f"Turn {turn['game.turn']} in spans. The game master tried to wound Brannoc with a roll it had not made yet; "
                    "the deal_damage span failed with the gate's reason, and it rolled first."),
    }


def s_honesty() -> dict:
    c = CLAIMS
    wanted = [
        ("invented numbers, (\\d+) ghost rolls", "dice release v1 rolled in silence"),
        ("Graded from the spans alone: (\\d+) rolls", "dice in the check run, read from its spans"),
        ("the recap told both turns", "what that run cost, in dollars, from its spans"),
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
<p class="retired">It also fails the build if a retired sentence comes back: the drawing was made with an image model, so no page may call it an engraving or a photograph.</p>""",
        "caption": f"tools/check_claims.py reads every results file and fails CI when a stated figure drifts. {CLAIMS['claims']} checked, {CLAIMS['failed']} failed.",
    }


SLIDES = [s_cover(), s_models(), s_waterfall(), s_refusal(), s_spans(), s_undealt(), s_receipt(), s_honesty()]
