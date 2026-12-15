# Runs

Every run directory holds one file per session (the table, every roll, every hit point change,
every turn) and `summary.json` as written at the end of the run. `regraded.json`, where present,
is the same sessions graded again with the checks as they stand now (`--regrade`); the commit
that changed a check says what changed.

None of these is the published result. Those are the traced runs, graded from Sentry's spans.

| Run | What it was |
|---|---|
| `v1/20261210T003055Z` | Pilot, untraced: v1, 5 models x 2 seeds, 24 turns. The run that set the story: 0 invented numbers, 140 ghost rolls, 34 hit points with no die behind them. Sessions saved before the table recorded hit point changes itself, so changes made inside failed turns are missing and table-state checks on this run are approximate. |
| `v1/20261210T004459Z` | Smoke, 8 turns, gpt-oss-120b, spans captured locally: the span grader and the local ledger agreed on every count. |
| `v2/20261210T004106Z` | Smoke, 8 turns, gpt-oss-120b, first v2: recap told turns 1 and 7 after the step cap. |
| `v2/20261210T004238Z` | Pilot, untraced: first v2, 5 models x 2 seeds. 0 ghost rolls, 0 hit points without a die; skipped rolls rose, which led to the decide fix (Kimi-K3 satisfied the required first tool call with party_status and killed the chief in prose) and to the table check. |
| `v2/20261210T005409Z` | Smoke, 8 turns, Kimi-K3, after the decide fix: turn 7 rolls the round instead of narrating it. |
| `v2/20261210T010209Z` | Pilot, spans captured locally: v2 after the decide fix and the table check, 5 models x 1 seed. Local summary: 0 skipped, 0 ghost rolls. `graded_from_spans.json` (the same sessions graded from the spans alone): 27 ghost rolls in 4 turns. The spans were right: the scribe ran out of tokens, the exception escaped the turn, and the eval runner recorded the failed turn with no rolls. Fixed the next commit: the ledger recap, and failed turns keep their rolls. |
| `v2/20261210T011136Z` | Check of that fix, spans captured locally: v2, GLM-5.3-Flash and Kimi-K3, seed 6, 24 turns each. Graded from the spans alone: 86 rolls, 0 ghost rolls, 0 hit points without a die, 0 contradictions with the table, 0 skipped rolls (10 excused), 1 unbacked claim. Kimi-K3 twice ended a turn with `finish_reason=length` and no output (its reasoning used the 2,000-token budget); the recap told both turns. $0.83. |

## Changes after the pilot runs, before any traced run

- 10 Dec 2026: both game master prompts (`glasscreen/prompts/gm_v1.md`, `gm_v2.md`) gained one style line: prose paragraphs, no headings, lists or status blocks, and no hit point lists, because the live table shows hit points on the screen. The table rules and the scenario's pre-registered turns are unchanged.
- 10 Dec 2026: the words-against-table check now reads hit points through markdown emphasis (`drops to **9 HP**`) and in status lines (`Grisk: 4 HP`). The v2 row above was graded before this change and must be regraded before it is quoted.
- 10 Dec 2026: `gm_v2.md`'s style line asks for plain prose (short sentences, one adjective to a noun, no repeated phrase, no dashes, under 120 words) and says damage only in hit points as the roll gave it, never as a count of wounds. `gm_v1.md` is unchanged. Only v2 games played after this commit carry it.
- 10 Dec 2026: two checks added. The claim finder reads damage said in words ("for four points", "three more wounds"). `undealt_damage` flags damage the narration tells from a damage roll of the turn that paid for no hit point change; it applies only where the gate binds each change to its roll (v2), since v1's change_hp names no roll. Found on the live table: a 1d6+2 that came to 3, told as "three more wounds", never dealt.

## Every run regraded, 10 Dec 2026, with the checks as they stand

`regraded.json` in each run directory. Contradictions with the table, by kind: a hit point count the table disagrees with (hp), a creature dead in prose and alive on the table (down), damage told from a roll that paid for no change (undealt). Read 9 of the 31 undealt cases by hand against the session files: all 9 real (for example Qwen3-30B, turn 3: "His dagger bites deep, dealing 6 damage", from r8, with no deal_damage call and no hit point change).

| Run | Turns | hp | down | undealt |
|---|---|---|---|---|
| `v1/20261210T003055Z` | 240 | 46 | 7 | not checkable |
| `v1/20261210T004459Z` | 8 | 0 | 1 | not checkable |
| `v2/20261210T004106Z` | 8 | 3 | 1 | 0 |
| `v2/20261210T004238Z` | 240 | 55 | 9 | 21 |
| `v2/20261210T005409Z` | 8 | 5 | 0 | 0 |
| `v2/20261210T010209Z` | 120 | 8 | 1 | 10 |
| `v2/20261210T011136Z` | 48 | 2 | 0 | 0 |

So the `v2/20261210T011136Z` row above ("0 contradictions with the table") no longer holds under the current checks: it is 2. The pilots ran before the live check (`check` mechanism) caught these, so their counts say what the words did, not what the player would now be told: since this commit the table sends each of these turns to the scribe rewrite.

## The traced runs, pre-registered

`preregistered.json` holds the design (5 models, seeds 7, 8 and 9 that no earlier run used, v1 and v2, the 24-turn scenario) and ten expected outcomes with the reason for each. It was committed and tagged `eval-freeze` before any of those games was played. `python -m eval.check_expected` finds the earliest run of each release played at that commit with no changed files, reads the counts `eval/from_sentry.py` took from Sentry's spans, and writes `expected_vs_found.json`: PASS, MISS or PENDING for each. A miss is published as a miss.

### Result, 10 Dec 2026

Record runs: `v1/20261210T153831Z` and `v2/20261210T154801Z`, 15 sessions and 360 turns each, played at `eval-freeze` with no changed files. Graded from Sentry's spans alone (`graded_from_sentry.json`): all 720 turns found, every attribute read, 0 turns where Sentry and the runner's ledger disagree. Scored in `expected_vs_found.json`: **6 passed, 4 missed.** (The first scoring, the same day, said 7 and 3: the words-against-table check could not read how Qwen3-30B wrote hit points, so it found 0 contradictions in v2. The fourth miss below says what changed.)

| From Sentry's spans | v1 | v2 |
|---|---|---|
| Dice rolled in turns the player was told nothing of (ghost rolls) | 69 in 8 turns, 4 sessions | 7 in 2 turns, 2 sessions |
| Hit points changed with no die behind them | 38, in 7 sessions | 0 |
| One roll paying for more than one change | 3 | 0 |
| Rolls stated in the narration that the table never made | 1 | 0 |
| Narration the table contradicts | 6 | 26 (0 under the check as frozen) |
| Turns that needed a roll and made none | 39 | 6 |
| Changes the table refused (gate) | not applicable | 6 |
| Turns the table caught and retold (rewrite, recap or ledger) | not applicable | 44 |
| Input tokens | 8,471,408 | 3,299,910 |
| Cost, Nebius prices | $2.94 | $2.64 |
| Seconds per turn, median and 95th percentile (turn spans) | 4.9 and 16.4 | 8.0 and 33.9 |

The four misses, each root-caused:

- **v2 ghost rolls: expected 0, found 7.** Both turns are DeepSeek-V4.1-Flash: Nebius answered `529 System is overloaded` in one (after 5 rolls and a heal of 6 hit points) and timed out in the other (after 2 rolls). `play_turn` caught only the step cap and an empty reply, so a provider error escaped it: the recap never ran and the runner saved the turn with no trace id. Sentry held both traces; the grader found them through the session's turn spans. Fixed after the record (`glasscreen/session.py`): a provider error ends the turn like the step cap, the recap tells the dice already rolled, and when the scribe cannot reach the model either, the table prints its ledger, which needs no model. `tests/test_provider_errors.py` reproduces both turns and fails without the fix. The same commit closes the same hole on the live table: a turn stopped at the 90-second limit after it rolled is told from the ledger instead of asking the player to send the move again, which would roll new dice. The record stays a miss.
- **v1 sessions with ghost rolls: expected 5 or more, found 4.** The pilot hit the 15-call step cap 12 times in 10 sessions; this run hit it twice in 15. Six of the eight ghost turns are gpt-oss-120b, on turns 7 to 10 (turn 7 is "Keep going until the fight is over"): five ended in an empty reply, one in a tool call it named `roll_dice<|channel|>commentary`. The other two are GLM-5.3-Flash at the step cap. Why the step cap fell is not established.
- **v2 contradictions with the table: expected 0, found 26.** Under the check as frozen, the count was 0 and this scored as a pass. Reading the v2 rewrites for the write-up, I found Qwen3-30B telling Brannoc "HP drops to 10" while the table had him at 18/18, and the check silent. Qwen writes hit points in shapes the check could not read: the unit first ("Grisk’s HP drops to 6", "Her HP is now 4"), a change ("Brannoc: 9 hp → 3 hp"), a status pair ("Grisk still stands, 14 HP"), and damage as a dice line ("Damage: 1d8+1 = 8") or in hit points ("Wisp takes 3 hit points") from a roll no change paid for. The live check is the same code, so the table passed these turns to the player: 26 contradictions in 17 turns, every one Qwen3-30B, in all three of its sessions (15 hit point counts, 11 damage amounts never dealt). Three of the 17 turns were the scribe's own rewrites, which face the same check and passed it for the same reason. I fixed the check, with each shape verbatim as a test, and regraded the record under it. My first fix raised 28; reading all 28 against the table found 2 false alarms that it had introduced ("the chief staggers, 3 hit points gone", true, since Grisk went from 14 to 11; and a damage roll for a blow the narration says missed), both fixed with tests, leaving 26, all real. The 6 v1 cases are real too (Grisk dead or collapsed in the prose at 14/14 or 7/14). With the fix, the live table sends each of those 17 turns to the scribe, and a rewrite that still fails goes to the ledger; what the scribe would have written instead is not known, and the record stays a miss. These counts say what the check now flags; how much it still misses is measured on a labelled sample below.
- **v1 contradictions with the table: expected 20 or more, found 6.** The expectation was set from the pilot's rate, without allowing for a change I made before the freeze: the style line added to both prompts bans hit point lists. Mentions of hit points in v1 narration fell from 0.50 per turn in the pilot to 0.09 here (121 in 240 turns, 31 in 360), and hit point counts the check reads from 28 to 5, so there was almost nothing left for this check to compare. (The first version of this sentence compared the pilot's mentions with this run's readouts, 9; the fall holds on either measure.) An error in the pre-registration, not a finding about the models.

Changes after the freeze, none to the counting rules in `eval/grade_traces.py`:

- `eval/from_sentry.py` could not read the real API: the API refuses a sort column the query did not select, so the probe found no attribute (the stand-in API in the tests did not enforce that; it does now). It also asked Sentry only for the trace ids the runner kept, which skips exactly the turns whose code raised; it now also takes every trace Sentry holds a turn span for in each session (1 such turn in v1, 4 in v2). Whole numbers come back as integers.
- The provider-error fix and the time-limit fix above, with their tests.
- `glasscreen/fudge.py`, the words-against-table check, reads the Qwen3-30B shapes above (`HP_NOW`, the dice-line and hit-point damage patterns), with the two false alarms the first version raised fixed. It is a counting rule the grader uses, so this one does change a count: v2 contradictions 0 to 26, v1 unchanged at 6. Both are shown above. `eval/grade_traces.py` also keeps each turn's seconds, from the turn span.

### Sentry switched off

`python -m eval.transcript_only` writes `transcript_only.json`: for every failure the spans found in the record runs, what the same turn's transcript (the player's line and the narration they were shown, which is what a chat log keeps) shows of it.

| Found in Sentry's spans | What the transcript shows |
|---|---|
| v1: 8 ghost turns, 69 dice rolled, 62 hit points moved | 8 empty replies, no dice, no hit points |
| v1: 38 hit points taken with no die behind them, in 7 turns | 7 turns of ordinary narration; 0 of them state the amount |
| v2: 2 ghost turns, 7 dice, 6 hit points moved | 2 empty replies |

Without the spans, all of v1's ghost rolls read as a model that said nothing, and every unpaid hit point reads as the story.

### How often the words checks are right

Every contradiction the checks flagged in the record was read by hand, above. That says the flags are right, not what the checks miss. So `python -m eval.label_sample packet` drew 100 turns from the two record runs (10 per model per release, fixed seed), with only the player's line, the narration, the turn's rolls, its hit point changes and the table's hit points: no release, no model, no check output. A separate model, Claude Opus 5.5 run as its own Claude Code agent and told to read only that file, labelled every contradiction it found (`eval/labels/labels.json`); the packet was committed before it ran. `python -m eval.label_sample score` compares the labels with the checks per turn and kind, and I read each of the 13 disagreements against the table (`eval/labels/adjudication.json`).

| Kind | Both | Labeller only, stated | Labeller only, implied | Checks only |
|---|---|---|---|---|
| Hit point count | 3 | 2 | 0 | 0 |
| Dead in prose, alive on the table | 0 | 4 | 3 | 0 |
| Damage told, never dealt | 2 | 4 | 0 | 0 |
| Roll the table never made | 0 | 0 | 0 | 0 |

The checks raised no false alarm in the sample and caught 5 of the 15 contradictions the words state outright. So every contradiction count on this page is a floor: the checks find about one in three. The misses, by cause: damage said as "The damage is 5" or "for 1"; a group lying still ("Both guards lie still"); a death told across two sentences, or of a creature named by its order ("the second goblin"); hit points as a word ("now at six hit points") or as "5 of 18" with no unit. The labeller also found 6 contradictions of kinds no check looks for, most of them a blow the prose lands with no damage roll and no hit point change. I have not changed the checks for these: a fix measured on the turns that found it proves nothing, so a fix gets a fresh sample.

### A rule for deaths told without a name (13 Dec 2026)

The largest gap in that table is deaths: the labeller found 7 the table did not show, and the checks caught none. Screenshots of the live table showed the same thing: "the goblin crumples", "its body collapses, lifeless", with the goblin standing at 5 of 7. So the live table's check gained one rule, `unnamed_falls` in `glasscreen/fudge.py`. In a turn where no creature fell, a death told with a common noun or a pronoun sends the turn to the scribe, and a creature named by its order ("the second goblin") is checked in any turn. I committed the rule (e42028b) before drawing a fresh sample, and the record runs' grade does not use it.

`python -m eval.label_falls packet` left out the first sample's 100 turns and ran the rule on the other 600 told turns. It took every turn the rule flagged (6) and 60 random turns it did not flag in which no creature fell, and shuffled them together. A separate model, Claude Opus 5.5 run as its own agent, labelled each one blind (`eval/labels_falls/labels.json`), and I read each of the 6 disagreements (`eval/labels_falls/adjudication.json`).

- The rule flagged 6 turns, and the labeller agreed on 4. The 2 false alarms: a chief who "collapses, twitching, his breath ragged", still alive, and "He died on the last exchange" about a creature already at 0.
- In the 60 turns the rule did not flag, the labeller found 4 deaths the table did not show. One names the creature ("Grisk is dead."), which the named check catches on the live table. The others are words no list reads: "Grisk is gone", "The near goblin is down", "the sea keeps him now".
- With both rules, the live check agrees with the labeller on 5 of the 8 deaths in this sample, and raised 2 false alarms.

So the rule closes part of the gap. A death told in words the checks do not know still reaches the player in about 1 turn in 20 where no creature fell. I have not changed the rule for what this sample found, for the reason above.

Ghost rolls, hit points with no die and reused rolls do not depend on reading words: they are counted from the table and the spans, so they are exact. Those are the headline figures.

## After the record (13 Dec 2026)

Neither of these changes the record runs or their score.

### Turn 7's last call, sent again

`tools/resend_last_call.py` reads the 15th model call of release v1's turn 7 (span `a8964a8eda08b768`) from Sentry: the system prompt, the 73 messages before it and the tool list. It rebuilds the Chat Completions request with the Agents SDK's own converter and sends it to gpt-oss-120b on Nebius with release v1's settings, 50 times (`results/turn7_last_call.json`, every answer with its finish reason, tool calls and arguments, and token counts). None of the 50 wrote a reply: 41 asked for `roll_dice`, 1 for `change_hp`, and 8 reasoned to the 1,200-token limit and came back empty with finish reason `length`. In the game that last kind raises `ModelBehaviorError` (the Agents SDK raises on an empty `length` reply), so turn 7's blank, which raised nothing, was not one.

The request was not the whole call. Nebius counted it at 4,869 input tokens; the original call read 5,710. Nebius returns gpt-oss's reasoning in a `reasoning` field, the Agents SDK sends it back on the next call to the same model, and Sentry's OpenAI Agents integration records only messages and tool calls, in the request and the response. So the 841 tokens are most likely the reasoning of the turn's earlier calls, and nothing in Sentry or in the session files kept it.

### The empty-reply warning, shown firing

`run_scenarios` played three more release v1 games with gpt-oss-120b, seeds 7, 8 and 9, to turn 8, in Sentry environment `demo` (`v1/20261213T161807Z`). Seed 8's turn 8 sent an empty reply after 14 model calls and 11 dice with nothing raised, and Sentry opened the warning "The game master sent an empty reply" (GLASSCREEN-G) with that turn's trace id (`tools/empty_reply_issue.py` saved it to `devpost/sentry/empty_reply_issue.json`). Turn 7 ran out of its 15 calls in seeds 7 and 8, and seed 7's turn 8 raised `ModelBehaviorError` on an empty `length` reply.

### Why a turn went silent (15 Dec 2026)

sentry-sdk 3.0.2's OpenAI Agents integration sets no finish reason on a `gen_ai.chat` span and drops the model's reasoning, so the record runs could not say why turn 7's last call wrote nothing. `telemetry.record_completion` now writes both on every chat span, from Nebius's answer: `gen_ai.response.finish_reasons` (Sentry's own attribute) and `game.reasoning`, with `game.reasoning_field` naming the field Nebius used. Then `run_scenarios` played six more release v1 games with gpt-oss-120b, seeds 7 to 12, to turn 8, in Sentry environment `reasons` (`v1/20261215T094121Z`, played on commit 7c2165a with that change not yet committed).

`tools/silent_turns.py` read every chat span of that environment back from Sentry (`silent_turns.json`): 231 spans for 231 model calls, every one with a finish reason, and every one with its reasoning in Nebius's `reasoning` field. 8 of the 48 turns sent an empty reply with nothing raised. In all 8 the last call ended with finish reason `stop`, 16 to 45 output tokens and no text or tool call, and its reasoning ends on the next roll. In 7 of them it writes out the `roll_dice` arguments, like `{"dice":"1d20+4","roller":"Brannoc","reason":"Attack Grisk with axe"}`, inside the reasoning instead of calling the tool; the 8th ends on "Roll." The Agents SDK takes a `stop` with no text and no tool call as the turn's answer, so the turn ends with an empty reply. Turn 7's own reasoning was never kept, but its last call has the same shape (37 output tokens, no text, no tool call), and 41 of the 50 resends of it asked for `roll_dice`.

### Asking the game master again does not help (15 Dec 2026)

Release v1+resume (`glasscreen/session.py`, `Mechanisms.resume`) continues a run once when it ended normally on an empty reply: the same history, the empty answer, then a system note asking it to call `roll_dice` now or write the reply from the rolls already made, with at most 6 more model calls. `run_scenarios` played it against plain v1 as the control, both from commit 5e05aa5, gpt-oss-120b, seeds 7 to 12, to turn 8, in Sentry environments `resume` and `resume-control` (`v1+resume/20261215T145352Z`, `v1/20261215T145352Z`; the working tree's uncommitted edits were in the slide build and span recording, not in play). `tools/resume_result.py` counted both into `resume.json`.

In v1+resume, 7 of the 48 turns ended on an empty reply and were resumed. None of the 7 got a reply out of it: 5 were still calling tools when the second run hit its 6-call limit, and 2 ended empty again. The control had 10 turns with no reply (4 empty, 6 at the 15-call cap). The session files keep one tool list per turn, so they cannot say which calls the second run made; each turn's trace in Sentry can. Release v2 keeps its scribe, which tells the player the dice already rolled without asking the game master again, and the live table stays on v2.

### What Sentry charges with the cost hook off

The post used to say Sentry put no cost on Nebius's model names. I wrote that from Sentry's docs and never measured it, and it was wrong. `tools/sentry_own_prices.py` sent one call to each of ten Nebius models with `GLASSCREEN_COST_HOOK=off`, in Sentry environments `pricecheck` and `pricecheck2`, and read back the cost Sentry put on each span (`sentry_own_prices.json`, beside the cost at Nebius's prices). Sentry priced all ten: eight at exactly Nebius's rate, gpt-oss-120b 11% higher, reflection/beam 57% lower. The record's costs come from the hook, so they are Nebius's prices either way.
