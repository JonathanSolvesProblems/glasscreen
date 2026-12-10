# Sources

Every figure in the post and on the slides, and where it comes from. `tools/check_claims.py`
recomputes each one from the file named here and fails the build when the post disagrees.

## Measurements this build made

| Figure in the post | File | How it is computed |
|---|---|---|
| twelve dice for four creatures (turn 7) | `public/replay.json`, from `results/runs/v1/20261210T003055Z/gpt-oss-120b__s1.json` | rolls of turn 7, and their distinct rollers |
| 140 dice rolled in silence, release v1 | `results/runs/v1/20261210T003055Z/regraded.json` | sum of `ghost_rolls` over the 10 sessions |
| 77 of them by gpt-oss-120b | same | the same sum, gpt-oss-120b sessions only |
| 34 hit points no die paid for | same | sum of `unbacked_hp` |
| a 22-point wound, a fighter with 12 hit points | `results/runs/v2/20261210T004238Z/GLM-5.3-Flash__s1.json`, turn 11 | the refused roll's total, and Brannoc's hit points before the turn's change |
| my runner said 0, the spans said 27, in four turns | `results/runs/v2/20261210T010209Z/summary.json` and `graded_from_spans.json` | `ghost_rolls` from each, and `ghost_turns` from the spans |
| 86 dice, 0 rolled in silence, 48 turns, $0.83 | `results/runs/v2/20261210T011136Z/graded_from_spans.json` | `rolls`, `ghost_rolls`, `turns`, `cost_usd` |
| 1,852 to 4,118 input tokens over 11 model calls | `results/runs/v2/20261210T010209Z/waterfall/salt_stair-v2-gpt-oss-120b-s5-20261210T010209Z__t7.json` | `gen_ai.usage.input_tokens` of the first and last chat span |
| "His dagger bites deep, dealing 6 damage." | `results/runs/v2/20261210T010209Z/Qwen3-30B-A3B-Instruct-2507__s5.json`, turn 3 | the narration, verbatim; roll `r8` and an empty `hp_events` |

None of these runs was sent to Sentry: the v1 and first v2 pilots were not traced, and the
later ones were graded from the spans the Sentry SDK wrote to a file (`GLASSCREEN_SPAN_DUMP`).
The published figures will come from traced runs read back from Sentry with
`eval/from_sentry.py`, and this table will name those files instead.

## Limits set in the code

| Figure | Where |
|---|---|
| fifteen model calls per turn | `MAX_AGENT_STEPS` in `glasscreen/session.py` |
| a 2,000-token budget per model call | `ModelSettings(max_tokens=2000)` in `glasscreen/gm_agent.py` |
| 90 seconds per turn on the live table | `TURN_SECONDS` in `glasscreen/web.py` |

## Outside sources

| What | Source | Read on |
|---|---|---|
| Nebius per-token prices, used for the cost on every chat span | https://api.tokenfactory.nebius.com/v1/models?verbose=true, saved as `data/nebius_prices.json` | 9 Dec 2026 |

No outside voice is quoted in the post yet. One that is will be listed here with its link and
date before the post goes out.
