---
title: My AI game master rolled 13 dice and told the player nothing. Sentry kept every roll.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave. The player's line is "Keep going until the fight is over. What happens?" The reply is empty.

The game master is Glasscreen, an AI that runs a tabletop fantasy game. Every die it rolls sits on the screen beside whoever rolled it, and clicking one asks Sentry for the span that recorded the roll, so anyone can check a die without an account.

![Every die opens to the Sentry span that recorded it](devpost/slides/captures/live_receipt_post.png)
*The last of that turn's 13 dice, r25, read back from Sentry on the live replay page.*

Behind the empty reply, the game master rolled thirteen dice for four creatures and made 15 model calls. The 15th came back with 37 output tokens and no text or tool call. The OpenAI Agents SDK takes a reply like that as the agent's final answer, so the run ended as a success: the trace says "Issues 0", and nothing on it says why the model stopped. I call this a silent turn, an empty reply with no error, and any agent on the Agents SDK can have one.

![Turn 7 in Sentry's Agent Activity: the last model call wrote 37 tokens and has no output, and the trace has no issue](devpost/sentry/post/empty-output-t7.png)
*Turn 7 in Sentry's Agent Activity: "Issues 0", the 15th model call, 37 tokens out and no output, and the dice before it with the model's reason for each. Cropped and stacked from one screen.*

Sentry's OpenAI Agents integration records no finish reason and drops the model's reasoning text, so I added both to every chat span. Then I played the first 8 turns again in six games with the same model, 48 turns in all, one of them on turn 7's own seed. Eight of the 48 turns were silent. All eight ended on finish reason `stop`, and in all but one gpt-oss-120b had written the next roll in its reasoning instead of calling `roll_dice`, like `{"dice":"1d20+4","roller":"Brannoc","reason":"Attack Grisk with axe"}`. The finish reason belongs in Sentry's own integration, so I've proposed it upstream in [getsentry/sentry-python#8532](https://github.com/getsentry/sentry-python/issues/8532). Sentry also merged a fix of mine on 15 December, for agent traces its list showed as costing $0.00: [getsentry/sentry#134646](https://github.com/getsentry/sentry/pull/134646).

![A silent turn's last model call in Sentry: finish reason stop, and the roll it never made written in its reasoning](devpost/sentry/post/finish-reason-t7.png)
*A different trace from the one above: turn 7 played again on 15 December, on its own seed with the same model and lines, and silent again. Its last model call wrote 44 tokens and no reply, with finish reason `stop`, and the span's attributes, filtered on "reason", show the roll it wrote in its reasoning instead of calling `roll_dice`. Issues 1 is GLASSCREEN-G, the warning I added for an empty reply.*

The game's second release, v2, stops trusting the model to finish: when the game master ends a turn with no reply, silently or with an error, another agent, the scribe, or failing that the table's own ledger, tells the player the dice already rolled. Over 360 scripted turns per release, read from Sentry's spans, the dice rolled in turns with no reply fell from 69 to 7. v2 also makes every hit point change name the roll that paid for it, and the game refused 6 attempts to pay with the wrong roll.

## What I Built

People already play tabletop games with an AI as game master. Matt Evans tried it for [TechRadar in May 2025](https://www.techradar.com/computing/artificial-intelligence/i-played-dungeons-and-dragons-with-chatgpt-and-it-was-far-better-than-i-expected) and noticed that "none of the 'dice rolls' that ChatGPT fed me actually failed". In Glasscreen a die is a function call, and Sentry keeps a copy of what each call returned, so anyone can hold a number on the table up against the span that recorded it.

The game master is an open-weight model on Nebius, run by the OpenAI Agents SDK. Each turn it decides what to roll, for whom and why, and it can hand a character's lines to a second agent, NPC Voice. The table, my code that holds every die and hit point, keeps the ledger: every die, and every hit point change with the roll that paid for it.

- **Release v1** changes hit points with `change_hp`, by any amount, and whatever the game master writes goes to the player.
- **Release v2** changes them with `deal_damage` and `heal`, which take a roll id instead. The table refuses an unknown roll, an old one, a to-hit d20 used as damage, or a roll spent twice; I call that the gate. (A to-hit d20 decides whether an attack lands; a separate damage roll says how much it hurts.) v2 also reads the narration against the ledger (the narration check). When the words disagree with the table, or the game master leaves the turn without a reply, the third agent, the scribe, writes the reply from the ledger. If its version fails the same check, the table prints the ledger itself.

Most figures here come from two sets of games:

- **The record runs**, one per release from the same frozen commit: 15 scripted games of 24 turns each, 360 turns per release, from five open-weight models and three seeds. Turn 7 comes from v1's.
- **The six later games**, played on 15 December: release v1 and gpt-oss-120b again, the first 8 turns of seeds 7 to 12 (7, 8 and 9 are the record runs' seeds), with finish reasons and reasoning on every chat span.

## Demo

{% embed https://youtu.be/2SkXuvW4XO8 %}

- Play the table, no account: [glasscreen.jonathansolvesproblems.com](https://glasscreen.jonathansolvesproblems.com)
- Turn 7 on the replay, where any die reads its span back from Sentry: [glasscreen.jonathansolvesproblems.com/replay.html](https://glasscreen.jonathansolvesproblems.com/replay.html). Also [a turn the scribe told in full](https://glasscreen.jonathansolvesproblems.com/replay.html#told).

## Code

[github.com/JonathanSolvesProblems/glasscreen](https://github.com/JonathanSolvesProblems/glasscreen), MIT. `results/README.md` lists every run, every miss and why, including the ten outcomes I wrote down before the record runs (6 held). `tools/check_claims.py` recomputes every figure in this post from the run files and Sentry's saved answers, so [the build fails](https://github.com/JonathanSolvesProblems/glasscreen/actions) when one drifts.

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
- Since 15 December, every chat span also gets the two things the integration leaves off, read from Nebius's answer: `gen_ai.response.finish_reasons`, Sentry's own attribute for it, and the model's reasoning as `game.reasoning`. That's what explained turns like turn 7.
- A refused `deal_damage` returns `isError` with a category, `isRetryable: false` and the table's reason, so its span fails with the reason on it and opens an issue named for the rule it broke.
- An empty reply raises its own warning, "The game master sent an empty reply", so a silent turn shows up in Issues and not only in Explore. I added it after the record runs; in the six later games, Sentry opened it, GLASSCREEN-G, on all 8 silent turns, one event on each turn's trace.
- My Sentry project is private, so each die's record has a button. Press it and my server fetches that one span from Sentry with a read-only token, and the page prints Sentry's copy of the call.
- A `before_send_span` hook writes the cost attributes from Nebius's published prices, cached input at the cached rate, so every cost here is at Nebius's list prices.
- The grade reads Sentry's copy: `eval/from_sentry.py` pulls every turn's spans through Sentry's API, and my runner's own files are only compared against it, except for 5 turns that failed on a Nebius error before my code could mark them. Sentry has their spans but no error on them, so the count of turns with no reply comes from the runner's files.

The finish reason and the reasoning come from `record_completion` in `glasscreen/telemetry.py`, which runs on every chat completion inside the integration's own span (trimmed):

```python
span = sentry_sdk.get_current_span()   # the integration's gen_ai.chat span
span.set_attribute("gen_ai.response.finish_reasons", json.dumps([c.finish_reason for c in choices]))
extra = choices[0].message.model_extra or {}   # Nebius puts gpt-oss's reasoning here
span.set_attribute("game.reasoning", (extra.get("reasoning") or "")[:REASONING_CHARS])
```

One fix went into Sentry itself. Checking how Sentry prices a model it doesn't know, I found its list of agent traces showed such a trace as $0.00, as if the calls were free. My fix shows a dash instead, and Sentry merged it on 15 December: [getsentry/sentry#134646](https://github.com/getsentry/sentry/pull/134646). The finish reason belongs in Sentry's integration too, so I opened [getsentry/sentry-python#8532](https://github.com/getsentry/sentry-python/issues/8532) to propose it, and my pull request waits on the maintainers' answer.

Grouped by `game.recovered` in Explore, release v2's 360 turns show who finished each one:

| Who finished the turn | `game.recovered` | Turns |
|---|---|---|
| The game master, its reply as written | `no` | 312 |
| The scribe, after the game master sent no reply | `recap` | 17 |
| The table's ledger, after the game master sent no reply | `ledger` | 3 |
| The scribe, after the check rejected the game master's words | `rewrite` | 9 |
| The table's ledger, after the check rejected the game master's words | `ledger` | 15 |
| No one: an error before the attribute was set | (no value) | 4 |

So the scribe or the table's ledger finished 44: 20 the game master left without a reply (19 on an error, 1 silently) and 24 whose words the check rejected. Release v1 has no scribe, so 359 of its turns carry "no", the silent ones included, and 1 failed before the attribute was set.

![Sentry's Explore page: every turn span of the record runs, grouped by release and game.recovered](devpost/sentry/post/explore-recovered.png)
*Explore: the query and the group-by, then the results grid with the empty width between its columns cut away. `recap` is the scribe telling a turn the game master left without a reply, `rewrite` is the scribe redoing words the check rejected, and `ledger` is the table printing its ledger instead. "(no value)" is a turn that failed before the attribute was set.*

## What the Traces Showed

Two problems, both in the spans and not in the chat log.

**1. Turns that told the player nothing.** In 16 of release v1's 360 turns the player got no reply, and 8 of those had already rolled dice, 69 in all. 5 of the 16 were silent turns like turn 7. The other 11 failed with an error, 10 inside the Agents SDK and 1 a Nebius 529.

Turn 7 used all 15 calls a turn may make, but the limit didn't silence it: going over the limit fails with an error, which turn 7 never raised, and v1's other four silent turns stopped after 3, 8, 8 and 12 calls.

So I asked whether turn 7 could have gone another way. Sentry kept the 15th call's system prompt, the 73 messages before it and the tool list, so I sent those to the same model again, 50 times (`tools/resend_last_call.py`). It never wrote a reply. 41 times it asked to roll another die and once to change hit points. The other 8 times it spent its whole 1,200-token output budget reasoning and returned nothing, with finish reason `length`, which the Agents SDK turns into an error, and turn 7 raised nothing. The seventh turn of each of the six later games sent no reply either: four times silently, twice at the 15-call limit.

Sentry's copy isn't the whole call, though. Nebius counted my resend at 4,869 input tokens and the original 15th call at 5,710. Nebius returns gpt-oss's reasoning, and the Agents SDK sends it back to the model with the next call, but Sentry's integration keeps only messages and tool calls, in the request and in the response. So the 841 missing tokens are most likely that reasoning, and the resends replay what Sentry kept, not the exact call. That made the reasoning the place to look, and the six later games found the roll there.

Asking again doesn't help. I let the game master continue each silent turn's run once, with a note asking for the roll or the reply, on a new round of the six later games' seeds and turns. That round had 7 silent turns, and none of them got a reply out of it: 5 were still calling tools when their 6 extra calls ran out, and 2 went silent again (`results/resume.json`).

v2 doesn't ask the game master again: the scribe or the ledger told all 20 turns it left without a reply. 4 more failed on Nebius errors before the scribe could step in, and two of those four had rolled the 7 dice v2's players never heard about. v2 now retells a turn after a provider error too, and a test replays both.

The game master itself did worse in v2: it left 24 turns without a reply, against v1's 16. The `length` stop, where a model reasons until its output budget runs out and returns nothing (the Agents SDK raises that as an error), went from 7 turns to 15, all of them GLM-5.3-Flash and Kimi-K3, though v2 allows 2,000 output tokens to v1's 1,200. I haven't found why. The scribe hides that from the player; it doesn't fix the game master.

In turn 21 of another gpt-oss-120b game in release v2, the game master rolled 11 dice before it ran out of calls, and the scribe told the player all 11, with the hit points the table held. Its reply passed the check, and each of those dice opens to its span [on the replay](https://glasscreen.jonathansolvesproblems.com/replay.html#told).

![Turn 21 in release v2 on the replay: eleven dice on the table and the scribe's telling, which names every one](devpost/slides/captures/live_told.png)
*Turn 21 on the live replay: the game screen with its 11 dice, then the player's line and the scribe's reply, one line per die. r48's 2 damage was rolled but never dealt before the calls ran out.*

**2. Hit points no die paid for.** Release v1 took 38 hit points with no roll behind them, in 7 turns, and its narration never stated the amount. In release v2 the gate refuses a change no die paid for.

In turn 17 of a Qwen3-30B game, the model tried to damage Wisp, who had 12 hit points, with `r58`, the d20 that decided whether Grisk's club hit; its total of 20 would have been the damage. The table answered "r58 is a d20 (attack on Wisp); it decides whether a hit lands, it is not damage." Qwen rolled the club's 1d8+1, got 8, and Wisp went from 12 to 4.

Release v2 refused six hit point changes in all, two of them a d20 paid as damage like this one. Its 0 hit points without a roll is by design, since `deal_damage` only takes a roll id; the six refusals are what the gate caught.

![The refused deal_damage in Sentry: a failed tool span whose output is the table's reason](devpost/sentry/post/refusal-output.png)
*That refusal in Sentry: the trace, the timeline with the failed `deal_damage` ringed, the failed span, and its output, the table's reason. "Issues 1" is the gate's issue, which this refusal joined.*

**What the transcript can't show.** Read only the transcript, the player's lines and the replies they saw, and both problems disappear: the 8 turns that rolled dice and told the player nothing are 8 empty replies, and the hit points no die paid for sit inside ordinary narration that never states the amount. Sentry's own Conversations view has a gap of its own, which [uptimearchitect](https://dev.to/uptimearchitect/a-chat-template-silently-dropped-my-agents-tools-sentrys-token-counts-caught-it-37n4) also saw in their agent: turn 7 shows the player's line and no reply, and its 14 tool calls show up under turn 8.

![Sentry's Conversations view of the same game: turn 7 is the player's line and then the next turn](devpost/sentry/post/conversation-t7.png)
*Conversations, one game as one thread. Under turn 7 (trace 516501e9) there's the player's line and no reply. Its 14 tool calls show up under turn 8, before the reply to "We search the bodies", and turn 8 made no tool call.*

### The numbers

| The record runs, 360 turns each | Release v1 | Release v2 |
|---|---|---|
| Turns with no reply | 16 | 4 |
| Dice rolled in turns with no reply | 69 | 7 |
| Seconds per turn, median and 95th percentile | 4.9 and 16.4 | 8.0 and 33.9 |
| Input tokens and cost | 8,471,408 for $2.94 | 3,299,910 for $2.64 |

The table's dice, seconds and tokens are read from Sentry's spans, and its turns with no reply from my runner's files. v2 is slower, since a turn can go through the check and the scribe, and it costs about the same.

- v2's narration contradicts the ledger 26 times, in 17 turns, and v1's 6 times. All 26 are Qwen3-30B, and they reached the player: the narration check, as it ran then, couldn't read how Qwen states hit points. I fixed that reader after the record run, and the regrade found them. v1 has 6 because its narration rarely states hit points at all.
- v2 read 61% fewer input tokens, but it keeps only the last eight turns' words in its history where v1 keeps every tool call, so I don't credit the gate with the drop. Cost fell less, since 75% of v1's input came from Nebius's prompt cache, and v2 wrote 72% more output.

![Release v1 rolled 69 dice the player never heard about, from gpt-oss-120b and GLM-5.3-Flash; release v2 rolled 7, all from DeepSeek-V4.1-Flash](devpost/slides/out/04-models.png)
*Both releases by model, from the record runs' spans: dice rolled in turns with no reply on the left, hit points no die paid for on the right.*

## Traces and Screenshots

![Turn 7's trace in Sentry: the game.turn span, the Game Master's invoke_agent, and each chat call with its POST to Nebius and the roll it asked for](devpost/sentry/trace-t7.png)
*Turn 7's trace in Sentry's waterfall: `game.turn`, the Game Master's `invoke_agent`, then each `gen_ai.chat` call with its POST to Nebius and the `roll_dice` or `change_hp` it asked for. 46 spans, 10.01 seconds, Issues 0.*

![Sentry's Agents page for the record runs: estimated cost by model and agent runs by agent](devpost/sentry/post/agents.png)
*The Agents page. The game master ran 720 times, once per turn. The $5.58 comes from my hook's cost attributes, the same total my grade sums through Sentry's API, and Kimi-K3 spent $4.46 of it, on 22% of the input tokens.*

![Sentry's Issues list: refusals named for their gate, and narration that disagreed with the table](devpost/sentry/post/issues.png)
*Issues, across every environment. Each refusal is named for the rule it broke. "Narration contradicts the table" and "states a roll the table never made" are the check's catches; those turns went to the scribe or the ledger instead.*

## Bonus

- Broken tool calls: besides the table's 6 refusals, Sentry caught a model calling `roll_dice<|channel|>commentary`: gpt-oss writes in OpenAI's Harmony format, and it put one of its own channel tokens into the tool name. On the live table gpt-oss began a narration with `<|message|>`; the table strips those now and counts them as `game.channel_tokens`. And once a model called `give_item`, a tool the game master doesn't have, so the Agents SDK raised `ModelBehaviorError` and Sentry opened GLASSCREEN-A.
- Wasted tokens: turn 7's 15 calls read 71,869 input tokens to send an empty reply, 66,576 of them from the cache.
- Conversations: one game is one conversation id, so the record runs are 30 conversations of 24 turns each.
- What the spans leave out: none of the 2,190 `gen_ai.chat` spans in my record runs has a finish reason (`tools/finish_reasons.py` asks Sentry), and `sentry_sdk/integrations/openai_agents/utils.py` records message and tool call items, so a reasoning item never reaches Sentry. All 231 chat spans of the six later games have both, from `record_completion`.

## What it cannot do

- The table checks that a die paid for a change, and only once. It doesn't check that the die hit the right creature: GLM-5.3-Flash dealt a goblin's own blade roll to the goblin, then narrated it falling dead.
- The game master still decides whether a turn needs a die. Release v2 skipped a needed roll in 6 of the 270 turns my script marks as needing one (v1: 39).
- The narration check misses most contradictions, so its counts are floors. In 100 turns labelled blind by a separate Claude Opus 5.5 agent, the check caught 5 of the 15 contradictions the narration states outright and raised no false alarm. A turn it misses reaches the player as the model wrote it. The dice and hit points come from the table and the spans, so those counts are exact.
- Turn 7 itself, played again in release v2 with the same model, seed and line, used all 15 of its calls and failed. The check wrongly rejected the scribe's version over the phrase "dropping Grisk to 8 hit points", so the player got the table's ledger: Grisk was at 8 after the first of two hits, but the check reads every figure against the end of the turn, when he was at 2 of 14. It's [on the replay](https://glasscreen.jonathansolvesproblems.com/replay.html#v2).
- A death told without a name, like "Grisk is gone", still slips past the checks in about 1 turn in 20 (the blind sample is in `results/README.md`).
- Every graded game here is scripted. No group has played a whole session with it yet.

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
