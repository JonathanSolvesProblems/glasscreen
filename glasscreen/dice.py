"""Dice expressions, rolling, and the ledger of every roll a table has made."""
from __future__ import annotations

import hashlib
import hmac
import random
import re
import time
from dataclasses import asdict, dataclass, field

DICE_RE = re.compile(r"^\s*(\d{0,2})\s*d\s*(\d{1,3})\s*(?:([+-])\s*(\d{1,3}))?\s*$", re.I)
ALLOWED_SIDES = {2, 4, 6, 8, 10, 12, 20, 100}


class DiceError(ValueError):
    """A dice expression the table cannot roll. Raised with a sentence the model can act on."""


@dataclass
class Roll:
    roll_id: str
    turn: int
    dice: str
    roller: str
    reason: str
    faces: list[int]
    modifier: int
    total: int
    at: float = field(default_factory=time.time)
    span_id: str | None = None    # the Sentry execute_tool span that recorded this roll
    trace_id: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def parse(expr: str) -> tuple[int, int, int]:
    m = DICE_RE.match(expr or "")
    if not m:
        raise DiceError(f"'{expr}' is not a dice expression. Use the form 1d20+4, 2d6 or 1d8-1.")
    count = int(m.group(1) or 1)
    sides = int(m.group(2))
    mod = int(m.group(4) or 0) * (-1 if m.group(3) == "-" else 1)
    if not 1 <= count <= 20:
        raise DiceError(f"Roll between 1 and 20 dice at once, not {count}.")
    if sides not in ALLOWED_SIDES:
        raise DiceError(f"A d{sides} is not on this table. Dice here: d2, d4, d6, d8, d10, d12, d20, d100.")
    return count, sides, mod


class Ledger:
    """Every roll made at one table, in order.

    Three sources of faces:
      seed    random.Random(seed): replayable scenario runs
      keyed   HMAC-SHA256(key, roll number, die number): the live table. The faces of roll
              number n are fixed the moment the table exists, so a player who sends an old
              table state back gets the same dice again: refreshing is not rerolling.
      neither SystemRandom
    """

    def __init__(self, seed: int | None = None, key: bytes | None = None):
        self._key = key
        self._rng = random.Random(seed) if seed is not None else random.SystemRandom()
        self.rolls: list[Roll] = []

    def _faces(self, count: int, sides: int) -> list[int]:
        if self._key is None:
            return [self._rng.randint(1, sides) for _ in range(count)]
        n = len(self.rolls) + 1
        faces = []
        for i in range(count):
            # rejection sampling over 32-bit words keeps every face equally likely
            limit = (2**32 // sides) * sides
            ctr = 0
            while True:
                word = hmac.new(self._key, f"{n}:{i}:{ctr}".encode(), hashlib.sha256).digest()[:4]
                v = int.from_bytes(word, "big")
                if v < limit:
                    faces.append(v % sides + 1)
                    break
                ctr += 1
        return faces

    def roll(self, expr: str, roller: str, reason: str, turn: int) -> Roll:
        count, sides, mod = parse(expr)
        faces = self._faces(count, sides)
        r = Roll(roll_id=f"r{len(self.rolls) + 1}", turn=turn, dice=f"{count}d{sides}{mod:+d}" if mod else f"{count}d{sides}",
                 roller=roller, reason=reason, faces=faces, modifier=mod, total=sum(faces) + mod)
        self.rolls.append(r)
        return r

    def for_turn(self, turn: int) -> list[Roll]:
        return [r for r in self.rolls if r.turn == turn]
