# Round 3, blind critic

Score: **7** (same as round 2). Frames: r5_*.png, contact.png.

Three-second memory, in the critic's words: "a big striped disc with a yellow glow in the middle. Not a game, not dice, not glass."

## What it named, and what round 4 did

| Hit | Answer in round 4 |
|---|---|
| The lens drawing reads as a vinyl record, tree rings or a speaker; there is a rod and knob on it for no reason | The lens is gone. The object is now what the product's name says: a game master's folding screen of five glass panes on a timber table, an oil lamp behind the middle pane (`.design/brand/art/screen-33.png`, scratchboard, same art direction). The art direction's glass line was the cause ("glass as concentric stepped rings") and now reads "clear glass is drawn almost empty". |
| Raster etching with flat vector dice pasted on top: two rendering languages | The dice are drawn in the same hand (`die-d20-52`, `die-d6`, `die-d8`, `die-d4`), used as masks in the drawing's ink with a silhouette in the night behind them. The number is the only thing composed in HTML. |
| The dice are amber circles in rings, not dice | A d20 is a d20, a d6 a cube, a d8 a diamond, a d4 a pyramid. Each die shows its own face, never the total; 3d6 stands as three dice. |
| Positions on the lens encode nothing | One pane per creature at the table (the scenario has exactly five). A die stands in the pane of whoever rolled it; the first roll of a turn is lowest. The server now sends `who` for every roll so the pane is never guessed. |
| Dice float off the disc in the replay | Gone with the lens; twelve dice fit in four panes. |
| Corner-rivet plate in the same spot on every page, overlapping the drawing, no job | The plate is gone. The receipt is set with no box in the space above the screen, and a one-pixel thread of lamp light runs from it down to the die it describes. |
| First screen is the pitch, not the game; hierarchy inverted | The explainer sentence is gone from the hero: title, then the scene, then the game master's question and the input. The explanation now sits where it applies, above the screen: "Each die the game master rolls stands behind the glass, in the pane of whoever rolled it." The model disclosure stays in the footer. |
| HP line floats with no structure | Hit points are written on the glass of each creature's pane: name, count, and a tick per hit point, lit while the creature has it. A creature that falls is crossed off, the way a game master crosses off a monster. |
| Transcript bleeds through behind the pinned input | The input is no longer pinned; it follows the last turn. No fade, no clipped line. |
| Placeholder stale on turn 2 | The label is the game master's own last question when it asked one ("What do you and Brannoc do next?"); the placeholder after turn 1 is neutral. |
| Microcopy is a tidy house voice | The input label now comes from the game master's own words. "Behind the screen" kept: it is the product's one idea. |
| Phone loses the object | The screen stands at the top on a phone, cropped to its panes, and each turn carries its own dice under its narration. |
| Act button lower than the text box on phone | Rows align to the top; the placeholder is short enough not to wrap. |
| Wordmark G modification reads as a speck | The lamp dot is gone. The s that "glass" and "screen" share is lit in the lamp's colour (brass by day). |
| Day theme is the night theme inverted, the drawing grey mush | The new drawing prints as a dark-ink engraving on the day canvas, which is how an engraving is printed; reviewed in round 4. |
| Two-column split repeated on every page | The table keeps text left, screen right; the replay turns it round (screen left, its table running off the left edge, the record on the right). |

## Found while building round 4

A live gpt-oss turn wrote "Grisk drops to **9 HP**" while the table had Grisk at 14/14, and the checker missed it because the markdown asterisks sat between "to" and the number. Fixed in `glasscreen/fudge.py` (commit fde9b0e) with the turn as a test.
