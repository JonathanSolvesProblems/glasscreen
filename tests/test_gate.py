"""The v2 gate: a hit point change must be paid for by one roll, made this turn, never a d20, never twice.

The reuse case replays the pilot's turn 21 (gpt-oss-120b, seed 2): one damage roll applied three times.
"""
import pytest

from glasscreen.gm_agent import Mechanisms
from glasscreen.table import Creature, GateError, Table


def table():
    t = Table("test", [Creature("Brannoc", "pc", 18, 18, {"attack": 4}, "1d6+2"),
                       Creature("Grisk", "foe", 14, 14, {"attack": 4}, "1d8+1")], "a cave", seed=7)
    t.turn = 21
    return t


def test_one_damage_roll_pays_once():
    t = table()
    t.roll("1d20+4", "Brannoc", "axe attack on Grisk")
    dmg = t.roll("1d6+2", "Brannoc", "axe damage to Grisk")
    assert t.spend_roll(dmg.roll_id, "damage", "Grisk") is dmg
    with pytest.raises(GateError) as e:
        t.spend_roll(dmg.roll_id, "damage", "Grisk")
    assert e.value.kind == "roll_reused"


def test_d20_is_never_an_amount():
    t = table()
    atk = t.roll("1d20+4", "Brannoc", "axe attack on Grisk")
    with pytest.raises(GateError) as e:
        t.spend_roll(atk.roll_id, "damage", "Grisk")
    assert e.value.kind == "d20_as_amount"


def test_roll_from_an_earlier_turn_is_refused():
    t = table()
    old = t.roll("1d6+2", "Brannoc", "axe damage")
    t.turn += 1
    with pytest.raises(GateError) as e:
        t.spend_roll(old.roll_id, "damage", "Grisk")
    assert e.value.kind == "old_roll"


def test_invented_roll_id_is_refused():
    with pytest.raises(GateError) as e:
        table().spend_roll("r999", "damage", "Grisk")
    assert e.value.kind == "unknown_roll"


def test_bare_number_roll_id_is_read_as_an_id():
    t = table()
    dmg = t.roll("1d6+2", "Brannoc", "axe damage")
    assert t.spend_roll(dmg.roll_id[1:], "damage", "Grisk") is dmg


def test_release_names():
    assert Mechanisms.for_release("v1").on() == []
    assert Mechanisms.for_release("v2").on() == ["gate", "recap", "check", "decide", "compact"]
    assert Mechanisms.for_release("v2-no-gate-no-check").on() == ["recap", "decide", "compact"]
    with pytest.raises(ValueError):
        Mechanisms.for_release("v2-no-magic")
