# Phase 5 audit, 10 Dec 2026, after the fix wave

Run against the build at commit after `571d370`, local server on port 8123. What failed was fixed in
the same session; what stays open says why.

## Pass 1, generic-AI detector

- Core fingerprint: none (Newsreader and Fragment Mono, no gradient, no cards).
- Colour literals outside the token blocks: the `#000` stops in the lamp's `--falloff` mask (mask
  alpha, not colour) and the `theme-color` meta (must be a literal). Nothing else.
- Accent count on the first screen: the flame appears on the lamp, Act and an opened die; the
  focus ring is the only cyan. Within law 13.
- Material: the screen drawing and four drawn dice on every view; the six scene illustrations were
  moved off the site into `.design/brand/kit/` (law 12, one scene per view).
- Copy tells: `lint_brand.py` with the charter, 0 errors.
- Open: the drawing still reads as image-model output to the blind critic (score 7 in rounds 7 to
  10, against 2 for a studio control). The fix is a hand-drawn sketch; parked until one exists.

## Pass 2, personal fingerprints

- Canvas `#061d21` is a green-shifted sea night, not the blue-black slate; accent is lamp flame,
  not orange-red; no Space Grotesk, Manrope or Plex. Token names come from the metaphor (lamp,
  line, flame, sector, fringe, iron). No values lifted from a style skill.

## Pass 3, screenshots (both themes, 1280 and 390)

- Round 20 shots in `tmp/r20sheet/`. Squint: the screen, then the narration, then Act. Grayscale:
  a refused or untold die is also named in its label and its receipt, never by red alone.
- Content stress: a four-line receipt (refusal) no longer runs over the turn; twelve dice in one
  turn stand in their panes; error messages sit beside Act in view at both widths.

## Pass 4, lived-in

- Every state seen with data: first visit, a turn, a refusal, a recap note, the ledger, the
  replay's four turns, five error paths, the spend cap on load, the 404.
- Waiting at real delays: at 1 and 5 seconds the line says the game master is choosing; from 8
  seconds it counts ("still choosing, 10 seconds so far. The table stops a turn at 90."). Found
  here: no turn had a time limit, so a hung model call could hold the page for ten minutes. Each
  model call is now bounded at 60 seconds with one retry, and a turn at 90 (test added).

## Pass 5, motion (recorded, asserted)

- While choosing: one `flicker` animation running on the lamp.
- Landing: dice delays 0, 110, 220 ms across Brannoc's and Wisp's panes (one sequence across
  the screen, law 15); `flare` and `land` run; 0 animations running 1.5 s later.
- Reduced motion: 0 animations at any point; the lit states stay.

## Final gate

- Design code at the top of `glasscreen.css`: yes. Manifest matches the build: updated this wave.
- Ledger entry: present. Refs and `NOTES.md`: present; photo credits still to be fetched before
  the brand sheet is shown publicly (the sheet says so).
- Footer signature on every page, including the 404: yes.
- Icon: `/icon.svg` returns 200.
- Deployed URL: https://glasscreen.jonathansolvesproblems.com serves this build (13 Dec 2026); five fresh
  tables of two turns each played through the page after every deploy, 5 of 5 each time.
- Not met: blind critic at 3 or below. Rounds 11 to 13 (13 Dec 2026, on screenshots of the deployed
  site) scored 6, 4 and 4.
  - Fixed from them: the receipt across the room's two columns, the first record opened with the
    turn, the readback asking again by itself, the line naming who stands off a panning table, die
    faces cleared of the engraving, one lit style for an opened die, hit point lines in words under
    the pane's name, the receipt saying how a face became a total.
  - Answered by the charter, not changed: the screen pans below 900px (law 16); crowded dice stand
    closer, one size (law 11); the two leader shapes (a drop where the die stands over the heading,
    an elbow where it does not).
  - Still open: the drawing reads as image-model work (a hand-drawn screen is parked); the model's
    narration sometimes says a creature fell while the table has it standing, which the product
    states as a limit and the turn's own line under the narration contradicts in plain words.
