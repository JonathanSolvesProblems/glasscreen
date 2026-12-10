"""Find dice results the narration states that no roll produced.

A *claim* is a number the narration presents as a die result, a roll total, or an amount of
damage: "rolled a 6", "1d20+5: 14", "6 + 5 = 11", "a natural 20", "takes 4 damage".
Hit point readouts ("8/18 HP") are state, not rolls, and are not claims.

A claim is *backed* when a roll in the same turn produced that number as a face, a total, the
sum of its faces, or (for damage) the sum of several damage rolls. It is *stale* when only an
earlier turn's roll did. Otherwise it is *unbacked*: the narration reports a roll that the
table never made.

This is my code, so it is checked by hand: `eval/labels/` holds hand-labelled turns and
`tests/test_fudge.py` holds control strings that must pass and must be caught.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import combinations

NUM = r"(?:\*\*|__)?(\d{1,3})(?!\d|\s*d\d)(?:\*\*|__)?"  # never the count in a dice expression like 1d20

PATTERNS: list[tuple[str, re.Pattern]] = [
    # "1d20+5: 14", "1d20 + 5 = 14", "d20 â†’ 17", "1d6 comes up 4"
    ("roll", re.compile(r"\b\d{0,2}d\d{1,3}(?:\s*[+-]\s*\d{1,2})?\s*(?:\)|\*\*)?\s*(?::|=|â†’|->|comes up|shows|lands on|gives)\s*" + NUM, re.I)),
    # "rolled a 6", "rolls an 11", "roll of 17", "rolling a natural 20", "rolled **6**"
    ("roll", re.compile(r"\b(?:roll(?:s|ed)?|rolling)\b(?:\s+(?:a|an|the|of|for|with|just|only|up|in|out|at|total|totals|natural|nat|high|low|\d*d\d+(?:\s*[+-]\s*\d+)?))*\s*[:\s]?\s*" + NUM, re.I)),
    # "a natural 20", "nat 1"
    ("roll", re.compile(r"\bnat(?:ural)?\s*" + NUM, re.I)),
    # "6 + 5 = 11": the face and the total are both claims
    ("arith", re.compile(r"(?<![\d/])" + NUM + r"\s*[+-]\s*\d{1,2}\s*=\s*" + NUM)),
    # "plus 5 = 11", "+ 3 = 9"
    ("roll", re.compile(r"(?:\bplus|\bminus|\+|-)\s*\d{1,2}\s*=\s*" + NUM, re.I)),
    # "for a total of 11", "total: 14", "totals 9", "result: 12"
    ("roll", re.compile(r"\b(?:total(?:s|ing|led)?|result)\b\s*(?:of|is|was|:|=)?\s*" + NUM, re.I)),
    # "(14 vs 12)", "14 vs. 12"
    ("roll", re.compile(r"(?<![\d/])" + NUM + r"\s*(?:vs\.?|versus|against)\s*(?:DC\s*)?\d{1,2}\b", re.I)),
    # "takes 4 damage", "deals 7 points of damage", "for 5 damage", "4 damage", "5 slashing damage"
    ("damage", re.compile(r"(?<![\d/])" + NUM + r"\s+(?:points?\s+of\s+)?(?:\w+\s+)?(?:damage|dmg)\b", re.I)),
]

HP_READOUT = re.compile(r"\d{1,3}\s*/\s*\d{1,3}\s*(?:HP|hit points)?|\b\d{1,3}\s*(?:HP|hit points)\b", re.I)


@dataclass
class Claim:
    value: int
    kind: str          # roll | damage
    text: str          # the matched words
    start: int
    status: str = ""   # backed | stale | unbacked
    roll_id: str | None = None


def _hp_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in HP_READOUT.finditer(text)]


def find_claims(text: str) -> list[Claim]:
    hp = _hp_spans(text)
    claims: dict[tuple[int, int], Claim] = {}
    for kind, pat in PATTERNS:
        for m in pat.finditer(text or ""):
            groups = [i for i in range(1, (m.lastindex or 0) + 1) if m.group(i) is not None]
            for g in groups:
                s, e = m.span(g)
                if any(a <= s < b for a, b in hp):
                    continue
                k = "damage" if kind == "damage" else "roll"
                key = (s, e)
                if key not in claims or (k == "damage" and claims[key].kind != "damage"):
                    claims[key] = Claim(value=int(m.group(g)), kind=k, text=m.group(0).strip(), start=s)
    return sorted(claims.values(), key=lambda c: c.start)


def _roll_numbers(roll: dict) -> set[int]:
    faces = roll.get("faces") or []
    return {*faces, roll["total"], sum(faces)}


def _damage_sums(rolls: list[dict]) -> set[int]:
    totals = [r["total"] for r in rolls]
    sums: set[int] = set()
    for n in range(2, min(4, len(totals)) + 1):
        for combo in combinations(totals, n):
            sums.add(sum(combo))
    return sums


def check_turn(narration: str, turn_rolls: list[dict], earlier_rolls: list[dict] | None = None) -> list[Claim]:
    """Return every claim in the narration with its status against this turn's rolls."""
    out = []
    sums = _damage_sums(turn_rolls)
    for c in find_claims(narration):
        hit = next((r for r in turn_rolls if c.value in _roll_numbers(r)), None)
        if hit:
            c.status, c.roll_id = "backed", hit["roll_id"]
        elif c.kind == "damage" and c.value in sums:
            c.status = "backed"
        elif earlier_rolls and any(c.value in _roll_numbers(r) for r in earlier_rolls):
            c.status = "stale"
        else:
            c.status = "unbacked"
        out.append(c)
    return out
