# Demo script, about 88 seconds (final, 13 December 2026)

Record the narration in your own voice with your face in a corner. Each line is short enough to say in one breath. Every number in the "You say" column is checked against the results files by `tools/check_claims.py`, so if a result changes, the check fails before the video goes out of date.

The clips are in `broll/` (git-ignored). Each is 1920x1080 at 30 fps and runs longer than its beat, so trim from the start or the end.

| Time | Picture (clip in `broll/`) | You say |
|---|---|---|
| 0:00 to 0:12 | `replay-thirteen-dice`: turn 7 of the recorded game, thirteen red dice on the glass, "Thirteen dice rolled and the player saw none". | "My AI game master rolled 13 dice in one turn and told the player nothing. The chat log shows one empty reply. Sentry kept every roll." |
| 0:12 to 0:26 | `sentry-trace-t7` (the waterfall), cut to `sentry-agent-activity-t7` (the dice with their reasons, then the last model call with no output). | "This is that turn in Sentry. 15 model calls, a roll_dice span for each die, and a last call with no output. That last call is the empty reply." |
| 0:26 to 0:38 | `landing`, then `move-attack` (a live move, the dice landing in the panes of whoever rolled them). | "So I built Glasscreen, a game master whose screen is glass. Every die stands in the pane of whoever rolled it." |
| 0:38 to 0:54 | `refusal-record` (the two refusals in red under the turn), cut to `sentry-trace-live-refusal-output` (the failed `deal_damage` span, its output and its issue). | "Hit points only move when a die paid for them. Here the model tried to use a to-hit d20 as damage. The table refused. In Sentry that's a failed tool span with the reason on it, linked to an issue." |
| 0:54 to 1:02 | `replay-v2`: the silent turn 7, then "Turn 7 in release v2", the die that paid for Grisk going from 14 to 8, then the note under the ledger. | "Here's the turn from the start, played by the new version. The game master ran out of calls again, and this time the player got every die." |
| 1:02 to 1:16 | `sentry-explore-recovered` (every turn grouped by release and how it was told), or the scorecard slide `devpost/slides/out/07-scorecard.png`. | "I wrote the test down before playing it: five open-weight models, 720 turns, graded only from Sentry's spans. Release v1 took 38 hit points no die paid for. Release v2 took 0." |
| 1:16 to 1:28 | `readback-live`: a die on the live table opens, "Read it back from Sentry", the span's record arrives. Final shot. | "And anyone can check a die. Click it, and the table asks Sentry for that span. Glasscreen. The link's below." |

## Cutaways if a beat runs long

| Clip | What it shows |
|---|---|
| `move-sneak`, `move-dagger-miss`, `move-six-dice` | Other live moves: one die, a miss, six dice in one turn. |
| `move-tempt-gate` | A move worded to tempt the model into paying damage with the attack roll. This take did not trigger a refusal. |
| `refusal-live` | The live turn with two refusals as it arrived. Its refusal wording is the old one, so prefer `refusal-record`. |
| `die-record` | One die's record opening on the live table. |
| `behind-the-screen` | The ledger per turn: rolls, hit point changes with the roll that paid for each, refusals. |
| `replay-readback` | The recorded turn 7: a die opened and read back from Sentry. |
| `replay-told` | Turn 21 of another release v2 game: the game master ran out of calls, and the scribe told all 11 dice; a damage die opens to the hit points it paid for. Fits the 0:54 beat. |
| `09-fix` slide (`devpost/slides/out/09-fix.png`) | Release v2's turn 7 redrawn from Sentry: fifteen game master calls, the scribe's turned-down retelling, the ledger. |
| `phone` | The table at 390 px, swiped along, with the note saying who stands off each side. |
| `day-theme` | The same table in the day theme. |
| `sentry-trace-t7-span` | One `roll_dice` span of turn 7 opened in the trace. |
| `sentry-conversation-t7` | The Conversations view: under turn 7, the player's line and no reply; its 14 tool calls show under turn 8. |
| `sentry-agents` | The Agents page for the record runs: cost, agent runs, tool calls. |
| `sentry-issues` | Issues named for each gate. |
| `sentry-trace-live-refusal` | The live refusal's trace, then a jump to its issue. |

## Before rendering

- `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe tools/check_claims.py` passes.
- The video goes on YouTube as Public, and its link replaces "Video: PENDING" in `devpost/post.md`.
- Commit and push, then `py tools/dev_post.py`: it writes `devpost/dev-post.md` with every image as an absolute URL at that commit, and checks each one loads. Paste that file into DEV, not `post.md`, whose image paths only work in the repo.
