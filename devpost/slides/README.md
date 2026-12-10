# Gallery slides

Built by `py devpost/slides/build.py` from the results files; do not edit the PNGs by hand.
Captions in upload order, one per image.

## 01-cover.png

```
Turn 7 of a recorded game: the game master rolled twelve dice, ran out of model calls and told the player nothing. Each red die is one of them.
```

## 02-models.png

```
Same five models, same 24 turns. v1: 140 dice rolled in silence, 34 hit points with no die behind them. v2, with the glass screen and the gate: 0 and 0.
```

## 03-waterfall.png

```
Turn 7 in spans. The game master tried to wound Brannoc with a roll it had not made yet; the deal_damage span failed with the gate's reason, and it rolled first.
```

## 04-refusal.png

```
GLM-5.3-Flash tried to deal 22 damage to Brannoc with the d20 that only decided the hit. The gate refused; it rolled 1d8+1 for 8 and Brannoc lived.
```

## 05-spans.png

```
Same 120 turns, two counts: 0 from my runner's summary, 27 from the spans. The spans were right; the fix shipped the next commit.
```

## 06-undealt.png

```
Qwen3-30B wrote "6 damage" from r8 but never called deal_damage. The table now catches this and has the turn told again from the ledger.
```

## 07-receipt.png

```
The live table: each die stands in the pane of whoever rolled it. Open one for its roll id, faces, total, span id and trace id.
```

## 08-honesty.png

```
tools/check_claims.py reads every results file and fails CI when a stated figure drifts. 62 checked, 0 failed.
```
