# Fix wave after round 10, 10 Dec 2026

Four reviews ran in parallel on round 10, each read-only and blind to the others: design (scores
3, 4, 3, 4, 3 out of 5, so 3), brand and voice, task (one real turn, mocked errors), and
accessibility. This file is the arbitration: what is fixed, what changes the charter instead of
the build, and what is declined, with the reason.

## Product, fixed in code before the page

- **The scribe's words were not checked** (brand 6). A recap was never checked; a rewrite that
  still failed was only flagged. Now the scribe faces the same checks and, when it fails, the
  table prints its own ledger (`session.py` `_passes`, commit 9c707ad). The copy can now say the
  player never sees a number the checks reject, instead of disclosing a gap.
- **"One points a webbed finger" read as damage** (found by `tools/check_claims.py` on its first
  run, not by a reviewer). Fixed in `fudge.py`; the v1 pilot's regrade went back to 0 invented
  numbers.

## Build fixes, in this wave

Truth first:

1. The replay lede is false for turns 8 and 9 (brand 1, task 2): built from `t.player` now.
2. Replay dice are labelled "refused by the table" for screen readers; v1 had no gate (brand 2,
   task 5). Own flag; `check_claims.py` now refuses the phrase in `replay.js`.
3. The replay footer says what the session was: the scenario's scripted turns, no person, no
   screen in v1, no spans (brand 3).
4. Turn counts: the record holds 24 turns and 7 to 13 were all silent, dice in six of them
   (brand 4, checked against the session file).
5. The screen note promised a red die for a number no die gave (brand 5); the no-roll turn's
   limit is stated where it happens (brand 7).
6. Error copy: no "HTTP", no "Nothing was rolled" after a timeout, a caught network failure,
   and a signature failure that offers a new table instead of reading as an accusation
   (brand 8, task 6).
7. Alt text: a drawing made with an image model, not an engraving (brand 10).
8. The refusal reads as an instruction to the model; it becomes a player's sentence (task 4).

Layout:

9. The receipt overlapped the turn on wide screens once it ran past four lines (task 1, the most
   severe). `placeReceipt` now measures it and sets the row's height.
10. Waiting and error lines move into the Act form, where the reader is (design 3).
11. From 641 to 1099 px the dice appeared twice (design 11).
12. The replay's empty gap under the note (design 12).
13. Narration measure 34em (design 14).
14. "Start a new table" out of line with Act (design 10), and it now asks before it throws a game
    away (task 7).
15. A heading stays during play (design 9).
16. Phone: the screen centres on the first three panes and says how many dice are off to the
    side (design 1, task 9).

Charter, in the build:

17. Names on the glass back to lamp light, weight 500, no shadow (laws 1, 8, 13). The gilt goes.
18. Red off the replay's step buttons: a red underline marks a silent turn (law 2).
19. No cyan fill (law 3), no brass border (law 4), no `#fff` (law 5).
20. "span" and "no span" out of mono (law 6).
21. Light decay one step per turn (law 14). The acted pane's glow goes (law 13).
22. Dice land one after another across panes, not restarting in each (law 15).
23. An open die's face lit in the flame (law 1 allows it).
24. Titles without commas (law 8).
25. Dead code removed (design 16).

## Charter changed instead of the build

The build is deliberate in three places and the charter describes an older layout:

- Law 7: contradicting narration is rewritten, and the draft is one click away behind a red rule.
- Law 11: the receipt is set under the screen, not above it; dice stand in one row.
- Law 13: Act is a filled flame plate, not a line.
- Law 16: one screen across the frame's full width on both pages; the room in two columns below.

## Declined, with the reason

- Size 52px to 53.75px (design 13): the scale is a reading guide, not a law, and 52px is the
  largest size at which the headline holds one line at 1280. Kept.
- A link from the receipt to the span in Sentry (task 3): right, and planned, but it needs the
  Sentry project, which does not exist yet. Until then the receipt says which fields Sentry holds.
- Next and previous buttons on the replay (task 10): the four turn numbers are the control; they
  get a larger target instead (accessibility).
