# Glasscreen live table: direction

Mode: greenfield. Surface: the live table (play), the behind-the-screen ledger, the v1 replay.

## Phase 0 notes

- Platform: a web app with one task (play a short adventure), opened cold from a DEV post by readers on laptops. Not a landing page. A game shell with a data drawer.
- Domain: an AI game master whose every roll, hit point change and refusal is a Sentry span. A GM's screen hides the rolls; this one's screen is glass.
- The one screen: the turn landing. The player acts, the narration arrives, and the dice that paid for it are on the table with their receipts (span id, trace id). Second screen: the same turn from behind the screen (the ledger), and the v1 replay where the player saw nothing and the trace shows 12 dice.
- Constraints: static files in public/ served by FastAPI; no build step; fast on a laptop; one click, no account; limits stated in the product. Narration is model text of variable length (one to six paragraphs).
- Locked inputs: none from a brand. Sentry's own purple is not ours to use.
- Audience temperature: developers and Sentry staff. Reward distinctiveness, but it must read as a tool that tells the truth, not a costume.
- Tools: local ComfyUI (FLUX.2 klein, Z-Image Turbo) on the RTX 5060.

## Family

Banned (last three logged): retro-computational (keep-until), dimensional-tactile (unskipped), organic-soft (unspilt). The last three as a group are flat, mostly static, light or paper-like with illustration. The next one has to emit and move.

## Category convention

AI game masters and virtual tabletops ship one of two costumes: parchment, Cinzel and gold filigree on leather with AI-painted splash art and a chat-bubble column (AI Dungeon, Friends and Fables, D&D Beyond's red-on-parchment), or a dark grey VTT with a 3D dice tray. Sentry's side is the purple trace waterfall. Both are the thing to avoid.

## Three directions

**A. The lamp room (luminous-emissive).** The page is a lighthouse lens at night. The narration is the beam: the one lit thing. Every die is a bull's-eye core whose rings carry its receipt outward (faces, roll id, span id, trace id). Behind the screen is the lamp room: the ledger seen from inside the glass. Sector-light colour: white light means rolled and recorded; red sector means the table refused or the words contradicted the table, as a lighthouse shows red only over the hazard. Axes: dark tinted canvas (night sea), achromatic light plus one sector red, a book serif for narration and a mono only for what a span recorded, one-object scene, functional density, light as depth, ornament from light and scratchboard illustration, expressive motion (a roll flashes once and decays). Cost: luminous-emissive is my most used family (five entries); the glow must stay aimed or it becomes "dark mode with a glow".

**B. The descent (cinematic-atmospheric).** The page is a cut-away of the Salt Stair: lighthouse at the top, timber switchbacks through grey-white salt lit by one floodlight, tide caves at the bottom. Each turn is a landing; scrolling goes down. Axes: mid-tone warm salt-grey canvas, duotone timber yellow, type inside the scene, canvas-spatial vertical structure, full-bleed generated scenes. Cost: it shows the adventure, not the trick. The glass screen would be an overlay on a fantasy game, and every scene needs its own painting.

**C. The clockwork (mechanical-industrial).** The page is the lens pedestal: oxblood iron field, brass plates, a bolted black ring. Each turn advances the lens one panel with a detented step; dice are stamped brass tags. Axes: mid-tone oxblood canvas, brass plus iron duotone, condensed engraved capitals, panel structure, stepped motion. Cost: drifts to steampunk; a red canvas spends the colour the refusals need; long narration on oxblood reads heavy.

Ledger check: no candidate is in a banned family. A against still-here (luminous, dark, amber hue 41): accent hue differs by about 40 degrees and the structure differs; not killed. B against phantom-bridge (cinematic, mid grey, red hue 0): canvas lighter and warmer, accent hue 42; not killed. C against keyhook (mechanical, light cool, mint 161): canvas and hue differ; not killed. None killed.

**Pick: A, the lamp room.** It is the only one where the metaphor is the product's trick (a glass screen whose job is to be seen through), and its colour logic comes from a real convention (sector lights) that maps one to one onto the product's states. Not blended with B or C. B's salt stair survives only as the subject of the illustrations, which is the adventure's own setting anyway.

## Metaphor

A Fresnel lens: a glass screen built of concentric rings around a lamp. The GM's screen, made of glass.

## Design code

1. Only what a span recorded is set in mono, because the product's claim is that you can tell a recorded fact from the model's words by looking. Rules out mono labels, mono headings, mono decoration.
2. Light comes from one lit object and the room stays dark, because a lens is lit only at its lamp and the beam goes where it is aimed. Rules out glowing panels, ambient gradient washes, lit cards; the current turn is lit, older turns decay.
3. Red is a sector, not an accent: it appears only where the table refused a change or the words contradicted the table, because a lighthouse shows red only over the hazard. Rules out red buttons, red brand marks, red hover states.
4. Colour appears only where light crosses an edge (ring rims, chip rims, the fringe of the device), because the only colour in a lens is dispersion at its prism edges. Rules out tinted fills and coloured cards.

## Anti-brief

1. Parchment, Cinzel, gold filigree, leather, AI-painted fantasy splash art.
2. Frosted glassmorphism. The glass here is a lens (rings, refraction, a divider bar), never a blurred panel.
3. A chat-bubble column, or Sentry's purple waterfall rebuilt.

## Expressive axis

Light in time: a roll lands and its core flashes once and decays (a light's characteristic, Fl); a refusal shows the red sector for one period; while the GM is thinking the light sweeps across the rings. Reduced motion keeps the lit states and drops the sweep.

## Illustration hand

Scratchboard: white line scratched out of black, single weight with hatching (lamp-room-2's engraving hand, drawn with light). On the dark theme it sits on the canvas with screen blending; on the light theme the same file is inverted and reads as an engraving. One file, two themes, both true to the world.

## Runner-ups, in one line each

- B, the descent: a scrolling cut-away of the Salt Stair, salt-grey and timber-yellow, each turn a landing.
- C, the clockwork: the lens pedestal in oxblood iron and brass, each turn a detented step.
