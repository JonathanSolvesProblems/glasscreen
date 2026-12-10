---
title: My AI game master rolled 140 dice behind the screen. The spans saw every one.
published: false
tags: devchallenge, sentrychallenge, ai, agents
cover_image: devpost/slides/out/dev-cover.png
---

<!-- DRAFT, 10 Dec 2026. Every figure below comes from the untraced pilots or from spans captured locally, and is replaced by the traced runs read back from Sentry before publishing. Lines marked PENDING wait on the Sentry project. -->

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Two adventurers are deep in a goblin cave. The player types "Keep going until the fight is over. What happens?" and waits. Nothing comes back. Behind the screen, the AI game master had rolled twelve dice for four creatures and reached its limit of fifteen model calls before it wrote a word. The player never found out.

That is turn 7 of a recorded test game (the player's lines were scripted), and it is why I built Glasscreen.

## What I Built

Glasscreen is an AI game master whose screen is made of glass. A game master's screen hides the rolls; this one shows every die, standing in the pane of whoever rolled it, and each die opens to the Sentry span that recorded it.

It is for groups who have no game master and play with an AI one, and who want to know the dice were real.

- **The game master** is gpt-oss-120b on Nebius, run by the OpenAI Agents SDK. On each turn it chooses what to roll, for whom and why, through two tools: `roll_dice` and `deal_damage`.
- **The table** keeps its own ledger and refuses any hit point change no die paid for. `deal_damage` must name a roll id, and the table refuses an unknown roll, an old roll, a to-hit d20 used as damage, or a roll spent twice.
- **The check** reads the narration against the ledger. If the words say a goblin took 6 damage and the table took none, the turn goes to a second model, the scribe, which tells it again from the record. If the scribe's version also fails the check, the table prints the ledger itself.
- **The scribe** also tells any turn the game master stopped without telling, so dice are never rolled in silence.

![The cover: twelve red dice on the glass screen, none of them told to the player](devpost/slides/out/01-cover.png)

## Demo

- Play the table, no account: PENDING glasscreen.jonathansolvesproblems.com
- The recorded game above, turn by turn, every die openable: PENDING glasscreen.jonathansolvesproblems.com/replay.html
- Video: PENDING

## Code

PENDING github.com/JonathanSolvesProblems/glasscreen

## How I Traced My Agent with Sentry

- **SDK:** `sentry-sdk` with its OpenAI Agents integration. That gives an `invoke_agent` span for the game master, a `gen_ai.chat` span per model call with tokens, and an `execute_tool` span per tool call with its arguments and result.
- **My own span:** each turn runs inside a `game.turn` span carrying what the table recorded: `game.rolls`, `game.gate_blocks`, `game.recovered` (whether the scribe told the turn) and the narration the player saw.
- **Cost:** Sentry prices a chat span by matching the model name, and Nebius's open-weight names come out at $0. A `before_send_span` hook writes Sentry's cost attributes on every chat span from Nebius's published per-token prices.
- **Conversations:** one game is one conversation id, so a whole session reads as one thread. PENDING screenshot.
- **Refusals are errors:** a refused `deal_damage` returns `isError` with a category, `isRetryable: false` and the table's reason, so its span fails in the trace with the reason on it.
- **Offline mode:** with no DSN, `GLASSCREEN_SPAN_DUMP` writes the envelopes the SDK would have sent to a file. The pilots below were graded that way, from the spans alone, before the Sentry project existed.

![One turn as spans: 11 model calls, 10 tool calls, one refused](devpost/slides/out/03-waterfall.png)

## What the Traces Showed

I ran five open-weight models on Nebius through the same 24 scripted turns of one adventure, two seeds each, first with release v1 (no glass screen, no gate) and then with v2.

1. **Dice rolled in silence.** Release v1 rolled 140 dice in turns where the player was told nothing; gpt-oss-120b alone rolled 77. The cause was the step limit: the game master rolled, hit its limit of fifteen model calls, and the run ended with no reply. The transcript shows an empty turn. The `execute_tool` spans show every die. Fix: the scribe tells any untold turn from the ledger. Release v2: 0.
2. **Hit points with no die behind them.** Release v1 took 34 hit points that no die paid for. Fix: the gate. Release v2: 0. It still gets tested. In the waterfall above, gpt-oss-120b tried to wound Brannoc with `r16` before it had rolled `r16`. GLM-5.3-Flash tried to pay a 22-point wound with the d20 that only decided the hit, against a fighter with 12 hit points. Both refusals are in the traces, with the reason the model read and what it did next.
3. **My own eval runner was wrong, and the spans were right.** One pilot's summary said 0 dice rolled in silence. Graded from its spans alone, it was 27, in four turns. The scribe had run out of tokens, the exception escaped the turn, and my runner saved each failed turn with no rolls. Fixed the next commit; the check run after it, graded from the spans, had 86 dice and 0 rolled in silence.
4. **Words that disagree with the table.** Qwen3-30B wrote "His dagger bites deep, dealing 6 damage." It had rolled the 6 (`r8`) and never called `deal_damage`, so the table took nothing. That led to the check.
5. **Tokens and cost.** Every model call in a turn re-sends the turn so far: in the waterfall's turn, input grows from 1,852 tokens on the first call to 4,118 on the last of 11. Kimi-K3 twice ended a turn with `finish_reason=length` and no output, because its reasoning used the 2,000-token budget; the scribe told both turns. The 48-turn check run cost $0.83. PENDING: per-turn latency and cost by model from the AI Agents dashboard.

![Release v1 rolled 140 dice the player never heard about. Release v2 rolled none](devpost/slides/out/02-models.png)

## Traces and Screenshots

PENDING, from the Sentry project:

- the AI Agents dashboard, Overview, Models and Tools
- the trace of a refused turn, with the failed `deal_damage` span open
- a ghost turn from release v1 beside the same turn in v2
- the Conversations view of one game

![The table refused 22 damage paid with a to-hit roll](devpost/slides/out/04-refusal.png)

![My eval runner counted 0. The spans counted 27](devpost/slides/out/05-spans.png)

![The narration dealt 6 damage the table never took](devpost/slides/out/06-undealt.png)

![Open any die to read the span that recorded it](devpost/slides/out/07-receipt.png)

## Bonus

- **Broken tool calls:** the gate's refusals, as failed `execute_tool` spans with a structured reason the model reads and acts on.
- **Wasted tokens:** the context each call re-sends, and the turns a reasoning model spent on thinking with nothing left to say.
- **Conversations:** one game, one conversation id. PENDING screenshot.

## What it cannot do

- The gate stops the table changing without a die. It cannot stop the narration from saying something; the check catches the numbers it can read, and a turn it cannot fix is printed from the ledger.
- The pilots used scripted player turns, not people. PENDING: a session played by people who are not me.
- Every figure in this post is recomputed from the run files by `tools/check_claims.py`, which fails the build when a number here drifts from the data.

![Every figure in the write-up is recomputed from the run files on each push](devpost/slides/out/08-honesty.png)

Built by Jonathan Andrei. More of what I build at [jonathansolvesproblems.com](https://jonathansolvesproblems.com).
