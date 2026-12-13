# Demo script, about 90 seconds (13 December 2026)

Record the narration in your own voice with your face in a corner. Each line is short enough to say in one breath. Every number in the "You say" column is checked against the results files by `tools/check_claims.py`, so if a result changes, the check fails before the video goes out of date.

The clips are in `broll/` (git-ignored). Each is 1920x1080 at 30 fps and runs longer than its beat, so trim from the start or the end.

| Time | Picture (clip in `broll/`) | You say |
|---|---|---|
| 0:00 to 0:12 | `replay-thirteen-dice`: turn 7 of the recorded game, thirteen red dice on the glass, "Thirteen dice rolled and the player saw none". | "My AI game master rolled 13 dice in one turn and told the player nothing. The chat log shows one empty reply. Sentry kept every roll." |
| 0:12 to 0:30 | `sentry-trace-t7` (the waterfall), cut to `sentry-agent-activity-t7` (the dice with their reasons, then the last model call with no output). | "This is that turn in Sentry. 15 model calls, a roll_dice span for each die, and a last call with no output. Nothing raised, so the trace shows zero issues. Sentry kept that last call's messages, so I sent them again, 50 times. The model never wrote a reply." |
| 0:30 to 0:40 | `landing`, then `move-attack` (a live move, the dice landing in the panes of whoever rolled them). | "That game master is Glasscreen, and its screen is glass. Every die lands beside whoever rolled it." |
| 0:40 to 0:55 | `refusal-record` (the two refusals in red under the turn), cut to `sentry-trace-live-refusal-output` (the failed `deal_damage` span, its output and its issue). | "In the new release, hit points only move when a die paid for them. Here the model tried to use a to-hit d20 as damage, and the table refused. In Sentry that's a failed tool span with the reason on it, and an issue." |
| 0:55 to 1:05 | `replay-told`: turn 21 of another release v2 game, eleven dice on the glass, the scribe's reply naming each one. | "And when the game master runs out of calls, another agent, the scribe, writes the reply from the dice. Here the player got all 11." |
| 1:05 to 1:18 | The scorecard slide `devpost/slides/out/07-scorecard.png`, or `sentry-explore-recovered`. | "I wrote the test down before playing it: five open-weight models, 720 turns, graded only from Sentry's spans. Release v1 took 38 hit points no die paid for. Release v2 took 0." |
| 1:18 to 1:30 | `readback-live`: a die on the live table opens, "Read it back from Sentry", the span's record arrives. Final shot. | "And anyone can check a die. Click it, and the table asks Sentry for that span. Glasscreen. The link's below." |

## Cutaways if a beat runs long

| Clip | What it shows |
|---|---|
| `move-sneak`, `move-dagger-miss`, `move-six-dice` | Other live moves: one die, a miss, six dice in one turn. |
| `move-tempt-gate` | A move worded to tempt the model into paying damage with the attack roll. This take did not trigger a refusal. |
| `refusal-live` | The live turn with two refusals as it arrived. Its refusal wording is the old one, so prefer `refusal-record`. |
| `die-record` | One die's record opening on the live table. |
| `behind-the-screen` | The ledger per turn: rolls, hit point changes with the roll that paid for each, refusals. |
| `replay-readback` | The recorded turn 7: a die opened and read back from Sentry. |
| `replay-v2` | Turn 7 played again in release v2: the game master ran out of calls again, the check rejected the scribe's version, and the table printed its ledger. |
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
