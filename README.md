# Glasscreen

An AI game master for a tabletop group, on open-weight models, traced with Sentry Agent Tracing.
Game masters roll behind a screen. This one's screen is glass: every die links to the Sentry span
that rolled it, and the audit reads the traces for what the game master did, not only what it said.

Built for the DEV Sentry Agent Tracing Challenge (December 2026).

Play it, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com). The recorded silent turn is at [/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html), the same turn played by release v2 at [/replay.html#v2](https://glasscreen.jonathansolvesproblems.com/replay.html#v2), and a release v2 turn the scribe told in full, 11 dice after the game master ran out of calls, at [/replay.html#told](https://glasscreen.jonathansolvesproblems.com/replay.html#told).

Watch it: the 90-second demo on [YouTube](https://www.youtube.com/watch?v=2SkXuvW4XO8), and a 45-second [Short](https://www.youtube.com/shorts/3Cgtfpf2D1M).

The challenge entry, on DEV: [My AI game master rolled 13 dice and told the player nothing. Sentry kept every roll.](https://dev.to/jonathansolvesstuff/my-ai-game-master-rolled-13-dice-and-told-the-player-nothing-sentry-kept-every-roll-1g81)

The story of the build, on my site: [Glasscreen: my AI game master rolled 13 dice and told the player nothing](https://jonathansolvesproblems.com/blog/glasscreen-ai-game-master-sentry-agent-tracing/).

[![The demo video: 13 dice rolled, player saw none](https://i.ytimg.com/vi/2SkXuvW4XO8/maxresdefault.jpg)](https://www.youtube.com/watch?v=2SkXuvW4XO8)

## How to run it

Python 3.12 and [uv](https://docs.astral.sh/uv/). The tests, the claims check and the replay need no key. A
[Nebius](https://tokenfactory.nebius.com/) key plays the models; a Sentry DSN is optional.

The commands are written for macOS and Linux. On Windows, put `.venv/Scripts/python.exe` where they say
`.venv/bin/python` (that form works in Git Bash and PowerShell; cmd needs `.venv\Scripts\python.exe`), and
`.venv/Scripts/pip-audit.exe` for `.venv/bin/pip-audit`. In cmd, `copy` replaces `cp`. A `NEBIUS_API_KEY` already set in
your environment wins over the empty line in `.env`, so "no key needed" means no key in either place.

```bash
git clone https://github.com/JonathanSolvesProblems/glasscreen
cd glasscreen
uv venv .venv --python 3.12
uv pip install --python .venv -r requirements.txt
cp .env.example .env        # add NEBIUS_API_KEY to play; add SENTRY_DSN to send traces to Sentry

# no key needed (the first test run can take a minute while Python compiles the packages; later runs take seconds)
.venv/bin/python -m pytest tests -q
.venv/bin/python tools/check_claims.py      # every figure in the post and the docs, recomputed from the results files

# the live table, locally, at http://127.0.0.1:8000/ (without NEBIUS_API_KEY it says it cannot play a turn; the replay works)
# if port 8000 is taken (on Windows: "WinError 10013"), add --port 8765. /api/health answers "tracing": null without a
# SENTRY_DSN and "model_key": false without NEBIUS_API_KEY. A die's "Read it back from Sentry" button needs SENTRY_ORG and
# SENTRY_AUTH_TOKEN; without them it says this server has no read access to Sentry. On the live site it works.
.venv/bin/python -m uvicorn glasscreen.web:app

# needs NEBIUS_API_KEY: eight turns of the scenario on one model, v1 (as first built) and v2 (the fix)
.venv/bin/python -m eval.run_scenarios --release v1 --models openai/gpt-oss-120b --seeds 1 --turns 8
.venv/bin/python -m eval.run_scenarios --release v2 --models openai/gpt-oss-120b --seeds 1 --turns 8

# needs NEBIUS_API_KEY, no Sentry account: keep the SDK's spans in a file, then grade the run from the spans alone
# (PowerShell: $env:GLASSCREEN_SPAN_DUMP="spans.jsonl" on its own line first)
GLASSCREEN_SPAN_DUMP=spans.jsonl .venv/bin/python -m eval.run_scenarios --release v1 --models openai/gpt-oss-120b --seeds 1 --turns 8
.venv/bin/python -m eval.grade_traces --jsonl spans.jsonl

# known vulnerabilities in the installed packages (a uv venv has no pip of its own)
uv pip install --python .venv pip-audit
.venv/bin/pip-audit -r requirements.txt
```

The public table runs on Vercel from `api/index.py`. `sh tools/deploy.sh` deploys the last commit from a `git archive` export, so nothing untracked is uploaded. It needs `NEBIUS_API_KEY`, `GLASSCREEN_SECRET` and, for traces, the spend cap and the receipts' readback, `SENTRY_DSN`, `SENTRY_ORG` and a read-only `SENTRY_AUTH_TOKEN`. `GLASSCREEN_DAILY_USD` caps a day's model spend, read from Sentry. On Vercel the cap fails closed: when Sentry's figure cannot be read, the table starts no new turn, and every turn in flight holds back a worst-case cost until it ends. A Vercel firewall rule allows 8 turns a minute per address. From the server, Sentry only traces `POST /api/turn` and the game turns themselves, so a stranger's page loads and 404s spend no span quota.

## Preview

The demo in eight stills, every figure read from the results files ([`preview/`](preview/), captions in [`preview/captions.md`](preview/captions.md)).

<!-- preview:start, written by devpost/slides/build.py from preview/captions.md -->
| | |
|---|---|
| ![My AI game master rolled thirteen dice and told the player nothing](preview/1-cover.png)<br>Turn 7 of a recorded game: the game master rolled thirteen dice, made fifteen model calls and sent an empty reply. Each red die is one. | ![Fifteen model calls in ten seconds and the reply to the player was empty](preview/2-waterfall.png)<br>Turn 7 in Sentry: 15 model calls, 14 tool calls, 13 dice, input growing from 3,577 to 5,710 tokens a call, and an empty reply. |
| ![Why a turn went silent: the roll was in the reasoning](preview/3-why.png)<br>Six later games, 8 silent turns: all 8 ended on finish reason stop, and 7 wrote the next roll in the reasoning instead of calling roll_dice. | ![The table refused 20 damage paid with a to-hit roll](preview/4-refusal.png)<br>Qwen3-30B tried to deal 20 damage to Wisp with the d20 that only decided the hit. The gate refused; it rolled 1d8+1 for 8 and Wisp lived. |
| ![Release v1 rolled 69 dice the player never heard about and release v2 rolled 7](preview/5-models.png)<br>Same five models, same 24 turns. v1: 69 dice rolled in turns with no reply, 38 hit points with no die. v2: 7 and 0, the 7 from two provider failures. | ![Without Sentry’s spans the 69 dice read as eight empty replies](preview/6-sponsor-off.png)<br>Sentry off: v1's 69 dice in turns with no reply read as 8 empty replies, and its 38 unpaid hit points as ordinary narration that never states the amount. |
| ![Every die opens to the Sentry span that recorded it](preview/7-receipt.png)<br>Release v1's silent turn 7 on the live replay page. The last die before the empty reply, never told to the player, and the span the page read back from Sentry when asked. | ![A script rechecks every figure in the write-up on each push](preview/8-honesty.png)<br>tools/check_claims.py reads every results file and fails CI when a stated figure drifts. 389 checked, 0 failed. |
<!-- preview:end -->

## Releases

- **v1** is the game master as first built: a careful prompt ("ALWAYS use the roll_dice tool for every
  roll ... Never invent a roll result"), five table tools, and `change_hp` that takes any amount.
- **v2** is the fix, one mechanism per failure the v1 traces showed. Each can be switched off by name for
  the ablation, e.g. `--release v2-no-gate`:

| Mechanism | What it does |
|---|---|
| `gate` | `deal_damage` and `heal` take a `roll_id`, never an amount. The table refuses a roll that does not exist, is from an earlier turn, is a d20, or has already paid for a hit, and each refusal is a Sentry issue grouped by kind. |
| `recap` | A turn the game master never finished (step cap, cut-off reply, empty answer) is told by a Scribe agent with no tools, from the rolls already made. The turn is never re-run: re-running a turn until it goes well is rerolling. |
| `check` | Narration that states a number no roll made this turn is rewritten by the Scribe from the ledger. |
| `decide` | The first step of every turn must be a tool call: `roll_dice`, or `no_roll_needed` with a reason. |
| `compact` | History keeps the last eight turns' words, not every tool call ever made. |

## What is in here

| Path | What it is |
|---|---|
| `glasscreen/gm_agent.py` | The game master (OpenAI Agents SDK), the NPC voice it calls as a tool, the Scribe, and the release switches |
| `glasscreen/tools/game_tools.py` | The table's tools; the v2 gate lives in `deal_damage` and `heal` |
| `glasscreen/session.py` | One player turn: one Sentry trace, the recap and rewrite paths |
| `glasscreen/dice.py` | Dice and the ledger; every roll keeps the id of the Sentry span that recorded it |
| `glasscreen/audit.py` | Checks actions against dice: hit points no die paid for, one roll spent twice, rolls the players were never told |
| `glasscreen/fudge.py` | Checks words against dice: numbers the narration presents as rolls that no roll made |
| `glasscreen/telemetry.py` | Sentry setup; Nebius's published prices written as Sentry cost attributes; each chat span's finish reason and reasoning, which the Agents integration leaves off; the local span capture |
| `glasscreen/web.py` | The live table: signed state, keyed dice, caps, and `/api/span`, which reads one die's span back from Sentry |
| `scenarios/salt_stair.json` | The pre-registered 24-turn scenario, with which turns the rules say must be rolled |
| `eval/run_scenarios.py` | Runs the scenario across models and dice seeds, one traced session each |
| `eval/grade_traces.py` | Grades sessions from spans alone |
| `eval/from_sentry.py` | The grade's source: every turn's spans, read back through Sentry's API |
| `tools/resend_last_call.py` | Rebuilds turn 7's last model call from the request Sentry kept on its span and sends it to the same model again (answers in `results/turn7_last_call.json`) |
| `tools/finish_reasons.py` | Asks Sentry how many of the record's chat spans carry a finish reason |
| `tools/silent_turns.py` | Reads back from Sentry the last model call of every turn that sent an empty reply, with its finish reason and reasoning (`results/silent_turns.json`) |
| `tools/check_claims.py` | Recomputes every figure in the post, this README and the pages from the run files, and fails when one drifts |
| `devpost/slides/` | The gallery slides, built from the results files by `build.py`, which also writes `preview/` and this README's Preview table |

## What it cannot do

It cannot stop a model from deciding an outcome in prose. The gate makes hit points follow the dice, and
the audit shows, from the trace, whether a tool rolled for what the narration says; neither can judge
whether a roll was the right one to ask for.
