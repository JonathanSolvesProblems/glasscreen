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
    aliases: list[str] = field(default_factory=list)   # how the narration may name it: "the chief"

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
    hp_events: list[dict] = field(default_factory=list)
    gate_blocks: list[dict] = field(default_factory=list)
    recovered: str | None = None       # v2: "recap" (the game master never finished) or "rewrite" (unbacked numbers)
    draft: str | None = None           # v2: the game master's own words, when they were rewritten
    resumed: str | None = None         # +resume: "replied", "silent" or "error" after an empty reply


class GateError(ValueError):
    """The table refused a hit point change no die paid for. `kind` groups it in Sentry Issues."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


class Table:
    def __init__(self, session_id: str, creatures: list[Creature], scene: str, seed: int | None = None,
                 key: bytes | None = None):
        self.session_id = session_id
        self.creatures = {c.name.lower(): c for c in creatures}
        self.scene = scene
        self.ledger = Ledger(seed, key)
        self.turn = 0
        self.log: list[TurnRecord] = []
        self.hp_events: list[dict] = []          # every hit point change, kept even when the turn fails
        self.gate_blocks: list[dict] = []        # every change the v2 gate refused
        self.spent: dict[str, str] = {}          # roll_id -> who it was spent on (v2: one roll pays once)
        self.decided_turn = 0                    # v2 decide: the turn whose roll decision has been made

    def change_hp(self, c: Creature, amount: int, reason: str, roll_id: str | None = None) -> None:
        before = c.hp
        c.hp = max(0, min(c.max_hp, c.hp + int(amount)))
        self.hp_events.append({"turn": self.turn, "name": c.name, "amount": int(amount), "reason": reason,
                               "roll_id": roll_id, "before": before, "after": c.hp})

    def spend_roll(self, roll_id: str, purpose: str, target: str) -> Roll:
        """The v2 gate: return the roll if it may pay for this change, else raise GateError.

        A roll pays only in the turn it was made, only once, and only for its own kind of
        effect: a d20 decides whether something happens, it is never an amount of damage.
        """
        rid = (roll_id or "").strip().lower()
        if not rid.startswith("r"):
            rid = f"r{rid}"
        roll = next((r for r in self.ledger.rolls if r.roll_id == rid), None)
        if roll is None:
            ids = ", ".join(r.roll_id for r in self.ledger.for_turn(self.turn)) or "none yet"
            raise GateError("unknown_roll", f"There is no roll {roll_id!r}. Rolls made this turn: {ids}. "
                                            f"Roll the {purpose} with roll_dice first, then pass its roll_id.")
        if roll.turn != self.turn:
            raise GateError("old_roll", f"{rid} was rolled in turn {roll.turn}; this is turn {self.turn}. "
                                        f"Roll fresh {purpose} dice with roll_dice for this turn.")
        if "d20" in roll.dice:
            raise GateError("d20_as_amount", f"{rid} is a d20 ({roll.reason}); it decides whether a hit lands, "
                                             f"it is not {purpose}. Roll the {purpose} dice (the attacker's damage, e.g. 1d6+2) and pass that roll_id.")
        if rid in self.spent:
            raise GateError("roll_reused", f"{rid} ({roll.total}) already paid for a change on {self.spent[rid]}. "
                                           f"One roll pays once: roll again with roll_dice for another hit.")
        self.spent[rid] = target
        return roll

    def block(self, tool: str, target: str, roll_id: str, e: GateError) -> None:
        self.gate_blocks.append({"turn": self.turn, "tool": tool, "name": target, "roll_id": roll_id,
                                 "kind": e.kind, "message": str(e)})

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

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id, "scene": self.scene, "turn": self.turn,
            "creatures": [asdict(c) for c in self.creatures.values()],
            "rolls": [r.as_dict() for r in self.ledger.rolls],
            "hp_events": self.hp_events, "gate_blocks": self.gate_blocks, "spent": self.spent,
            "log": [asdict(t) for t in self.log],
        }

    @classmethod
    def from_dict(cls, d: dict, key: bytes | None = None) -> "Table":
        """Rebuild a table from to_dict() output (the live table's signed state)."""
        t = cls(d["session_id"], [Creature(**c) for c in d["creatures"]], d["scene"], key=key)
        t.turn = d["turn"]
        t.ledger.rolls = [Roll(**r) for r in d["rolls"]]
        t.hp_events = list(d.get("hp_events", []))
        t.gate_blocks = list(d.get("gate_blocks", []))
        t.spent = dict(d.get("spent", {}))
        t.log = [TurnRecord(**r) for r in d.get("log", [])]
        return t

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=1, ensure_ascii=False), encoding="utf-8")
