# Round 9

Linter: 0 errors, 0 warnings. Blind critic: **7** (fresh subagent, screenshots only, shots r17).

**Control, run this round:** the same prompt, a fresh subagent, the home page of a real game studio
(inkle, captured at 1280 and 390 into `tmp/control/`). It scored **2**. So this critic can tell
human studio work from generated work and a 3 is reachable. Its reasons are worth keeping: it read
the studio page as human because it is untidy in the way aging real sites are and its artwork is
plainly real (legible typewriter codes, a filmed moiré, precise vector pattern). "Generators make
pages too tidy."

Three-second memory, round 9: "the line-drawn wooden table with five glass panes and the small
yellow flame in the middle. Nobody will remember the headline, the name or the dice."

## What the critic named, and what round 10 does about it

| Named | Fix in round 10 |
|---|---|
| The lamp sits in Goblin 1's pane and means nothing there | The lamp lights the glass of whoever acted this turn (`.pane.acted`, a warm wash from the foot of the pane) |
| Names are web text floating on the picture, not lettered on the glass | Gilt names with a sign painter's shade (`--gilt`, `--gilt-shade`) |
| Dice flat, no shadow, no depth | Each die casts a short shadow on the table away from the lamp (`.pane .die::before`, `--cast`) |
| Replay dice collide (16, 1, 8, 5) | Overlap starts past 3.2 dice and is gentler (`--lap`) |
| Day flame looks like a burnt match | The flame's own strokes are drawn again in the lamp's light (`.art-flame`, `--flame-ink`), orange by day, pale by night |
| A line drops from the die, turns and ends in a dot with nothing attached | The leader ends on the record's heading: straight down onto it, or down and along to the end of its words |
| Span and trace read as debug leftovers in a dashboard pair | One sentence: "Sentry recorded it as span … of trace …" |
| "What do you do?" twice on the play screen | A closing question that stands alone in the latest turn is printed once, as the label of the move |
| The Day/Night switch is jammed under the footer | It is the third item of the nav on both pages |
| Grey secondary text near unreadable | Turns left, the footer and "Earlier at this table" move from `--lamp-low` to `--lamp-dim` |
| Phone: Brannoc missing on the intro | With no die to show, the phone pans to the two players' panes |
| Phone: the turn numeral alone on its line | It floats beside the line |
| Wordmark has no drawn detail | Tried: a hinge between "Glass" and "screen". Reverted: the name shares its middle s, so any split reads "Glass creen" or "Glas screen". Still open |

## Open, larger

- **The palette and the one serif read as the default "tasteful dark editorial".** Not changed yet.
- **The illustration reads as a generated engraving** (even hatching, symmetric, five identical
  panes). The control's verdict says this is the heaviest weight on the score.
- **Every screen has the same composition** (band on top, two columns under it).
- **The narration**, even after the plainer prompt, still carries stock phrases ("a wet thunk",
  "fangs bared"). It is the product's output; the prompt can push further.
