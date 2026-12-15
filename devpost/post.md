---
title: My AI game master rolled 13 dice and told the player nothing. Sentry kept every roll.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave. The player's line is "Keep going until the fight is over. What happens?" The reply is empty.

Behind the screen, the AI game master rolled thirteen dice for four creatures and made 15 model calls. The 15th came back with 37 output tokens and no text or tool call, so the Agents SDK ended the turn there, and since nothing raised, the trace says "Issues 0". The chat log has one empty reply. Sentry kept every call and every die as a span.

![Turn 7 in Sentry's Agent Activity: the last model call wrote 37 tokens and has no output, and the trace has no issue](devpost/sentry/post/empty-output-t7.png)
*Turn 7 in Sentry's Agent Activity: the trace, with "Issues 0", the 15th model call, 37 tokens out and no output, and the last rows of the timeline, the dice before it with the model's reason for each. Sentry's screens are wide, so here and below I've stacked parts of one screen to fit this column.*

That game master is Glasscreen. Every die it rolls sits on the screen beside whoever rolled it, and clicking one asks Sentry for the span that recorded the roll, so anyone can check a die without an account.

![Every die opens to the Sentry span that recorded it](devpost/slides/captures/live_receipt_post.png)
*Die r25, the last of turn 7 before the empty reply, read back from Sentry on the live replay page, with the table's other panes cut away.*

Sentry couldn't say why that call wrote nothing: its OpenAI Agents integration records no finish reason and drops the model's reasoning. So I put both on every chat span and played the game's first 8 turns six more times with the same model and settings, 48 turns in all. 8 of them went silent the same way, and this time Sentry showed what the model did instead of replying. Each one's last call ended with finish reason `stop`, and its reasoning ends on the next roll. In 7 of the 8, gpt-oss-120b wrote the `roll_dice` arguments out in its reasoning, like `{"dice":"1d20+4","roller":"Brannoc","reason":"Attack Grisk with axe"}`, and never made the call.

Turn 7 comes from a scripted test game on Glasscreen's first release, v1, where the game master is one agent that can hand a character's lines to a second, NPC Voice. Release v2 makes every hit point change name the roll that paid for it, and when the game master stops without replying, a third agent, the scribe, writes the reply from the dice already rolled. Graded only from Sentry's spans, over 360 turns per release, the dice rolled in turns the player got no reply to fell from 69 to 7, and the hit points taken with no roll behind them fell from 38 to 0, because v2's damage tools only take a roll id. The game refused 6 attempts to pay with the wrong roll.

## What I Built

People already play tabletop games with an AI as game master. Matt Evans tried it for [TechRadar in May 2025](https://www.techradar.com/computing/artificial-intelligence/i-played-dungeons-and-dragons-with-chatgpt-and-it-was-far-better-than-i-expected) and noticed that "none of the 'dice rolls' that ChatGPT fed me actually failed". In Glasscreen a die is a function call, and Sentry keeps a copy of what each call returned, so anyone can hold a number on the table up against the span that recorded it.

The game master is an open-weight model on Nebius, run by the OpenAI Agents SDK. Each turn it decides what to roll, for whom and why, and it can hand a character's lines to a second agent, NPC Voice. In release v1 it changed hit points with `change_hp`, by any amount. In release v2, `deal_damage` and `heal` take a roll id instead. The table, my code that holds every die and hit point, refuses an unknown roll, an old one, a to-hit d20 used as damage, or a roll spent twice, and keeps the ledger: every die, and every hit point change with the roll that paid for it. (A to-hit d20 decides whether an attack lands; a separate damage roll says how much it hurts.)

v2 also reads the narration against the ledger (the narration check). When the words disagree with the table, or the game master stops without replying, the scribe rewrites the reply from the ledger. If its version fails the same check, the table prints the ledger itself.

## Demo

- Play the table, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com)
- Turn 7 on the replay, every die readable back from Sentry: [glasscreen.jonathansolvesproblems.com/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html), the same turn in release v2 [one click over](https://glasscreen.jonathansolvesproblems.com/replay.html#v2), and [a turn the scribe told in full](https://glasscreen.jonathansolvesproblems.com/replay.html#told).
- Video: PENDING

## Code

[github.com/JonathanSolvesProblems/glasscreen](https://github.com/JonathanSolvesProblems/glasscreen), MIT. `results/README.md` lists every run, every miss and why.

## How I Traced My Agent with Sentry

I use `sentry-sdk` 3.0.2 and openai-agents 0.27.0. The `sentry-sdk` OpenAI Agents integration gives an `invoke_agent` span per agent run, a `gen_ai.chat` span per model call with its tokens, and an `execute_tool` span per tool call with its arguments and result. Inside my own `game.turn` span, turn 7 is this tree:

```text
game.turn            turn 7: Keep going until the fight is over. What happens?
│                    game.rolls 13 · game.recovered "no" · game.narration ""
└─ invoke_agent      Game Master
   ├─ gen_ai.chat    15 spans, one per model call to openai/gpt-oss-120b
   │  └─ http.client 15 spans, the POST to Nebius under each
   ├─ execute_tool   13 spans of roll_dice, each with its dice and result
   └─ execute_tool    1 span of change_hp
```

On top of that:

- Each turn runs inside my own `game.turn` span with the session, the turn, `game.rolls`, `game.gate_blocks`, the narration the player saw, and `game.recovered`, which says who finished the turn.
- Every chat span gets the two things the integration leaves off, read from Nebius's answer: `gen_ai.response.finish_reasons`, Sentry's own attribute for it, and the model's reasoning as `game.reasoning` (`record_completion` in `glasscreen/telemetry.py`). That's what answered turn 7.
- A refused `deal_damage` returns `isError` with a category, `isRetryable: false` and the table's reason, so its span fails with the reason on it and opens an issue named for the rule it broke.
- An empty reply raises its own warning, "The game master sent an empty reply", so a turn like turn 7 shows up in Issues and not only in Explore. I added it after the record runs; in the six games since, Sentry opened it, GLASSCREEN-G, on all 8 silent turns, one event on each turn's trace.
- My Sentry project is private, so each die's record has a button. Press it and my server fetches that one span from Sentry with a read-only token, and the page prints Sentry's copy of the call.
- A `before_send_span` hook writes the cost attributes from Nebius's published prices, cached input at the cached rate, so every cost here is at Nebius's list prices.
- The grade reads Sentry's copy: `eval/from_sentry.py` pulls every turn's spans through Sentry's API, and my runner's own files are only compared against it.

One fix went into Sentry itself. Checking how Sentry prices a model it doesn't know, I found its Agents traces table showed such a trace as $0.00, as if the calls were free. My fix shows a dash instead, and Sentry merged it on 15 December: [getsentry/sentry#134646](https://github.com/getsentry/sentry/pull/134646). The finish reason should come from Sentry's integration too, not from my wrapper, so I opened [getsentry/sentry-python#8532](https://github.com/getsentry/sentry-python/issues/8532) with the patch and its test ready.

Grouped by `game.recovered` in Explore, release v2's 360 turns show who finished each one: 312 went out as the game master wrote them, the scribe or the table's ledger finished 44, and 4 raised before the attribute was set. Release v1 has no recovery: 359 turns carry "no", the turns that sent no reply among them, and 1 raised before the attribute was set.

![Sentry's Explore page: every turn span of the record runs, grouped by release and game.recovered](devpost/sentry/post/explore-recovered.png)
*Explore: the query and the group-by, then the table with the empty width between its columns cut away. `recap` and `rewrite` are the scribe's retellings, `ledger` is the table printing its ledger, and "(no value)" is a turn whose code raised before the attribute was set.*

## What the Traces Showed

Three problems, each in the spans and not in the chat log.

**1. Turns that told the player nothing.** In 16 of release v1's 360 turns the player got no reply. 5 were turn 7's kind, a silent turn: an empty reply that raised nothing. 10 raised inside the Agents SDK (7 empty replies cut off at the token limit, 2 at the 15-call cap, 1 bad tool name) and 1 was a Nebius 529. 8 of the 16 had already rolled dice, 69 in all.

For turn 7, Sentry kept the 15th call's system prompt, the 73 messages before it and the tool list, so I sent those to the same model again, 50 times (`tools/resend_last_call.py`). It never wrote a reply. 41 times it asked to roll another die, once to change hit points, and 8 times it spent its whole 1,200-token budget reasoning and returned nothing, with finish reason `length`. Turn 7's blank wasn't a `length` cutoff: the Agents SDK raises an error on an empty reply that ended on `length`, and turn 7 raised nothing.

The six new games, with finish reasons and reasoning on the spans, show what a silent turn is: the model meant to roll again and put the roll in its reasoning instead of a tool call. Turn 7's own reasoning was never kept, so I can't prove it did the same, but its last call has the same shape.

![A silent turn's last model call in Sentry: finish reason stop, and the roll it never made written in its reasoning](devpost/sentry/post/finish-reason-t7.png)
*Not the record run's turn 7: the same turn in the first of the six new games, played on 15 December. Its last model call wrote 44 tokens and no reply, with finish reason `stop`, and the span's attributes, filtered on "reason", show the roll it wrote in its reasoning instead of calling `roll_dice`. Issues 1 is the empty-reply warning, GLASSCREEN-G. Captured at 67% zoom and stacked, with the timeline's last rows at the bottom.*

Release v2 doesn't try to guess: when the game master stops without replying, the scribe tells the player the dice already rolled. v2's game master stopped without replying in 24 turns, and the player still got a reply in 20. The other 4 raised on Nebius errors before the scribe could step in, and two of them had rolled the 7 dice in the table below.

In turn 21 of another gpt-oss-120b game in release v2, the game master rolled 11 dice before it ran out of calls, and the scribe told the player all 11, with the hit points the table held. Its reply passed the check, and each of those dice opens to its span [on the replay](https://glasscreen.jonathansolvesproblems.com/replay.html#told). The last die, r48, was rolled for damage after the last hit point change, so the scribe's totals leave it out, as the table does.

![Turn 21 in release v2 on the replay: eleven dice on the table and the scribe's telling, which names every one](devpost/slides/captures/live_told.png)
*Turn 21 on the live replay: the game screen with its 11 dice, then the player's line and the scribe's reply, one line per die. r48's 2 damage was rolled but never dealt before the calls ran out.*

**2. Hit points no die paid for.** Release v1 took 38 hit points with no roll behind them, in 7 of 15 games, and its narration never stated the amount. In release v2 the table refuses a change no die paid for. In turn 17 of a Qwen3-30B game, the model tried to take 20 hit points from Wisp, who had 12, by paying with `r58`, the d20 that only decided whether Grisk's club hit. The table answered "r58 is a d20 (attack on Wisp); it decides whether a hit lands, it is not damage." Qwen rolled the club's 1d8+1, got 8, and Wisp went from 12 to 4. Release v2 refused six hit point changes in all, two of them a d20 paid as damage like this one. Its 0 hit points without a roll is by design, since `deal_damage` only takes a roll id; the six refusals are what the gate caught.

![The refused deal_damage in Sentry: a failed tool span whose output is the table's reason](devpost/sentry/post/refusal-output.png)
*That refusal in Sentry: the trace, the timeline with the failed `deal_damage` ringed, the failed span, and its output, the table's reason. "Issues 1" is the gate's issue, which this refusal joined.*

**3. What the transcript can't show.** The transcript, the player's lines and the replies they saw, holds this much of it:

| Found in Sentry's spans | What the transcript shows |
|---|---|
| v1: 8 turns that rolled dice and told the player nothing, with 69 dice rolled and 62 hit points moved in them | 8 empty replies, no dice, no hit points |
| v1: 38 hit points taken with no die behind them, in 7 turns | 7 turns of ordinary narration; 0 of them state the amount |

Sentry's own Conversations view has the same gap: turn 7 shows the player's line and no reply, and its 14 tool calls show up under turn 8.

![Sentry's Conversations view of the same game: turn 7 is the player's line and then the next turn](devpost/sentry/post/conversation-t7.png)
*Conversations, one game as one thread. Under turn 7 (trace 516501e9) there's the player's line and no reply. Its 14 tool calls show up under turn 8, before the reply to "We search the bodies", and turn 8 made no tool call.*

### The numbers

| Graded from Sentry's spans, 360 turns each | Release v1 | Release v2 |
|---|---|---|
| Dice rolled in turns the player got no reply to | 69 | 7 |
| Hit points no die paid for | 38 | 0 |
| Narration the table contradicts (v1's rarely states hit points) | 6 | 26 |
| Seconds per turn, median and 95th percentile | 4.9 and 16.4 | 8.0 and 33.9 |
| Input tokens and cost | 8,471,408 for $2.94 | 3,299,910 for $2.64 |

v2 is slower, since a turn can go through the check and the scribe, and it costs about the same. Its 26 contradictions are all Qwen3-30B, and they reached the player: the narration check, as it ran then, couldn't read how Qwen states hit points. I fixed that reader after the record run, and the regrade found them. v1 has 6 because its narration rarely states hit points at all.

- v1's 69 silent dice, in 4 of its 15 games, came from gpt-oss-120b (38) and GLM-5.3-Flash (31, in two turns that hit the 15-call limit). v2's 7 came from two DeepSeek turns where Nebius failed partway, a 529 "System is overloaded" and a timeout. v2 now retells a turn after a provider error too, and a test replays both.
- v2 read 61% fewer input tokens, but it keeps only the last eight turns' words in its history where v1 keeps every tool call, so I don't credit the gate with the drop. Cost fell less, since 75% of v1's input came from Nebius's prompt cache, and v2 wrote 72% more output.

![Release v1 rolled 69 dice the player never heard about and release v2 rolled 7, all from DeepSeek-V4.1-Flash](devpost/slides/out/04-models.png)

Before the first game I wrote down ten expected outcomes and tagged the commit [`eval-freeze`](https://github.com/JonathanSolvesProblems/glasscreen/tree/eval-freeze): five open-weight models, 24 scripted turns, three new seeds, both releases, 720 turns in all, one run per release. 6 of the 10 held. Two of the 4 misses are v1 failing less than I guessed, and the other two are v2's: the 7 silent dice and the 26 contradictions.

![Six of the ten outcomes I wrote down before the first game held](devpost/slides/out/07-scorecard.png)
*Two rows that held count the same 6 turns, the ones where v2 skipped a roll it needed: one against a bar of 9, one against v1's 39.*

## Traces and Screenshots

![Turn 7's trace in Sentry: the game.turn span, the Game Master's invoke_agent, and each chat call with its POST to Nebius and the roll it asked for](devpost/sentry/trace-t7.png)
*Turn 7's trace in Sentry's waterfall: `game.turn`, the Game Master's `invoke_agent`, then each `gen_ai.chat` call with its POST to Nebius and the `roll_dice` or `change_hp` it asked for. 46 spans, 10.01 seconds, Issues 0.*

![Sentry's Agents page for the record runs: estimated cost by model and agent runs by agent](devpost/sentry/post/agents.png)
*The Agents page. The game master ran 720 times, once per turn. The $5.58 comes from my hook's cost attributes, the same total my grade sums through Sentry's API, and Kimi-K3 spent $4.46 of it.*

![Sentry's Issues list: refusals named for their gate, and narration that disagreed with the table](devpost/sentry/post/issues.png)
*Issues, across every environment. Each refusal is named for the rule it broke. "Narration contradicts the table" and "states a roll the table never made" are the check's catches; those turns went to the scribe or the ledger instead. In the record run the scribe passed 26 of its 44 retellings.*

## Bonus

- Broken tool calls: besides the table's 6 refusals, failed `execute_tool` spans with a reason the model reads and acts on, Sentry caught a model calling `roll_dice<|channel|>commentary`: gpt-oss writes in OpenAI's Harmony format, and it put one of its own channel tokens into the tool name. On the live table gpt-oss began a narration with `<|message|>`; the table strips those now and counts them as `game.channel_tokens`. And once a model called `give_item`, a tool the game master doesn't have, so the Agents SDK raised `ModelBehaviorError` and Sentry opened GLASSCREEN-A.
- Wasted tokens: turn 7 read 71,869 input tokens to send an empty reply, 66,576 of them from the cache. Sentry's cost per model shows where the money went: Kimi-K3 cost $4.46 of the $5.58, on 22% of the input tokens.
- Conversations: one game is one conversation id, so the record runs are 30 conversations of 24 turns each. [uptimearchitect](https://dev.to/uptimearchitect/a-chat-template-silently-dropped-my-agents-tools-sentrys-token-counts-caught-it-37n4) saw the same hand-off in their agent's transcripts. An empty reply drawn under its own trace would make a silent turn obvious there.
- What the spans leave out: the model's reasoning (`sentry_sdk/integrations/openai_agents/utils.py` records message and tool call items, and a reasoning item is neither), and the finish reason, which none of the 2,190 `gen_ai.chat` spans in my record runs has (`tools/finish_reasons.py` asks Sentry). All 231 chat spans of the six games since have both, from my own code. Nebius sent a reasoning token count in none of my 50 resends either, so a span's 0 reasoning tokens doesn't mean the model didn't reason. And Sentry's copy of a call isn't the whole call: Nebius counted my resend at 4,869 input tokens and the original at 5,710. Nebius returns gpt-oss's reasoning, and the Agents SDK sends it back to the model with the next call, but Sentry's integration keeps only messages and tool calls, in the request and in the response. So the 841 missing tokens are most likely that reasoning.

## What it cannot do

- The table checks that a die paid for a change, and only once. It doesn't check that the die hit the right creature: GLM-5.3-Flash dealt a goblin's own blade roll to the goblin, then narrated it falling dead.
- The game master still decides whether a turn needs a die. Release v2 skipped one in 6 of the 270 turns my script marks as needing a roll (v1: 39).
- The narration check finds about one contradiction in three, so its counts are floors. Claude Opus 5.5, as a separate agent told to read only a packet with no release, model or check output, labelled 100 turns blind, and the check caught 5 of the 15 contradictions, with no false alarm. A turn it misses reaches the player as the model wrote it. The dice and hit points come from the table and the spans, so those counts are exact.
- Turn 7 itself, played again in release v2 with the same model, seed and line, ran out of its 15 calls again, and this time the player got every die too. The check rejected the scribe's version over the phrase "dropping Grisk to 8 hit points", so the table printed its ledger instead. The check was wrong there: Grisk was at 8 after the first of two hits, and the check reads every figure against the end of the turn, when he was at 2 of 14. Both versions of the turn are [on the replay](https://glasscreen.jonathansolvesproblems.com/replay.html#v2).
- A death told without a name, like "Grisk is gone", still slips past the checks in about 1 turn in 20 (the blind sample is in `results/README.md`).
- Every graded game here is scripted. No group has played a whole session with it yet.

## Check it yourself

- Open the replay, open any die, read its span back from Sentry and match it to the session file. Then play one turn on the table.
- Turn 7's last call, sent again from Sentry's copy of its request: `tools/resend_last_call.py`, and its 50 answers in `results/turn7_last_call.json`. Why the six later games went silent, read back from Sentry: `tools/silent_turns.py` and `results/silent_turns.json`.
- The pre-registered test and its score: `results/preregistered.json`, `results/expected_vs_found.json`. The grade that reads the spans through Sentry's API: `eval/from_sentry.py`.
- Every figure in this post is recomputed from the run files and Sentry's saved answers by `tools/check_claims.py`, and [the build fails](https://github.com/JonathanSolvesProblems/glasscreen/actions) when one drifts.

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
