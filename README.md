# Glasscreen

An AI game master for a tabletop group, on open-weight models, traced with Sentry Agent Tracing.
Game masters roll behind a screen. This one's screen is glass: every die it narrates links to the
Sentry span that rolled it, and a turn that states a roll no tool made is caught.

Built for the DEV Sentry Agent Tracing Challenge (December 2026).

## How to run it

Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/JonathanSolvesProblems/glasscreen
cd glasscreen
uv venv .venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env        # add NEBIUS_API_KEY; add SENTRY_DSN to trace
.venv/bin/python -m pytest tests -q
.venv/bin/python -m eval.run_scenarios --release v1 --models openai/gpt-oss-120b --seeds 1 --turns 5
```

On Windows use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

## What is in here

| Path | What it is |
|---|---|
| `glasscreen/gm_agent.py` | The game master (OpenAI Agents SDK) and the NPC voice it calls as a tool |
| `glasscreen/tools/game_tools.py` | The table's tools: `roll_dice`, `change_hp`, `give_item`, `take_item`, `party_status` |
| `glasscreen/telemetry.py` | Sentry setup, and Nebius's published prices written as Sentry cost attributes |
| `glasscreen/fudge.py` | Finds dice results the narration states that no roll produced |
| `scenarios/salt_stair.json` | The pre-registered 24-turn scenario, with which turns the rules say must be rolled |
| `eval/run_scenarios.py` | Runs the scenario across models and dice seeds, one traced session each |

## What it cannot do

It cannot stop a model from deciding an outcome in prose. It can only show, from the trace, whether a tool rolled for it.
