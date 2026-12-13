---
title: An AI game master rolled 13 dice and told the player nothing. Sentry kept every roll.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave. The player types "Keep going until the fight is over. What happens?" and waits. The reply is empty.

Behind the screen, the AI game master rolled thirteen dice for four creatures and made 15 model calls. The player was told none of it. In the chat log it is one empty turn. In Sentry it is a trace with 15 `gen_ai.chat` spans and a `roll_dice` span for each of the 13 dice.

That is turn 7 of a recorded game (gpt-oss-120b on Nebius, seed 7, scripted player lines). Glasscreen is what I built so that a turn like it cannot happen out of sight.

## What I Built

Glasscreen is an AI game master whose screen is made of glass. A game master's screen hides the rolls. This one shows every die, standing in the pane of whoever rolled it, and each die opens to the Sentry span that recorded it.

It is for groups with no game master who play with an AI one and want to know the dice were real.

- **The game master** is an open-weight model on Nebius, run by the OpenAI Agents SDK. Each turn it decides what to roll, for whom and why. It can hand a character's lines to a second agent, NPC Voice (the `voice_npc` tool), and it has small tools such as `give_item` and `no_roll_needed`, which records that a move needs no roll. In release v1 it changed hit points with `change_hp`, by any amount. In release v2 it has `deal_damage` and `heal`, which take a roll id instead of an amount.
- **The table** keeps its own ledger and refuses a change no die paid for: an unknown roll, an old roll, a to-hit d20 used as damage, or a roll spent twice.
- **The check** reads the narration against the ledger. When the words disagree with the table, a second model, the scribe, tells the turn again from the record. If the scribe's version fails too, the table prints its ledger.
- **The recap** tells any turn the game master ended without telling (the step limit, an empty reply, a provider error) from the dice it rolled.

![My AI game master rolled thirteen dice and told the player nothing; each red die on the glass screen is one](devpost/slides/out/01-cover.png)

## Demo

- Play the table, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com)
- The turn above, every die openable to its span and trace id, with a button that reads the span back from Sentry: [glasscreen.jonathansolvesproblems.com/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html)
- Video: PENDING

## Code

[github.com/JonathanSolvesProblems/glasscreen](https://github.com/JonathanSolvesProblems/glasscreen), MIT. `results/README.md` lists every run, every miss and why.

## How I Traced My Agent with Sentry

Every die on the table opens to the Sentry span that recorded it. My Sentry project is private, so the die's record has a button that asks Sentry's API for that one span and prints what came back: the tool, its status, its arguments and its result. A player can check a die against Sentry's copy without an account.

![Every die on the table opens to the Sentry span that recorded it](devpost/slides/out/06-receipt.png)

- **SDK:** `sentry-sdk` with its OpenAI Agents integration. That gives an `invoke_agent` span for the game master, a `gen_ai.chat` span per model call with its tokens, and an `execute_tool` span per tool call with its arguments and result.
- **My own span:** each turn runs inside a `game.turn` span carrying the session, the turn, `game.rolls`, `game.gate_blocks`, `game.recovered` (whether the scribe or the ledger told the turn) and the narration the player saw. Grouped by release and `game.recovered` in Sentry, v2's 360 turns split into 312 told as the game master wrote them, 17 told by the scribe from the dice after the game master stopped without telling, 9 rewritten after the check, 18 printed from the ledger, and 4 whose code raised before the attribute was set. v1 has no recovery: 359 turns, and 1 that raised.
- **Cost:** Sentry prices a chat span by its model name, and Nebius's open-weight names came out at $0. A `before_send_span` hook writes Sentry's cost attributes on every chat span from Nebius's published per-token prices.
- **Refusals are errors:** a refused `deal_damage` returns `isError` with a category, `isRetryable: false` and the table's reason, so its span fails in the trace with the reason on it.
- **Conversations:** one game is one conversation id, so a whole session reads as one thread.
- **The grade reads Sentry, not my logs.** `eval/from_sentry.py` pulls every turn's spans through Sentry's API and grades them. My runner's own files are only compared against it.

![Turn 7 as Sentry holds it: fifteen model calls rolled thirteen dice and the player got nothing](devpost/slides/out/03-waterfall.png)
*Turn 7 in Sentry, one row per model call. Brannoc went from 17 hit points to 13 in it, and two damage rolls, a 4 against Wisp and a 1 against a goblin, were rolled and never taken off anyone's hit points.*

## What the Traces Showed

I wrote the test down before playing it: five open-weight models, the same 24 scripted turns of one adventure, three seeds no earlier run had used, release v1 (no gate, no recap) and release v2, and ten expected outcomes. All of it was committed and tagged `eval-freeze` before the first game. That came to 720 turns, graded only from Sentry's spans. 6 of the 10 outcomes passed. The 4 misses are in the list below.

1. **Dice rolled in silence.** Release v1 rolled 69 dice in turns where the player was told nothing, in 4 of its 15 games. gpt-oss-120b rolled 38 of them, and GLM-5.3-Flash rolled 31 in two turns that hit the 15-call limit. Release v2 tells those turns from the ledger, and it still rolled 7 in silence, in two turns where Nebius failed partway (a 529 "System is overloaded" and a timeout). I expected 0, so that is a miss. It is fixed since, with a test that reproduces both turns.
2. **Hit points no die paid for.** Release v1 took 38, in 7 of 15 games. Release v2 took 0. The table refused six changes, and each refusal is a failed span carrying the reason the model read. Qwen3-30B tried to take 20 hit points from Wisp, who had 12, by paying with `r58`: the d20 that only decided whether Grisk's club hit. The table answered "r58 is a d20 (attack on Wisp); it decides whether a hit lands, it is not damage." Qwen rolled the club's 1d8+1, got 8, and Wisp went from 12 to 4.
3. **What the chat log alone shows.** Here is what the transcript (the player's line and the reply they were shown) holds of what the spans found:

   | Found in Sentry's spans | What the transcript shows |
   |---|---|
   | v1: 8 turns that told the player nothing, with 69 dice rolled and 62 hit points moved in them | 8 empty replies, no dice, no hit points |
   | v1: 38 hit points taken with no die behind them, in 7 turns | 7 turns of ordinary narration; 0 of them state the amount |

4. **My runner lost 5 trace ids, and Sentry still had the turns.** My eval runner saved 5 of the 720 turns with no trace id, and they were exactly the turns whose code raised. The grade asks Sentry for every `game.turn` span in each game, so it graded those turns anyway, and that is the only reason the v2 dice in item 1 were found.
5. **My words check was blind to one model.** It first scored v2 at 0 contradictions. Then I found Qwen3-30B telling the player "Brannoc's HP drops to 10" while the table had him at 18 of 18: the check could not read hit points written unit first, as an arrow, or as a dice line. Fixed and regraded, the count was 26 contradictions, all from Qwen3-30B; v1 has 6 because its narration rarely states hit points at all. Then a separate model labelled 100 turns blind. The check raised no false alarm but caught only 5 of the 15 contradictions the words state, so those counts are floors. The dice in silence and the hit points with no die come from the table and the spans, so they are exact.
6. **Tokens, cost and time.** Release v1 read 8,471,408 input tokens for $2.94, and release v2 read 3,299,910 for $2.64. Release v2 keeps only the last eight turns' words in its history, where v1 keeps every tool call ever made. I have not run v2 without that, so I do not claim the whole drop for it. The checks cost time: the median turn took 4.9 seconds in v1 and 8.0 in v2, with a 95th percentile of 16.4 and 33.9 seconds, read from the turn spans.

The other two misses are in my predictions for v1, not in the table: v1 failed less than I expected. Dice in silence showed up in 4 games, where I expected 5 or more. Contradictions came to 6, where I expected 20 or more. I set that expectation from a pilot run, before a prompt change that took hit point lists out of v1's narration.

![Six of the ten outcomes I wrote down before the first game held](devpost/slides/out/07-scorecard.png)

![Release v1 rolled 69 dice the player never heard about and release v2 rolled 7, all from DeepSeek-V4.1-Flash](devpost/slides/out/04-models.png)

## Traces and Screenshots

From the Sentry project, environment `eval`, holding the two record runs.

![Sentry's Agents page for the record runs: estimated cost, agent runs, tool calls and the list of games](devpost/sentry/agents.png)
*The Agents page. The game master ran 720 times, once per turn, and NPC Voice is the agent it hands a character's lines to. The $5.58 comes from the cost attributes my hook writes from Nebius's prices, and it is the same total my grade sums from the spans through Sentry's API.*

![Sentry's Explore page: every turn span of the record runs, grouped by release and game.recovered](devpost/sentry/explore-recovered.png)
*Explore, with every `game.turn` span grouped by release and my `game.recovered` attribute. This is where the split under "My own span" comes from. "(no value)" is a turn whose code raised before the attribute was set.*

![Turn 7 in Sentry's Agent Activity: the dice the model rolled, then a last model call with no output](devpost/sentry/empty-output-t7.png)
*Turn 7, Agent Activity. Each die is listed with the reason the model gave for it. The last model call read 5.7K tokens and Sentry has no output for it: that call is the empty reply the player got.*

![Sentry's Conversations view of the same game: turn 7 is the player's line and then the next turn](devpost/sentry/conversation-t7.png)
*The Conversations view, one game as one thread. Under turn 7 (trace 516501e9) there is the player's line and nothing else, which is what the player saw. The dice are in the trace.*

![The refused deal_damage in Sentry: a failed tool span whose output is the table's reason, linked to its issue](devpost/sentry/refusal-output.png)
*The refusal from the list above, in the trace of Qwen3-30B's turn 17. The `deal_damage` span failed, its output is the table's reason, and it links to the issue "Gate refused deal_damage: d20_as_amount". Below it are the club's 1d8+1 and the `deal_damage` that paid with it.*

![Sentry's Issues list: refusals named for their gate, and narration that disagreed with the table](devpost/sentry/issues.png)
*Issues. Each refusal is an issue named for its gate (`unknown_roll`, `d20_as_amount`, `roll_reused`, `old_roll`), and so is each turn where the in-game check caught the narration disagreeing with the table, for the game master and for the scribe. Those events are catches: each of those turns went to the scribe or the ledger instead of the player. The 26 contradictions in item 5 are the ones the check missed, found later by the regrade.*

![The table refused 20 damage paid with a to-hit roll](devpost/slides/out/02-refusal.png)

## Bonus

- **Broken tool calls:** the table's refusals, as failed `execute_tool` spans with a structured reason the model reads and acts on, 6 of them in release v2. Sentry also caught a model calling a tool that does not exist, `roll_dice<|channel|>commentary`, with its own channel token written into the tool name. On the live table the same token family reached a player: gpt-oss began a narration with `<|message|>`. The table strips those now and counts them on the turn span as `game.channel_tokens`.
- **Wasted tokens:** v1 sends every tool call it has made back with each model call, which is most of the gap in item 6. Turn 7 above read 71,869 input tokens to send an empty reply. And Sentry's cost per model shows where the money went: Kimi-K3 cost $4.46 of the $5.58, on 22% of the input tokens.
- **Conversations:** one game, one conversation id, so the record runs are 30 conversations of 24 turns each, shown above.

## What it cannot do

- The table checks that a die paid for a change, and only once. It does not check that the die hit the right creature: GLM-5.3-Flash dealt a goblin's own blade roll to the goblin, then narrated it falling dead.
- The words check finds about one contradiction in three. A turn it misses reaches the player as the model wrote it.
- A death told without a name ("the goblin crumples") used to pass every check, and the live table now reads those too. On a fresh blind sample it caught 4 and raised 2 false alarms, and a death said as "Grisk is gone" still gets through in about 1 turn in 20 where no creature fell.
- Every graded game here is scripted. No group has played a whole session with it yet.
- Every figure in this post is recomputed from the run files by `tools/check_claims.py`, and the build fails when one drifts from the data.

## Check it yourself

- Five minutes: open the replay, open any die, read its span back from Sentry and match it to the session file. Then play one turn on the table.
- The pre-registered test and its score: `results/preregistered.json`, `results/expected_vs_found.json`. The grade that reads the spans through Sentry's API: `eval/from_sentry.py`.
- The blind samples and my reading of each disagreement: `eval/labels/` for the checks, `eval/labels_falls/` for the rule on deaths told without a name.

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
