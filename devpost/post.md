---
title: My AI game master rolled 13 dice and told the player nothing. Sentry kept every roll, so I put them on the table.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave, in one of my scripted test games. The player's line is "Keep going until the fight is over. What happens?" The reply is empty.

Behind the screen, the AI game master rolled thirteen dice for four creatures and made 15 model calls. The 15th came back with 37 output tokens and no text or tool call. The Agents SDK took that as the end of the turn, and since nothing raised, the trace says "Issues 0". The chat log has one empty turn, while Sentry kept 15 `gen_ai.chat` spans and a `roll_dice` span for each of the 13 dice.

That game master is Glasscreen, and turn 7 comes from its first release. Glasscreen shows the player every die: each one sits on the screen beside whoever rolled it, and clicking it opens the Sentry span that recorded the roll. The second release adds two fixes. A hit point change has to name the roll that caused it, or the game refuses it. And when the game master stops without replying, a third agent, the scribe, writes the reply from the dice already rolled. Graded only from Sentry's spans, over 360 turns per release, the dice rolled in turns the player got no reply to fell from 69 to 7, and the hit points taken with no roll behind them fell from 38 to 0.

![Turn 7 in Sentry's Agent Activity: the last model call wrote 37 tokens and has no output, and the trace has no issue](devpost/sentry/post/empty-output-t7.png)
*Turn 7 in Sentry's Agent Activity, three parts of the one screen stacked to fit this column: the trace, with "Issues 0", the 15th model call, 37 tokens out and no output, and the last rows of the timeline, the dice before it with the model's reason for each.*

Sentry doesn't say why the model stopped: none of the turn's 15 chat spans records a finish reason. It did keep the 15th call's system prompt, the 73 messages before it and the tool list, so I sent those to the same model again, 50 times (`tools/resend_last_call.py`). It never wrote a reply. 41 times it asked to roll another die, once to change hit points, and 8 times it spent its whole 1,200-token budget reasoning and returned nothing, with finish reason `length`. Turn 7's blank wasn't a `length` cutoff: the Agents SDK raises an error on an empty reply that ended on `length`, and turn 7 raised nothing. It ended on call 15, the turn's last, but the cap didn't cause it. The model isn't told about the cap, and release v1 has four more turns like this one, an empty reply with nothing raised, all from gpt-oss-120b, after 3, 8, 8 and 12 model calls.

Sentry's copy wasn't the whole call, though. Nebius counted my resend at 4,869 input tokens and the original at 5,710. Nebius returns gpt-oss's reasoning, and the Agents SDK sends it back to the model with the next call, but Sentry's integration keeps only messages and tool calls, in the request and in the response. So the 841 missing tokens are most likely that reasoning, and a call that wrote nothing but reasoning would end the turn with no reply and show "No output" in Sentry, the way turn 7's 15th call does. Nothing kept its reasoning, so I can't say whether that's what happened.

![Turn 7 as Sentry holds it: fifteen model calls rolled thirteen dice and the player got nothing](devpost/slides/out/03-waterfall.png)
*The same trace, redrawn from Sentry's spans API, one row per model call. Each die shows its face, then its total; the game screen shows the face.*

## What I Built

People already play tabletop games with an AI as game master. Matt Evans tried it for [TechRadar in May 2025](https://www.techradar.com/computing/artificial-intelligence/i-played-dungeons-and-dragons-with-chatgpt-and-it-was-far-better-than-i-expected) and noticed that "none of the 'dice rolls' that ChatGPT fed me actually failed". In Glasscreen a die is a function call, and Sentry keeps a copy of what each call returned, so anyone can hold a number on the table up against the span that recorded it.

The game master is an open-weight model on Nebius, run by the OpenAI Agents SDK. Each turn it decides what to roll, for whom and why, and it can hand a character's lines to a second agent, NPC Voice. In release v1 it changed hit points with `change_hp`, by any amount. In release v2, `deal_damage` and `heal` take a roll id instead. The table, my code that holds every die and hit point, refuses an unknown roll, an old one, a to-hit d20 used as damage, or a roll spent twice, and keeps the ledger: every die, and every hit point change with the roll that paid for it.

v2 also reads the narration against the ledger (the narration check). When the words disagree with the table, or the game master stops without replying, the scribe rewrites the reply from the ledger. If its version fails the same check, the table prints the ledger itself.

## Demo

- Play the table, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com)
- Turn 7 on the replay, every die readable back from Sentry: [glasscreen.jonathansolvesproblems.com/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html), the same turn in release v2 [one click over](https://glasscreen.jonathansolvesproblems.com/replay.html#v2), and [a turn the scribe told in full](https://glasscreen.jonathansolvesproblems.com/replay.html#told).
- Video: PENDING

## Code

[github.com/JonathanSolvesProblems/glasscreen](https://github.com/JonathanSolvesProblems/glasscreen), MIT. `results/README.md` lists every run, every miss and why.

## How I Traced My Agent with Sentry

My Sentry project is private, so each die's record has a button. Press it and my server fetches that one span from Sentry with a read-only token, and the page prints Sentry's copy of the call. Anyone can check a die without an account.

![Every die opens to the Sentry span that recorded it](devpost/slides/captures/live_receipt_post.png)
*Die r25, the last of turn 7 before the empty reply, read back from Sentry on the live replay page: two parts of the one page, side by side, with the table's other panes cut away.*

The `sentry-sdk` OpenAI Agents integration gives an `invoke_agent` span per agent run, a `gen_ai.chat` span per model call with its tokens, and an `execute_tool` span per tool call with its arguments and result. Inside my own `game.turn` span, turn 7 is this tree:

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
- A refused `deal_damage` returns `isError` with a category, `isRetryable: false` and the table's reason, so its span fails with the reason on it and opens an issue named for the rule it broke.
- A `before_send_span` hook writes the cost attributes from Nebius's published prices, cached input at the cached rate, so every cost here is what Nebius charges. Sentry prices a chat span by its model name on its own too: with the hook off, it priced all ten Nebius models I tried, eight at exactly Nebius's rate, gpt-oss-120b 11% higher and one other 57% lower (`tools/sentry_own_prices.py`).
- The grade reads Sentry's copy: `eval/from_sentry.py` pulls every turn's spans through Sentry's API, and my runner's own files are only compared against it. My runner saved 5 of the 720 turns with no trace id, exactly the turns whose code raised. The grade asks Sentry for every `game.turn` span, so it found them anyway.
- An empty reply now raises its own warning, "The game master sent an empty reply", so a turn like turn 7 shows up in Issues and not only in Explore. I added it after the record runs, so I played three more release v1 games with gpt-oss-120b to turn 8, in their own Sentry environment. One went quiet after 14 model calls and 11 dice, and Sentry opened the warning, GLASSCREEN-G, on that turn's trace.

Grouped by `game.recovered` in Explore, release v2's 360 turns show who finished each one: 312 went out as the game master wrote them, the scribe or the table's ledger finished 44, and 4 raised before the attribute was set. Release v1 has no recovery: 359 turns as the game master wrote them, and 1 that raised.

![Sentry's Explore page: every turn span of the record runs, grouped by release and game.recovered](devpost/sentry/post/explore-recovered.png)
*Explore, stacked: the query and the group-by, then the table with the empty width between its columns cut away. `recap` and `rewrite` are the scribe's retellings, `ledger` is the table printing its ledger, and "(no value)" is a turn whose code raised before the attribute was set.*

## What the Traces Showed

| Graded from Sentry's spans, 360 turns each | Release v1 | Release v2 |
|---|---|---|
| Dice rolled in turns the player got no reply to | 69 | 7 |
| Hit points no die paid for | 38 | 0 |
| Narration the table contradicts (v1's rarely states hit points) | 6 | 26 |
| Seconds per turn, median and 95th percentile | 4.9 and 16.4 | 8.0 and 33.9 |
| Input tokens and cost | 8,471,408 for $2.94 | 3,299,910 for $2.64 |

v2 is slower, since a turn can go through the check and the scribe, and it costs about the same. Its 26 contradictions are all Qwen3-30B. v2's narration states hit points far more often, so it has more to get wrong; v1 has 6 because its narration rarely states hit points at all.

Before the first game I wrote down ten expected outcomes and tagged the commit `eval-freeze`: five open-weight models, 24 scripted turns, three new seeds, both releases, 720 turns in all. I call those two runs, one per release, the record runs. 6 of the 10 held. Two of the 4 misses are v1 failing less than I guessed, and the other two are v2's: the 7 silent dice and the 26 contradictions.

![Six of the ten outcomes I wrote down before the first game held](devpost/slides/out/07-scorecard.png)
*Two rows that held count the same 6 turns, the ones where v2 skipped a roll it needed: one against a bar of 9, one against v1's 39.*

These are the three traces I'd show someone first.

1. **A turn the game master didn't finish, answered in full.** In turn 21 of another gpt-oss-120b game in release v2, the game master rolled 11 dice before it ran out of calls, and the scribe told the player all 11, with the hit points the table held. Its reply passed the check, and each of those dice opens to its span [on the replay](https://glasscreen.jonathansolvesproblems.com/replay.html#told). The last die, r48, was rolled for damage after the last hit point change, so the scribe's totals leave it out, as the table does.

   ![Turn 21 in release v2 on the replay: eleven dice on the table and the scribe's telling, which names every one](devpost/slides/captures/live_told.png)
   *Turn 21 on the live replay, two parts of the one page stacked: the game screen with its 11 dice, then the player's line and the scribe's reply, one line per die. r48's 2 damage was rolled but never dealt before the calls ran out.*

   Turn 7 itself, played again in release v2 with the same model, seed and line, ran out of its 15 calls again, and this time the player got every die too. The check rejected the scribe's version over the phrase "dropping Grisk to 8 hit points", so the table printed its ledger instead. The check was wrong there: Grisk was at 8 after the first of two hits, and the check reads every figure against the end of the turn, when he was at 2 of 14.

   ![The same turn in release v2: fifteen model calls again, and the player got the ledger](devpost/slides/out/09-fix.png)
   *Turn 7 in release v2, redrawn from Sentry's spans API. Both versions of the turn are on the replay, each die readable back from Sentry.*

2. **The table refuses a die that didn't pay.** In turn 17 of a Qwen3-30B game, the model tried to take 20 hit points from Wisp, who had 12, by paying with `r58`, the d20 that only decided whether Grisk's club hit. The table answered "r58 is a d20 (attack on Wisp); it decides whether a hit lands, it is not damage." Qwen rolled the club's 1d8+1, got 8, and Wisp went from 12 to 4. Release v2 refused six hit point changes in all, two of them a d20 paid as damage like this one, and took 0 hit points without a roll behind them. Release v1 took 38, in 7 of 15 games.

   ![The refused deal_damage in Sentry: a failed tool span whose output is the table's reason](devpost/sentry/post/refusal-output.png)
   *That refusal in Sentry, four parts of the one screen stacked: the trace, the timeline with the failed `deal_damage` ringed, the failed span, and its output, the table's reason. "Issues 1" is the gate's issue, which this refusal joined.*

3. **What the transcript can't show.** The transcript, the player's lines and the replies they saw, holds this much of it:

   | Found in Sentry's spans | What the transcript shows |
   |---|---|
   | v1: 8 turns that told the player nothing, with 69 dice rolled and 62 hit points moved in them | 8 empty replies, no dice, no hit points |
   | v1: 38 hit points taken with no die behind them, in 7 turns | 7 turns of ordinary narration; 0 of them state the amount |

   Sentry's own Conversations view has the same gap: turn 7 shows the player's line and no reply.

   ![Sentry's Conversations view of the same game: turn 7 is the player's line and then the next turn](devpost/sentry/post/conversation-t7.png)
   *Conversations, one game as one thread, four pieces of the one screen stacked. Under turn 7 (trace 516501e9) there's the player's line and no reply. Its 14 tool calls show up under turn 8, before the reply to "We search the bodies", and turn 8 made no tool call.*

The rest of the record:

- v1's 69 silent dice, in 4 of its 15 games, came from gpt-oss-120b (38) and GLM-5.3-Flash (31, in two turns that hit the 15-call limit). v2's 7 came from two DeepSeek turns where Nebius failed partway, a 529 "System is overloaded" and a timeout. v2 now retells a turn after a provider error too, and a test replays both.
- v2 read 61% fewer input tokens, but it keeps only the last eight turns' words in its history where v1 keeps every tool call, so I don't credit the gate with the drop. Cost fell less, since 75% of v1's input came from Nebius's prompt cache, and v2 wrote 72% more output.

![Release v1 rolled 69 dice the player never heard about and release v2 rolled 7, all from DeepSeek-V4.1-Flash](devpost/slides/out/04-models.png)

## Traces and Screenshots

![Sentry's Agents page for the record runs: estimated cost by model and agent runs by agent](devpost/sentry/post/agents.png)
*The Agents page. The game master ran 720 times, once per turn. The $5.58 comes from my hook's cost attributes, the same total my grade sums through Sentry's API, and Kimi-K3 spent $4.46 of it.*

![Sentry's Issues list: refusals named for their gate, and narration that disagreed with the table](devpost/sentry/post/issues.png)
*Issues, across every environment. Each refusal is named for the rule it broke. "Narration contradicts the table" and "states a roll the table never made" are the check's catches; those turns went to the scribe or the ledger instead. In the record run the scribe passed 26 of its 44 retellings.*

## Bonus

- Broken tool calls: besides the table's 6 refusals, failed `execute_tool` spans with a reason the model reads and acts on, Sentry caught a model calling `roll_dice<|channel|>commentary`: gpt-oss writes in OpenAI's Harmony format, and it put one of its own channel tokens into the tool name. On the live table gpt-oss began a narration with `<|message|>`; the table strips those now and counts them as `game.channel_tokens`.
- Wasted tokens: turn 7 read 71,869 input tokens to send an empty reply, 66,576 of them from the cache. Sentry's cost per model shows where the money went: Kimi-K3 cost $4.46 of the $5.58, on 22% of the input tokens.
- Conversations: one game is one conversation id, so the record runs are 30 conversations of 24 turns each. [uptimearchitect's entry](https://dev.to/uptimearchitect/a-chat-template-silently-dropped-my-agents-tools-sentrys-token-counts-caught-it-37n4) found the same hand-off as the third trace above in their agent's transcripts. An empty reply drawn under its own trace would make a silent turn obvious there.
- What the spans leave out: the model's reasoning (`sentry_sdk/integrations/openai_agents/utils.py` records message and tool call items, and a reasoning item is neither), and the finish reason, which none of the 2,190 `gen_ai.chat` spans in my record runs has (`tools/finish_reasons.py` asks Sentry). Nebius sent a reasoning token count in none of my 50 resends either, so a span's 0 reasoning tokens doesn't mean the model didn't reason. Either would show what turn 7's last call did with its 37 tokens.

## What it cannot do

- The table checks that a die paid for a change, and only once. It doesn't check that the die hit the right creature: GLM-5.3-Flash dealt a goblin's own blade roll to the goblin, then narrated it falling dead.
- The game master still decides whether a turn needs a die. Release v2 skipped one in 6 of the 270 turns my script marks as needing a roll (v1: 39).
- The narration check finds about one contradiction in three, so its counts are floors. Claude Opus 5.5, as a separate agent told to read only a packet with no release, model or check output, labelled 100 turns blind, and the check caught 5 of the 15 contradictions, with no false alarm. A turn it misses reaches the player as the model wrote it. The dice and hit points come from the table and the spans, so those counts are exact.
- A death told without a name, like "Grisk is gone", still slips past the checks in about 1 turn in 20 (the blind sample is in `results/README.md`).
- Every graded game here is scripted. No group has played a whole session with it yet.

## Check it yourself

- Open the replay, open any die, read its span back from Sentry and match it to the session file. Then play one turn on the table.
- Turn 7's last call, sent again from Sentry's copy of its request: `tools/resend_last_call.py`, and its 50 answers in `results/turn7_last_call.json`.
- The pre-registered test and its score: `results/preregistered.json`, `results/expected_vs_found.json`. The grade that reads the spans through Sentry's API: `eval/from_sentry.py`.
- Every figure in this post is recomputed from the run files and Sentry's saved answers by `tools/check_claims.py`, and the build fails when one drifts.

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
