# Sources

Where the figures in the post, the slides, the demo script and the live page come from. The complete list, one line per figure with the file it is recomputed from, is `tools/check_claims.py`; run it and it prints every figure beside its data, and fails when one drifts. This page names the files behind the main ones.

## The record runs (graded from Sentry)

The two pre-registered runs, tagged `eval-freeze` before the first game: five models, seeds 7, 8 and 9, 24 scripted turns each, read back through Sentry's API by `eval/from_sentry.py`.

| Figure | File | How it is computed |
|---|---|---|
| 13 dice in turn 7, 15 model calls, 71,869 input tokens | `results/runs/v1/20261210T153831Z/graded_from_sentry.json` | gpt-oss-120b, seed 7, turn 7: `rolls`, `chat_spans`, `input_tokens` |
| 720 turns, 6 of 10 outcomes passed, 4 missed | `results/expected_vs_found.json` | the score against `results/preregistered.json` |
| v1: 69 dice rolled in silence, in 4 of 15 games; 38 hit points with no die, in 7 games | `results/runs/v1/20261210T153831Z/graded_from_sentry.json` | `ghost_rolls`, `unbacked_hp`, summed over sessions |
| v2: 0 hit points with no die, 6 refusals, 7 dice in silence in 2 turns | `results/runs/v2/20261210T154801Z/graded_from_sentry.json` | `unbacked_hp`, `gate_blocks`, `ghost_rolls`, `ghost_turns` |
| What the transcript alone shows (8 empty replies, 0 of 7 turns stating the amount) | `results/transcript_only.json` | the same turns read from the player's line and the reply only |
| v2's 360 turns: 312, 17, 9, 18, 4 by how they were told | `devpost/sentry/turns_by_recovered.json` | Sentry's spans query grouped by release and `game.recovered`, checked against the graded files |
| $5.58 in all, Kimi-K3 $4.46 on 22% of input tokens | both `graded_from_sentry.json` files | `cost_usd` and `input_tokens` per session |
| The refusal of 20 damage paid with `r58` | `results/runs/v2/20261210T154801Z/Qwen3-30B-A3B-Instruct-2507__s7.json`, turn 17 | the gate block, the roll that paid instead, Wisp's hit points before and after |
| The words check catches 5 of 15 stated contradictions | `eval/labels/score.json`, `eval/labels/adjudication.json` | a blind labelled sample of 100 turns |
| Deaths told without a name: 4 caught, 2 false alarms, about 1 in 20 missed | `eval/labels_falls/score.json` | a fresh blind sample |

The earlier pilot runs (`results/runs/v1/20261210T003055Z` and the first v2 runs) set the story and are kept in `results/README.md`; no figure in the post comes from them.

## Limits set in the code

| Figure | Where |
|---|---|
| fifteen model calls per turn | `MAX_AGENT_STEPS` in `glasscreen/session.py` |
| the last eight turns' words kept in v2 | `COMPACT_TURNS` in `glasscreen/session.py` |
| 90 seconds per turn on the live table | `TURN_SECONDS` in `glasscreen/web.py` |
| 40 turns per table, 280 characters per move | `MAX_TURNS`, `MAX_CHARS` in `glasscreen/web.py` |
| 8 moves a minute per address | the Vercel firewall rule, as its API returned it: `tools/firewall.json` |

## Outside sources

| What | Source | Read on |
|---|---|---|
| Nebius per-token prices, used for the cost on every chat span | https://api.tokenfactory.nebius.com/v1/models?verbose=true, saved as `data/nebius_prices.json` | 9 Dec 2026 |
| "I noticed that none of the "dice rolls" that ChatGPT fed me actually failed: all were successes." | Matt Evans, "I played Dungeons & Dragons with ChatGPT, and it was far better than I expected", TechRadar, 5 May 2025: https://www.techradar.com/computing/artificial-intelligence/i-played-dungeons-and-dragons-with-chatgpt-and-it-was-far-better-than-i-expected | 13 Dec 2026 |
