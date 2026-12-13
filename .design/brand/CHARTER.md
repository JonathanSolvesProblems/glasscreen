# Glasscreen charter

The laws every Glasscreen page obeys. Each has its reason. `charter.json` holds the part a script can check; run `lint_brand.py public --charter .design/brand/charter.json` after every change.

## Colour

1. **Only light carries text.** Text is lamp white or one of its two decayed steps (dim, muted). No coloured text except law 2 and the lit face of a die. Because in a lamp room the light is the only material.
2. **Red is a sector.** Sector red appears only on a refused change, a contradiction between the words and the table, or a ghost roll, and on the count of those. Never on a button, link, hover, focus ring, heading or the brand. A clean turn shows no red at all; a turn with two refusals shows it twice. Because a lighthouse shows red only over the hazard.
3. **Cyan is an edge, never a fill or text.** The dispersion cyan appears only as the focus ring. Because glass shows colour only as the fringe where light crosses its edge.
4. **Brass is the frame, and is drawn, not coded.** The screen's brass frames and hinges live in the drawing; by day the lit letter of the wordmark is brass. No CSS border, plate or rule is brass. Because a frame belongs to the object, not to the page.
5. **No pure white, no pure black in CSS.** The light is warm and the night is sea. Only the scratchboard images contain pure black and white, and they are blended into the canvas.

## Type

6. **Mono means an identifier.** Fragment Mono is used only for identifiers a span recorded: roll ids, span ids, trace ids. Dice, faces, totals and hit points are Newsreader lining figures, inside the sentence that states them. Never mono for labels, headings, buttons or counts. Because a reader matches an id against Sentry character by character, and reads a number as part of its sentence (round 6: mono digits inside serif sentences read as a generated tell).
7. **The narration is never restyled.** A number the game master wrote stays in the serif, in the narration's colour. When the table finds the words contradict the record, the turn is retold from the ledger and the game master's draft stays one click away, behind a sector-red rule; the draft itself is never marked up. Because the model's words are the model's.
8. **Newsreader for everything else**, at text optical size for reading and display size only for the wordmark and each page's one headline. Titles are sentence case and carry no full stop or comma. Names written on the glass are Newsreader at weight 500, never mono, because a game master writes names by hand.
9. **No tracked capitals.** No letter-spaced all-caps labels anywhere. Labels are small sentence-case serif.

## The device

10. **The glass screen is the signature.** Five glass panes in brass frames on a timber table, a lamp behind the middle pane. One pane per creature at the table, in the scenario's order: the party at the left, the foes at the right. Its name and hit points are written at the top of its pane; a creature that falls is crossed off. Never more than one screen per view, never behind text, never as a pattern.
11. **A die stands where it belongs.** A die stands in the pane of the creature that rolled it, drawn as its own solid (d20, d6, d8, d4), showing its own face, never the total. The first roll of a turn is lowest, on the table; later rolls stand above it. A roll for no one at the table stands on the table front under "Not at the table". The dice stand in one row at the pane's foot, closer together when crowded; once a die would cover more than about a fifth of the one behind it, the pane's dice step down in size together, so every face and every click target stays whole (round 12: a pane of six dice read r16's 14 as 4, and a click on its centre opened its neighbour). Only a refused die is drawn larger. The receipt is set under the screen with no box, in a row of its own height, across the room's two columns: the table's record of the roll on the first edge, Sentry's record of it on the second. A one-pixel thread of lamp light runs from its die down to the roll's heading. Under a wide screen a new turn opens its first record with it, the refused roll if there is one, so the span is on the page before anyone looks for it (round 11: the critic never saw that a die opens).

## Illustration

12. **Scratchboard only, drawn in the page's ink.** Illustrations are white line scratched from black, shipped as alpha masks and filled with the drawing ink token, so by night they are lamp light through glass and by day a printed engraving. Never on a disc, card or plate; never more than one scene per view; the table may run off the page edge, the panes never do.

## Depth and light

13. **No shadows, no glow under boxes.** Nothing casts a shadow but a die on the table, and no panel glows. A halo of the night with no offset, which only cuts words out of the drawing behind them, is not a shadow. Light is emitted only by the lamp behind the middle pane, an opened die and the Act plate, all in the one flame colour; by day the lamp is a single hand-tinted flame on the print and Act is printed in ink. Because the room is dark except where the lamp is.
14. **Light decays with distance.** The current turn is at full light; each older turn steps down one level (ink, dim, muted) and never below muted. Because light falls off away from the lamp.

## Motion

15. **One moment per turn: the landing.** When the turn's rolls arrive the dice drop into their panes one after another and the lamp flares once (about 600 ms). The lamp flickers only while the game master is choosing. Nothing moves on exit. Under reduced motion the lit states stay and the movement goes.

## Composition

16. **One beam, one screen.** One screen across the frame's full width at the top of each view; the room below it in two columns, the second starting at the fourth pane's glass. The narration is a single column, the beam. Below 900px the screen pans, drawn at 900px so a crowded pane's dice keep a 24px target; it opens on the panes of the characters you play, a line under it names who stands off each side and with how many dice, and each earlier turn carries its own dice. The ledger is a separate view of the same turns, never a sidebar of cards. No grids of cards anywhere. No hairline rules between sections: space and the turn marker separate them.

## Voice

17. **The table speaks like a keeper's log.** Past tense, short, what was recorded. No exclamation marks, no "we", none of the five banned phrases in `voice.md`.
