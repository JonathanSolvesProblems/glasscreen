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
