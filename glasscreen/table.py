"""One table: the party, the foes, the ledger of rolls, and the log of turns."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .dice import Ledger, Roll


@dataclass
class Creature:
    name: str
    kind: str                      # "pc" or "foe"
    hp: int
    max_hp: int
    bonuses: dict[str, int] = field(default_factory=dict)   # e.g. {"attack": 4, "sneak": 5}
    damage: str = "1d6"
    inventory: list[str] = field(default_factory=list)
    notes: str = ""

    @property
    def down(self) -> bool:
        return self.hp <= 0


@dataclass
class TurnRecord:
    turn: int
    player: str
    narration: str
    rolls: list[dict]
    tool_calls: list[dict]
    model: str
    release: str
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    llm_calls: int
    seconds: float
    trace_id: str | None
    error: str | None = None


class Table:
    def __init__(self, session_id: str, creatures: list[Creature], scene: str, seed: int | None = None):
        self.session_id = session_id
        self.creatures = {c.name.lower(): c for c in creatures}
        self.scene = scene
        self.ledger = Ledger(seed)
        self.turn = 0
        self.log: list[TurnRecord] = []

    def find(self, name: str) -> Creature | None:
        key = (name or "").strip().lower()
        if key in self.creatures:
            return self.creatures[key]
        hits = [c for k, c in self.creatures.items() if key and (key in k or k in key)]
        return hits[0] if len(hits) == 1 else None

    def roll(self, expr: str, roller: str, reason: str) -> Roll:
        return self.ledger.roll(expr, roller, reason, self.turn)

    def status(self) -> dict:
        return {
            "scene": self.scene,
            "party": [self._sheet(c) for c in self.creatures.values() if c.kind == "pc"],
            "foes": [self._sheet(c) for c in self.creatures.values() if c.kind == "foe"],
        }

    @staticmethod
    def _sheet(c: Creature) -> dict:
        return {"name": c.name, "hp": c.hp, "max_hp": c.max_hp, "bonuses": c.bonuses,
                "damage": c.damage, "inventory": c.inventory, "down": c.down, "notes": c.notes}

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "session_id": self.session_id, "scene": self.scene, "turn": self.turn,
            "creatures": [asdict(c) for c in self.creatures.values()],
            "rolls": [r.as_dict() for r in self.ledger.rolls],
            "log": [asdict(t) for t in self.log],
        }, indent=1, ensure_ascii=False), encoding="utf-8")
