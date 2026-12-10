# Round 6, blind critic

Score: **6**. Frames: r14_*.png, contact.png, contact-phone.png.

Three-second memory, in the critic's words: "the five-pane glass screen with the single lit lantern in the middle."

## What it named, and what round 7 did

| Hit | Answer in round 7 |
|---|---|
| Day theme is the night art bleached; the lantern a pale smudge | The day view has its own drawing: a positive book engraving, black ink on white, same subject (`screen-day-b36`, `.design/brand/art-direction-day.md`, cut by `tools/day_screen.py`), with its own pane map (`PANES_DAY`). The lamp by day is a small hand-tinted flame, not a glow. |
| Dice have black smudges on their right faces | They were glints: patches of dense hatching that survived the cut. `tools/dice.py` now drops any stroke that sits in bright hatching. |
| A thin gold line runs through another die to the receipt | The thread now starts under the pane's nearest die, so it never crosses one; the opened die is lit in the flame. |
| Dashed and dotted bars for hit points are web UI | Hit points are a game master's tally: four strokes and a fifth across, one per hit point, drawn in the screen's ink. |
| The refused die is quieter than the red paragraph under it | A die the table refused stands a size larger than the rest. |
| The log is a low-contrast wall of text; turn, player line and GM prose differ only by italics | Set as a script: the turn numeral hangs in the margin, the player's line is larger italic, the game master's prose roman at full light; older turns dim one step, not two. |
| Mono digits inside serif sentences | Mono is kept for identifiers a span recorded (roll id, span id, trace id). Counts, dice and arithmetic are serif lining numerals. |
| Red tail on the replay headline | Gone. |
| Four small explanatory captions | The empty-table note is gone, the replay's caption is one line ("Open a die to read its record."), the footer sits at the foot of the page. The limitation line under the input stays: it is the honesty statement the product makes about itself. |
| LLM fantasy diction in the intro | Rewritten plain: who took what, who goes after it, and that the player plays both. |
| The logo glyph looks like an icon-library glyph | The masthead carries the wordmark alone; the glyph stays as the favicon. |
| Dice float at random heights in the replay | Rolls heap closer (a smaller step back per roll). |

Not taken: "run the screen full width". At 1280 x 800 the screen is already sized by the height of the window, not the width; a full-width screen would push the story and the input below the fold.

## Found while building round 7

A fresh three-turn game under the prose-only prompt (`tmp/game_state_new.json`) came back as prose, as asked. Turn 3 narrates a hit on a goblin "for three more wounds" with no hit point change recorded. The words-against-table check reads only hit points stated as numbers, so it passes this turn. Logged for the checker, not fixed here.
