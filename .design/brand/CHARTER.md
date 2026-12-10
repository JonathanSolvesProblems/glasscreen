# Glasscreen charter

The laws every Glasscreen page obeys. Each has its reason. `charter.json` holds the part a script can check; run `lint_brand.py public --charter .design/brand/charter.json` after every change.

## Colour

1. **Only light carries text.** Text is lamp white or one of its two decayed steps (dim, muted). No coloured text except law 2. Because in a lens room the light is the only material.
2. **Red is a sector.** Sector red appears only on a refused change, a contradiction between the words and the table, or a ghost roll, and on the count of those. Never on a button, link, hover, focus ring, heading or the brand. A clean turn shows no red at all; a turn with two refusals shows it twice. Because a lighthouse shows red only over the hazard.
3. **Cyan is an edge, never a fill or text.** The dispersion cyan appears only on rims: ring edges of the device, the rim of a die chip, the focus ring. Because a lens's only colour is the fringe where light crosses a prism edge.
4. **Brass divides and frames.** Brass is the one vertical bar of the device and the frame of the receipt plate with its four bolt heads. It is never text and never a fill. Because brass astragals split the lens into panels and a maker's plate is bolted to every lens.
5. **No pure white, no pure black in CSS.** The light is warm and the night is sea. Only the scratchboard images contain pure black and white, and they are blended into the canvas.

## Type

6. **Mono means recorded.** Fragment Mono is used only for values a span recorded: dice notation, faces, totals, roll ids, hit points from the ledger, span ids, trace ids, timestamps. Never for labels, headings, buttons or the table's sentences. Because the product's claim is that a reader can tell a recorded fact from a model's words by looking.
7. **The narration is never restyled.** A number the game master wrote stays in the serif, in the narration's colour. When the table found it contradicts the record, it gets a sector-red underline and nothing else. Because the model's words are the model's.
8. **Newsreader for everything else**, at text optical size for reading and display size only for the wordmark and the replay's one headline. Titles are sentence case and carry no full stop or comma.
9. **No tracked capitals.** No letter-spaced all-caps labels anywhere. Labels are small sentence-case serif.

## The device

10. **The lens is the signature.** Stepped concentric rings around a lit core with one brass bar. It appears on every die chip, on each receipt, as the waiting state while the game master is choosing, on the replay header and in the favicon. Never behind text, never as a background pattern, never more than one large lens per view.
11. **Rings tighten toward the rim.** Ring spacing always decreases outward, never even. Because the bull's-eye panel in the reference photo is built that way.

## Illustration

12. **Scratchboard only, placed straight on the canvas.** Illustrations are white line scratched from black. On the dark theme they sit on the canvas with screen blending; on the light theme the same file is inverted and multiplied, and reads as an engraving. Never on a disc, card or plate; never more than one per view; never cropped through the subject.

## Depth and light

13. **No shadows, no glow under boxes.** Nothing casts a shadow and no panel glows. Light is emitted only by lamps: the lamp at the centre of the lens, the core of each die and the lamp in the mark, all in the one flame colour, by day and by night. The Act button carries the flame because acting is what lights the next die. Because the room is dark except where the lamp is aimed.
14. **Light decays with distance.** The current turn is at full light; each older turn steps down one level (ink, dim, muted) and never below muted. Because light falls off away from the lamp.

## Motion

15. **One moment per turn: the flash.** When a roll lands its core flashes once and decays (about 600 ms), and the lamp in the mark flashes with it. A refusal shows its red once, the same way. The sweep across the rings runs only while the game master is choosing. Nothing moves on exit. Under reduced motion the lit states stay and the movement goes.

## Composition

16. **One beam, one lens.** The narration is a single column, the beam. On wide screens the lens is the page: fixed at the right, bleeding off the edge, with the receipt plate bolted across its lower rim. The ledger is a separate view of the same turns, never a sidebar of cards. No grids of cards anywhere. No hairline rules between sections: space and the turn marker separate them.

## Voice

17. **The table speaks like a keeper's log.** Past tense, short, what was recorded. No exclamation marks, no "we", none of the five banned phrases in `voice.md`.
