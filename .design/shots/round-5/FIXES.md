# Round 5, blind critic

Score: **6**. Frames: r12_*.png, contact.png, contact-phone.png.

## What it named, and what round 6 did

| Hit | Answer in round 6 |
|---|---|
| The day theme reads as an inverted negative | Right: a scratchboard printed dark on light puts ink where the light was. Three edits of the night drawing into a positive failed (the edit model keeps the black ground, `screen-day-61..63`). Round 6 reversed the lamp falloff by day so ink thins near the lamp; round 7 gave the day view its own drawing. |
| The screen is a picture beside a form; the story column is a plain block | The story column now opens with the title at full size and the scene under it. The screen stands top-anchored at the right, sized so its five panes fill the width the story leaves, its empty right margin running off the window. |
| The receipt floats above the screen and competes with the title | The receipt lies on the table in front of the screen and opens only when a die is opened. The thread of lamp light runs down from the die to it. |
| Hard cuts at the drawing's left and bottom edges | The drawing fades into the night at its left and bottom edges (mask layers in `.art`). |
| The dice are grey smudges at their real size | `tools/dice.py` keeps each die's outline and long edges at full ink and its hatching faint; dice land a little off one another and a few degrees off square. |
| Bold and bullets in the narration | The page sets the model's markdown as prose: emphasis markers and bullets dropped, every word kept. |
| The replay leads with a big-number tally | The tally is gone; the headline is the sentence, and the turns are numerals inside a sentence. |
| The round flame-coloured Act button is a stock control | Act is a typeset word at the end of the writing line, underlined in the flame. |
| The explanatory note above the screen is a paragraph | Cut to one line; the limitation sentence moved under the input. |
