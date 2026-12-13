# Demo script, 90 seconds as cut (13 December 2026)

The narration is recorded in my own voice, in two takes joined at a pause. Every number in the "You say" column is checked against the results files by `tools/check_claims.py`, so if a result changes, the check fails before the video goes out of date.

The clips are screen recordings of the live table and of Sentry, each 1920x1080 at 30 fps; they stay out of the repository. In the cut, each highlight lands on the word that names it, and the graphics read every figure from the results files.

| Time | Picture | You say |
|---|---|---|
| 0:00 to 0:03 | Title card: headshot, wordmark, "An AI game master, traced in Sentry". | |
| 0:03 to 0:12 | `replay-thirteen-dice`: turn 7 of the recorded game, the thirteen dice flash as they are counted. Cut to `sentry-conversation-t7`: turn 7's line and no reply, ringed. | "Hey everyone, so my AI game master rolled 13 dice in one turn and told the player nothing. The chat log shows one empty reply. Sentry kept every roll." |
| 0:12 to 0:33 | `sentry-trace-t7` (the roll_dice rows flash), `sentry-agent-activity-t7` (the 15 calls, then the rolls), the last call's span with "No output for this span", the trace header's "Issues 0", then the graphic of the 50 resends from `results/turn7_last_call.json`. | "This is that turn in Sentry. 15 model calls, a roll_dice span for each die, and a last call with no output. Nothing raised, so the trace shows zero issues. Sentry even kept that last call's request, so I sent it again, 50 times. The model never wrote a reply." |
| 0:33 to 0:39 | `landing`, then `move-attack` (a live move, the dice landing in the panes of whoever rolled them). | "That game master is Glasscreen, and its screen is glass. Every die lands beside whoever rolled it." |
| 0:39 to 0:55 | `refusal-record`: the ledger's "paid by" lines underlined, then the live turn's d20 and its refusal in red. Cut to the failed `deal_damage` span, its output and its issue, from a recorded release v2 game (turn 17, Qwen3-30B), labelled on screen as the same gate in a recorded game. | "In the new release, hit points only move when a die paid for them. Here the model tried to use a to-hit d20 as damage, and the table refused. In Sentry that's a failed tool span with the reason on it, and an issue." |
| 0:55 to 1:03 | `replay-told`: turn 21 of another release v2 game, then the scribe's eleven rolls ticked off one by one. | "And when the game master runs out of calls, another agent, the scribe, writes the reply from the dice. Here the player got all 11." |
| 1:03 to 1:17 | The pre-registration card from `results/preregistered.json`, `sentry-agents` (Game Master 720, then the tool-call spans), then the hit point graphic from the traced runs. | "I wrote the test down before playing it: five open-weight models, 720 turns, graded only from Sentry's spans. Release v1 took 38 hit points no die paid for. Release v2 took 0." |
| 1:17 to 1:23 | `readback-live`: a die on the live table opens, "Read it back from Sentry", the span's record arrives. | "And anyone can check a die. Click it, and the table asks Sentry for that span. Glasscreen. The link's below." |
| 1:23 to 1:30 | End card: QR code to the live table, its address, the repository. | |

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
