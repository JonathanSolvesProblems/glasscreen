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
