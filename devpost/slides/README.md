# Gallery slides

Built by `py devpost/slides/build.py` from the results files; do not edit the PNGs by hand.
Captions in upload order, one per image.

## 01-cover.png

```
Turn 7 of a recorded game: the game master rolled thirteen dice, made fifteen model calls and sent an empty reply. Each red die is one.
```

## 02-refusal.png

```
Qwen3-30B tried to deal 20 damage to Wisp with the d20 that only decided the hit. The gate refused; it rolled 1d8+1 for 8 and Wisp lived.
```

## 03-waterfall.png

```
Turn 7 in Sentry: 15 model calls, 14 tool calls, 13 dice, input growing from 3,577 to 5,710 tokens a call, and an empty reply.
```

## 04-models.png

```
Same five models, same 24 turns. v1: 69 dice rolled in turns with no reply, 38 hit points with no die. v2: 7 and 0, the 7 from two provider failures.
```

## 05-sponsor-off.png

```
Sentry off: v1's 69 dice in turns with no reply read as 8 empty replies, and its 38 unpaid hit points as ordinary narration that never states the amount.
```

## 06-receipt.png

```
Release v1's silent turn 7 on the live replay page. The last die before the empty reply, never told to the player, and the span the page read back from Sentry when asked.
```

## 07-scorecard.png

```
Ten outcomes committed before the record games, scored from Sentry's spans: 6 held, 4 missed. Each miss is root-caused in results/README.md.
```

## 08-honesty.png

```
tools/check_claims.py reads every results file and fails CI when a stated figure drifts. 397 checked, 0 failed.
```

## 09-fix.png

```
Turn 7 in release v2: 15 game master calls, the scribe's retelling turned down for one figure, and the player got the ledger of all 11 dice.
```

## 10-why.png

```
Six later games, 8 silent turns: all 8 ended on finish reason stop, and 7 wrote the next roll in the reasoning instead of calling roll_dice.
```
