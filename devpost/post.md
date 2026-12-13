---
title: My AI game master rolled 13 dice and told the player nothing. Now every die opens to its Sentry span.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave, in one of my scripted test games. The player's line is "Keep going until the fight is over. What happens?" The reply is empty.

Behind the screen, the AI game master rolled thirteen dice for four creatures and made 15 model calls. The 15th came back with 37 output tokens and no text or tool call. The Agents SDK took that as the end of the turn, and since nothing raised, the trace says "Issues 0". The chat log has one empty turn, while Sentry kept 15 `gen_ai.chat` spans and a `roll_dice` span for each of the 13 dice.

A game master's screen hides the rolls. So I built Glasscreen, whose screen is glass: every die stands in the pane of whoever rolled it, and opens to the Sentry span that recorded it. In its second release a die has to pay for every hit point change. Across 720 traced turns, that release took 0 hit points without a roll behind them, down from 38, and rolled 7 dice the player never heard about, down from 69.

![Turn 7 in Sentry's Agent Activity: the last model call wrote 37 tokens and has no output, and the trace has no issue](devpost/sentry/post/empty-output-t7.png)
*Turn 7 in Sentry's Agent Activity, three parts of the one screen stacked to fit this column: the trace, with "Issues 0", the 15th model call, 37 tokens out and no output, and the last rows of the timeline, the dice before it with the model's reason for each.*

The trace can't say why the model went quiet: none of the turn's 15 chat spans carries a finish reason. The cap of 15 calls a turn didn't cause it. The model isn't told about the cap, and release v1's record has four more turns like it, an empty reply with nothing raised, all from gpt-oss-120b, after 3, 8, 8 and 12 model calls.

![Turn 7 as Sentry holds it: fifteen model calls rolled thirteen dice and the player got nothing](devpost/slides/out/03-waterfall.png)
*The same trace, redrawn from Sentry's spans API, one row per model call. Each die shows its face, then its total; the table shows the face.*

## What I Built

It's for groups with no game master who play with an AI one. Matt Evans tried that for [TechRadar in May 2025](https://www.techradar.com/computing/artificial-intelligence/i-played-dungeons-and-dragons-with-chatgpt-and-it-was-far-better-than-i-expected) and noticed that "none of the 'dice rolls' that ChatGPT fed me actually failed". Asked, ChatGPT said it was "picking a number between 1 and 20 using a simulated process that's designed to appear fair, but is ultimately driven by the same model that generates text." Here a die is a function call, and Sentry keeps a copy of what each call returned, so anyone can hold a number on the table up against the span that recorded it.

The game master is an open-weight model on Nebius, run by the OpenAI Agents SDK. Each turn it decides what to roll, for whom and why, and it can hand a character's lines to a second agent, NPC Voice. In release v1 it changed hit points with `change_hp`, by any amount. In release v2, `deal_damage` and `heal` take a roll id instead, so a die has to pay for every hit point change. The table refuses an unknown roll, an old one, a to-hit d20 used as damage, or a roll spent twice. It keeps the ledger: every die, and every hit point change with the roll that paid for it.

v2 also reads the narration against the ledger (the narration check). When the words disagree with the table, or the game master stops short, a third agent, the scribe, retells the turn from the ledger. If its version fails the same check, the table prints the ledger itself.

## Demo

- Play the table, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com)
- Turn 7 on the replay, every die readable back from Sentry: [glasscreen.jonathansolvesproblems.com/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html), the same turn in release v2 [one click over](https://glasscreen.jonathansolvesproblems.com/replay.html#v2), and [a turn the scribe told in full](https://glasscreen.jonathansolvesproblems.com/replay.html#told).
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

Grouped by `game.recovered` in Explore, release v2's 360 turns show who finished each one: 312 went out as the game master wrote them, the scribe or the table's ledger finished 44, and 4 raised before the attribute was set. Release v1 has no recovery: 359 turns as the game master wrote them, and 1 that raised.

![Sentry's Explore page: every turn span of the record runs, grouped by release and game.recovered](devpost/sentry/explore-recovered.png)
*Explore, every `game.turn` span of the record runs grouped by release and `game.recovered`. `no` went out as the game master wrote it, `recap` and `rewrite` are the scribe's retellings, `ledger` is the table printing its ledger, and "(no value)" is a turn whose code raised before the attribute was set.*

## What the Traces Showed

| Graded from Sentry's spans, 360 turns each | Release v1 | Release v2 |
|---|---|---|
| Dice rolled in turns the player was told nothing of | 69 | 7 |
| Hit points no die paid for | 38 | 0 |
| Narration the table contradicts (v1's rarely states hit points) | 6 | 26 |
| Seconds per turn, median and 95th percentile | 4.9 and 16.4 | 8.0 and 33.9 |
| Input tokens and cost | 8,471,408 for $2.94 | 3,299,910 for $2.64 |

v2 is slower, since a turn can go through the check and the scribe, and it costs about the same. Its 26 contradictions are all Qwen3-30B.

Before the first game I wrote down ten expected outcomes and tagged the commit `eval-freeze`: five open-weight models, 24 scripted turns, three new seeds, both releases, 720 turns in all. I call those two runs, one per release, the record runs. 6 of the 10 held. Two of the 4 misses are v1 failing less than I guessed, and the other two are v2's: the 7 silent dice and the 26 contradictions.

![Six of the ten outcomes I wrote down before the first game held](devpost/slides/out/07-scorecard.png)

These are the three traces I'd show someone first.

1. **Turn 7 again, in release v2.** Same model, seed and line. The game master ran out of its 15 calls again, and this time the player got every die. The scribe retold the turn from the dice, and my check turned that telling down for "dropping Grisk to 8 hit points", so the table printed its ledger instead: every die and every hit point change. The check was wrong there. Grisk was at 8 after the first of two hits, and the check reads every figure against the end of the turn, when he was at 2 of 14. Of the 41 times the check failed in the record run, that's the only true figure it turned down (`devpost/sentry/checks.json`, the events saved from Sentry, each failure's figures read against every change in its turn).

   ![The same turn in release v2: fifteen model calls again, and the player got the ledger](devpost/slides/out/09-fix.png)
   *Turn 7 in release v2, redrawn from Sentry's spans API. Both versions of the turn are on the replay, each die readable back from Sentry.*

   When the scribe's telling passes, the player gets the story. In turn 21 of another gpt-oss-120b game, the game master rolled 11 dice before it ran out of calls, and the scribe told the player all 11, with the hit points the table held. That turn is [on the replay](https://glasscreen.jonathansolvesproblems.com/replay.html#told) too.

2. **The table refuses a die that didn't pay.** In turn 17 of a Qwen3-30B game, the model tried to take 20 hit points from Wisp, who had 12, by paying with `r58`, the d20 that only decided whether Grisk's club hit. The table answered "r58 is a d20 (attack on Wisp); it decides whether a hit lands, it is not damage." Qwen rolled the club's 1d8+1, got 8, and Wisp went from 12 to 4. Release v2 refused six hit point changes in all, two of them a d20 paid as damage like this one, and took 0 hit points without a roll behind them. Release v1 took 38, in 7 of 15 games.

   ![The refused deal_damage in Sentry: a failed tool span whose output is the table's reason](devpost/sentry/post/refusal-output.png)
   *That refusal in Sentry, four parts of the one screen stacked: the trace, the timeline with the failed `deal_damage` ringed, then the club's 1d8+1 and the `deal_damage` that paid with it, the failed span, and its output, the table's reason. "Issues 1" is the gate's issue, which this refusal joined.*

3. **What the transcript can't show.** The transcript, the player's lines and the replies they saw, holds this much of it:

   | Found in Sentry's spans | What the transcript shows |
   |---|---|
   | v1: 8 turns that told the player nothing, with 69 dice rolled and 62 hit points moved in them | 8 empty replies, no dice, no hit points |
   | v1: 38 hit points taken with no die behind them, in 7 turns | 7 turns of ordinary narration; 0 of them state the amount |

   Sentry's own Conversations view has the same gap: turn 7 shows the player's line and no reply.

   ![Sentry's Conversations view of the same game: turn 7 is the player's line and then the next turn](devpost/sentry/post/conversation-t7.png)
   *Conversations, one game as one thread. Under turn 7 (trace 516501e9) there's the player's line and no reply. Its 14 tool calls show up under turn 8, before the reply to "We search the bodies", and turn 8 made no tool call.*

The rest of the record:

- v1's 69 silent dice, in 4 of its 15 games, came from gpt-oss-120b (38) and GLM-5.3-Flash (31, in two turns that hit the 15-call limit). v2's 7 came from two DeepSeek turns where Nebius failed partway, a 529 "System is overloaded" and a timeout. v2 now retells a turn after a provider error too, and a test replays both.
- Once the narration check could read more ways of writing hit points, the regrade found 26 contradictions that reached the player in v2, all from Qwen3-30B. v1 has 6 because its narration rarely states hit points at all. Another model labelled 100 turns blind, from a packet with no release, model or check output: the check raised no false alarm in that sample but caught only 5 of the 15 contradictions, so those counts are floors. The dice and hit points come from the table and the spans, so they're exact.
- Release v1 read 8,471,408 input tokens for $2.94, 75% of them from Nebius's prompt cache, and release v2 read 3,299,910 for $2.64, 53% cached. v2 keeps only the last eight turns' words in its history, where v1 keeps every tool call, so I don't credit the gate with the drop. Cost fell less than tokens because cached input is cheap and v2 wrote 72% more output. The checks cost time: the median turn took 4.9 seconds in v1 and 8.0 in v2, with a 95th percentile of 16.4 and 33.9 seconds.

![Release v1 rolled 69 dice the player never heard about and release v2 rolled 7, all from DeepSeek-V4.1-Flash](devpost/slides/out/04-models.png)

![Sentry's Agents page for the record runs: estimated cost by model and agent runs by agent](devpost/sentry/post/agents.png)
*The Agents page. The game master ran 720 times, once per turn. The $5.58 comes from my hook's cost attributes, the same total my grade sums through Sentry's API, and Kimi-K3 spent $4.46 of it.*

## Traces and Screenshots

![Sentry's Issues list: refusals named for their gate, and narration that disagreed with the table](devpost/sentry/post/issues.png)
*Issues, across every environment. Each refusal is named for the rule it broke. "Narration contradicts the table" and "states a roll the table never made" are the check's catches, for the game master and for the scribe: those turns went to the scribe or the ledger instead of reaching the player as written. In the record run the scribe passed 26 of its 44 retellings. "Tool give_item not found" is gpt-oss reaching for `give_item` before its first decision, since v2 opens the other tools only after `roll_dice` or `no_roll_needed`.*

## Bonus

- Broken tool calls: the table's refusals, as failed `execute_tool` spans with a structured reason the model reads and acts on, 6 of them in release v2. Sentry also caught a model calling `roll_dice<|channel|>commentary`: gpt-oss writes in OpenAI's Harmony format, and it put one of its own channel tokens into the tool name. On the live table gpt-oss began a narration with `<|message|>`; the table strips those now and counts them as `game.channel_tokens`.
- Wasted tokens: turn 7 read 71,869 input tokens to send an empty reply, 66,576 of them from the cache. Sentry's cost per model shows where the money went: Kimi-K3 cost $4.46 of the $5.58, on 22% of the input tokens.
- Conversations: one game is one conversation id, so the record runs are 30 conversations of 24 turns each. A turn with no reply hands its tool calls to the next turn's reply, so turn 7's dice show under turn 8 (the third trace above). [uptimearchitect's entry](https://dev.to/uptimearchitect/a-chat-template-silently-dropped-my-agents-tools-sentrys-token-counts-caught-it-37n4) found the same thing in their agent's transcripts. An empty reply drawn under its own trace would make the silent turn obvious in that view too.
- One thing I couldn't get from the trace: why the 15th call stopped. None of the 2,190 `gen_ai.chat` spans in my record runs has `gen_ai.response.finish_reasons` (`tools/finish_reasons.py` asks Sentry), so an empty answer carries no reason. With one, turn 7 would have explained itself.

## What it cannot do

- The table checks that a die paid for a change, and only once. It doesn't check that the die hit the right creature: GLM-5.3-Flash dealt a goblin's own blade roll to the goblin, then narrated it falling dead.
- The game master still decides whether a turn needs a die. Release v2 skipped one in 6 of the 270 turns my script marks as needing a roll (v1: 39).
- The narration check finds about one contradiction in three. A turn it misses reaches the player as the model wrote it.
- A death told without a name, like "Grisk is gone", still slips past the checks in about 1 turn in 20 (the blind sample is in `results/README.md`).
- Every graded game here is scripted. No group has played a whole session with it yet.

## Check it yourself

- Open the replay, open any die, read its span back from Sentry and match it to the session file. Then play one turn on the table.
- The pre-registered test and its score: `results/preregistered.json`, `results/expected_vs_found.json`. The grade that reads the spans through Sentry's API: `eval/from_sentry.py`.
- Every figure in this post is recomputed from the run files and Sentry's saved answers by `tools/check_claims.py`, and the build fails when one drifts.

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
