# Round 10

Linter: 0 errors, 0 warnings. Blind critic: **7** (fresh subagent, screenshots only, shots r18).
Control (round 9, same prompt, a real game studio's site): **2**.

Scores so far: round 2 to 6: 7, 6, 6, 6, 6; round 7: 7; round 8: 7; round 9: 7; round 10: 7.
Three rounds of fixes to everything the critic named moved nothing. The critic is calibrated
(it scores human studio work at 2), so the plateau is about the page, not the critic.

## What holds it at 7

Every critic since round 7 puts the same thing first: the drawing reads as image-model output
("the uniform swirled hatching image models produce when asked for pen and ink engraving"), with
web type, CSS glows and flex-row dice laid over it. Its first fix is always one integrated picture
that shows the idea: the dice behind the glass, seen through it.

The drawing cannot show that: gmscreen-47's panes stand at the back edge of the table, so there
is no table behind the glass for a die to stand on.

## Tried this round

Four new drawings (`scene-71` to `scene-74`, `art-direction-scene.md`): the screen in the middle
of the table, the table top continuing behind the glass. All four came back with the wrong panel
count, tall portrait panes, dense hatched tables and coloured hinges: the same generated look,
recomposed. Not used.

## Decision

The art is parked; the page ships as round 10 for now. What would move it is a drawing nobody
could take for a model's: a pen sketch of the screen on a table made by hand and photographed,
cut into the same mask (`tools/screen_art.py` takes any white-on-black or black-on-white image).
That is Jonathan's call, offered in the status, not a blocker.

Meanwhile the four reviews (design, brand and voice, task, accessibility) run against round 10,
because they find faults that matter whatever the critic's number.

## Fixed in round 10 (from round 9's list)

See `round-9/FIXES.md`: the lamp lights whoever acted, gilt names with a shade, dice shadows,
the leader ending on the record's heading, one sentence for span and trace, the closing question
printed once, the view switch in the nav, readable small text, the players' panes in view on a
phone, the lit flame by day.
