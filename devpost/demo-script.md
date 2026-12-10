# Demo script (60 to 90 seconds), draft of 9 December 2026

Numbers in [brackets] are filled from `results/` once the traced runs exist; `tools/check_claims.py` checks them against the post.

| Time | Picture | Jonathan says (own voice, face in the corner) |
|---|---|---|
| 0:00 to 0:12 | Live table. The rogue's trap check: "1d20 rolled a 6, plus 5 = 11." The net drops. Cut to the Sentry trace of that turn: two chat spans, no execute_tool roll_dice span. | "My AI game master told my rogue she rolled a 6. She didn't. Sentry's trace of that turn has no dice in it at all." |
| 0:12 to 0:25 | Sentry AI Agents dashboard, Tools tab, then Conversations: one session as a transcript, the fabricated roll highlighted. | "I told it, in capitals, never to invent a roll. Across [N] traced sessions on five open-weight models, [X] of every 100 rolls it narrated never happened." |
| 0:25 to 0:40 | The before trace beside an after trace: the same turn, now with roll_dice spans; the Issue Sentry opened for an unbacked roll. | "Nothing errored, so nothing alerted. The traces were the only place it showed. So the fix lives where the traces can see it." |
| 0:40 to 0:55 | v2 on the live table: a die chip clicked, the span opens with the faces, the dice and the trace id. | "Now every die on the table is a receipt. Click it and you get the span that rolled it." |
| 0:55 to 1:10 | Release comparison: unbacked rolls [X] to 0, cost per session [$], p95 seconds per turn [s]. | "After the fix: zero rolls without a span in [M] narrated rolls, and it got [cheaper/faster] too." |
| 1:10 to 1:20 | Final shot: a judge-style click on the live table's die, the span opening. | "Glasscreen. Roll it in the open. The link's below; your dice are on the record." |
