---
title: My AI game master rolled 13 dice and told the player nothing. Now every die opens to its Sentry span.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave, in one of my scripted test games. The player's line is "Keep going until the fight is over. What happens?" The reply is empty.

Behind the screen, the AI game master rolled thirteen dice for four creatures and made 15 model calls, the most a turn allows. The last call wrote 37 tokens, none of them words and none a tool call. The Agents SDK took that as the turn's answer, so the player got nothing, and since nothing raised, the trace says "Issues 0". In the chat log it's one empty turn. In Sentry it's a trace with 15 `gen_ai.chat` spans and a `roll_dice` span for each of the 13 dice.

![Turn 7 in Sentry's Agent Activity: the dice the model rolled, then a last model call with no output](devpost/sentry/post/empty-output-t7.png)
*Turn 7 in Sentry's Agent Activity, each die with the model's reason for it. The last model call, ringed, wrote 37 tokens and has no output: that's the empty reply.*

![Turn 7 as Sentry holds it: fifteen model calls rolled thirteen dice and the player got nothing](devpost/slides/out/03-waterfall.png)
*The same trace, redrawn from Sentry's spans API, one row per model call.*

A game master's screen hides the rolls. So I built Glasscreen, whose screen is glass: every die stands in the pane of whoever rolled it, and opens to the Sentry span that recorded it. Across 720 traced turns, the second release took 0 hit points no die paid for, down from 38, and rolled 7 dice the player never heard about, down from 69.

## What I Built

It's for groups with no game master who play with an AI one. Matt Evans tried that for [TechRadar in May 2025](https://www.techradar.com/computing/artificial-intelligence/i-played-dungeons-and-dragons-with-chatgpt-and-it-was-far-better-than-i-expected) and noticed that "none of the 'dice rolls' that ChatGPT fed me actually failed". Asked, ChatGPT said it was "picking a number between 1 and 20 using a simulated process that's designed to appear fair, but is ultimately driven by the same model that generates text." Here a die is a function call, and Sentry keeps its own copy of what it returned. Sentry can't prove a die is fair. What it shows is that the number on the table is the one the code rolled, kept outside my game.

The game master is an open-weight model on Nebius, run by the OpenAI Agents SDK. Each turn it decides what to roll, for whom and why, and it can hand a character's lines to a second agent, NPC Voice. In release v1 it changed hit points with `change_hp`, by any amount. In release v2, `deal_damage` and `heal` take a roll id instead, and the table refuses an unknown roll, an old one, a to-hit d20 used as damage, or a roll spent twice. The table keeps the ledger: every die, and every hit point change with the roll that paid for it.

v2 also reads the narration against the ledger (the narration check). When the words disagree with the table, or the game master stops short, a third agent, the scribe, retells the turn from the ledger. If its version fails the same check, the table prints the ledger itself.

## Demo

- Play the table, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com)
- Turn 7 on the replay, every die readable back from Sentry: [glasscreen.jonathansolvesproblems.com/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html), and the same turn in release v2 [one click over](https://glasscreen.jonathansolvesproblems.com/replay.html#v2).
- Video: PENDING

## Code

[github.com/JonathanSolvesProblems/glasscreen](https://github.com/JonathanSolvesProblems/glasscreen), MIT. `results/README.md` lists every run, every miss and why.

## How I Traced My Agent with Sentry

My Sentry project is private, so each die's record has a button. Press it and my server fetches that one span from Sentry with a read-only token, and the page prints Sentry's copy of the call. Anyone can check a die without an account.

![Every die opens to the Sentry span that recorded it](devpost/slides/out/06-receipt.png)
*Die r25, the last of turn 7 before the empty reply, read back from Sentry on the live replay page.*

The `sentry-sdk` OpenAI Agents integration gives an `invoke_agent` span per agent run, a `gen_ai.chat` span per model call with its tokens, and an `execute_tool` span per tool call with its arguments and result. On top of that:

- Each turn runs inside my own `game.turn` span with the session, the turn, `game.rolls`, `game.gate_blocks`, the narration the player saw, and `game.recovered`, which says who finished the turn.
- A refused `deal_damage` returns `isError` with a category, `isRetryable: false` and the table's reason, so its span fails with the reason on it and opens an issue named for the rule it broke.
- Sentry prices a chat span by its model name, and Nebius's open-weight names came out at $0. A `before_send_span` hook writes the cost attributes from Nebius's published prices, cached input at the cached rate.
- The grade reads Sentry's copy: `eval/from_sentry.py` pulls every turn's spans through Sentry's API, and my runner's own files are only compared against it. My runner saved 5 of the 720 turns with no trace id, exactly the turns whose code raised. The grade asks Sentry for every `game.turn` span, so it found them anyway.
- An empty reply now raises its own warning, "The game master sent an empty reply", so a turn like turn 7 shows up in Issues and not only in Explore. I added it after the record runs, so their issues don't have it.

Grouped by release and `game.recovered` in Explore, this is how release v2's 360 turns reached the player:

| `game.recovered` | How the turn reached the player | Turns |
|---|---|---|
| `no` | As the game master wrote it | 312 |
| `ledger` | The scribe's version failed the check too; the table printed its ledger | 18 |
| `recap` | The game master stopped short; the scribe retold it from the dice | 17 |
| `rewrite` | The check turned the game master's words down; the scribe's version passed | 9 |
| (no value) | A Nebius failure raised before the attribute was set | 4 |

Release v1 has no recovery: 359 turns as the game master wrote them, and 1 that raised.

![Sentry's Explore page: every turn span of the record runs, grouped by release and game.recovered](devpost/sentry/explore-recovered.png)
*Explore, every `game.turn` span of the record runs grouped by release and `game.recovered`. "(no value)" is a turn whose code raised before the attribute was set.*

## What the Traces Showed

| Graded from Sentry's spans, 360 turns each | Release v1 | Release v2 |
|---|---|---|
| Dice rolled in turns the player was told nothing of | 69 | 7 |
| Hit points no die paid for | 38 | 0 |
| Narration the table contradicts (v1's rarely states hit points) | 6 | 26 |
| Seconds per turn, median and 95th percentile | 4.9 and 16.4 | 8.0 and 33.9 |
| Input tokens and cost | 8,471,408 for $2.94 | 3,299,910 for $2.64 |

v2 is slower, since a turn can go through the check and the scribe, and it costs about the same. Its 26 contradictions are all Qwen3-30B (item 5).

I wrote the test down before playing it: five open-weight models, the same 24 scripted turns, three new seeds, both releases and ten expected outcomes, tagged `eval-freeze` before the first game. That came to 720 turns in two runs, one per release, which I call the record runs. 6 of the 10 outcomes passed, though two of those are one count held against two bars: v2 skipped a needed roll in 6 turns, under both my 9 and v1's 39. Two of the 4 misses are v1 failing less than I predicted. Dice in silence showed up in 4 games, where I expected 5 or more, and contradictions came to 6, where I expected 20 or more. I took that guess from a pilot run, before a prompt change took the hit point lists out of v1's narration. The other two misses are v2's, marked below.

![Six of the ten outcomes I wrote down before the first game held](devpost/slides/out/07-scorecard.png)

1. **Dice rolled in silence.** Release v1 rolled 69 dice in turns where the player was told nothing, in 4 of its 15 games. gpt-oss-120b rolled 38 of them, and GLM-5.3-Flash rolled 31 in two turns that hit the 15-call limit. Release v2 still rolled 7 in silence, in two DeepSeek turns where Nebius failed partway (a 529 "System is overloaded" and a timeout). I expected 0, so that's a miss. v2 now catches a provider error too and retells the turn, and a test replays both.

   ![Release v1 rolled 69 dice the player never heard about and release v2 rolled 7, all from DeepSeek-V4.1-Flash](devpost/slides/out/04-models.png)

2. **My check turned down a true sentence.** Turn 7 again, in release v2: same model, seed and line. The game master ran out of its 15 calls again, so the scribe retold the turn from the dice. Its telling was right, but my check turned it down for "dropping Grisk to 8 hit points". That was true after the first of two hits, and the check reads every figure against the end of the turn, when Grisk was at 2 of 14. So the player got the ledger, every die and every hit point change, instead of a story. Of the 41 times the check failed in the record run, that's the only true figure it turned down. I found that by reading each failure's figures against what the creature held before and after every change in its turn (`devpost/sentry/checks.json`, the events saved from Sentry).

   ![The same turn in release v2: fifteen model calls again, and the player got the ledger](devpost/slides/out/09-fix.png)
   *Turn 7 in release v2, redrawn from Sentry's spans API. Both versions of the turn are on the replay, each die readable back from Sentry.*

3. **Hit points no die paid for.** Release v1 took 38, in 7 of 15 games. Release v2 took 0. The table refused six changes. Qwen3-30B tried to take 20 hit points from Wisp, who had 12, by paying with `r58`, the d20 that only decided whether Grisk's club hit. The table answered "r58 is a d20 (attack on Wisp); it decides whether a hit lands, it is not damage." Qwen rolled the club's 1d8+1, got 8, and Wisp went from 12 to 4.

   ![The refused deal_damage in Sentry: a failed tool span whose output is the table's reason, linked to its issue](devpost/sentry/post/refusal-output.png)
   *That refusal in Sentry, ringed: the failed `deal_damage` span and the table's reason as its output. The 20 is r58's total, in the `roll_dice` result one row up. Below, the club's 1d8+1 and the `deal_damage` that paid with it. The issue card says "turn 23" because the issue holds both d20-as-damage refusals, and its line comes from the other one, in another game.*

4. **What the transcript can't show.** The transcript, the player's lines and the replies they saw, holds this much of it:

   | Found in Sentry's spans | What the transcript shows |
   |---|---|
   | v1: 8 turns that told the player nothing, with 69 dice rolled and 62 hit points moved in them | 8 empty replies, no dice, no hit points |
   | v1: 38 hit points taken with no die behind them, in 7 turns | 7 turns of ordinary narration; 0 of them state the amount |

   ![Sentry's Conversations view of the same game: turn 7 is the player's line and then the next turn](devpost/sentry/post/conversation-t7.png)
   *Conversations, one game as one thread. Under turn 7 (trace 516501e9) there's the player's line and no reply. Its 14 tool calls show up under turn 8, before the reply to "We search the bodies", and turn 8 made no tool call.*

5. **Contradictions.** Once the narration check could read more ways of writing hit points, the regrade found 26 contradictions that reached the player in v2, all from Qwen3-30B. I expected 0: that's v2's second miss. v1 has 6 because its narration rarely states hit points at all. A separate model labelled 100 turns blind: the check raised no false alarm in that sample but caught only 5 of the 15 contradictions, so those counts are floors. The dice and hit points come from the table and the spans, so they're exact.

6. **Tokens and time.** Release v1 read 8,471,408 input tokens for $2.94, 75% of them from Nebius's prompt cache, and release v2 read 3,299,910 for $2.64, 53% cached. v2 keeps only the last eight turns' words in its history, where v1 keeps every tool call, so I don't credit the gate with the drop. Cost fell less than tokens because cached input is cheap and v2 wrote 72% more output. The checks cost time: the median turn took 4.9 seconds in v1 and 8.0 in v2, with a 95th percentile of 16.4 and 33.9 seconds.

   ![Sentry's Agents page for the record runs: estimated cost by model and agent runs by agent](devpost/sentry/post/agents.png)
   *The Agents page. The game master ran 720 times, once per turn. The $5.58 comes from my hook's cost attributes, the same total my grade sums through Sentry's API, and Kimi-K3 spent $4.46 of it.*

## Traces and Screenshots

![Sentry's Issues list: refusals named for their gate, and narration that disagreed with the table](devpost/sentry/post/issues.png)
*Issues, across every environment. Each refusal is named for the rule it broke. "Narration contradicts the table" and "states a roll the table never made" are the check's catches, for the game master and for the scribe: those turns went to the scribe or the ledger instead of reaching the player as written. In the record run the scribe passed 26 of its 44 retellings. "Tool give_item not found" is gpt-oss reaching for `give_item` before its first decision, since v2 opens the other tools only after `roll_dice` or `no_roll_needed`.*

## Bonus

- Broken tool calls: the table's refusals, as failed `execute_tool` spans with a structured reason the model reads and acts on, 6 of them in release v2. Sentry also caught a model calling `roll_dice<|channel|>commentary`: gpt-oss writes in OpenAI's Harmony format, and it put one of its own channel tokens into the tool name. On the live table gpt-oss began a narration with `<|message|>`; the table strips those now and counts them as `game.channel_tokens`.
- Wasted tokens: turn 7 read 71,869 input tokens to send an empty reply, 66,576 of them from the cache. Sentry's cost per model shows where the money went: Kimi-K3 cost $4.46 of the $5.58, on 22% of the input tokens.
- Conversations: one game is one conversation id, so the record runs are 30 conversations of 24 turns each. One thing I noticed there: a turn with no reply hands its tool calls to the next turn's reply, so turn 7's dice show under turn 8 (item 4 above). An empty reply drawn under its own trace would make the silent turn obvious in that view too.

## What it cannot do

- The table checks that a die paid for a change, and only once. It doesn't check that the die hit the right creature: GLM-5.3-Flash dealt a goblin's own blade roll to the goblin, then narrated it falling dead.
- The game master still decides whether a turn needs a die. Release v2 skipped one in 6 of the 270 turns my script marks as needing a roll (v1: 39).
- The narration check finds about one contradiction in three. A turn it misses reaches the player as the model wrote it.
- A death told without a name ("the goblin crumples") used to pass every check. The live table reads those now. On a fresh blind sample the new rule flagged 6 turns: 4 real deaths and 2 false alarms. In 60 turns where it stayed quiet and the table showed no fall, the labeller found 3 deaths the live table still missed, so something like "Grisk is gone" slips through in about 1 turn in 20.
- Every graded game here is scripted. No group has played a whole session with it yet.

## Check it yourself

- Open the replay, open any die, read its span back from Sentry and match it to the session file. Then play one turn on the table.
- The pre-registered test and its score: `results/preregistered.json`, `results/expected_vs_found.json`. The grade that reads the spans through Sentry's API: `eval/from_sentry.py`.
- Every figure in this post is recomputed from the run files and Sentry's saved answers by `tools/check_claims.py`, and the build fails when one drifts.

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
