"""Keyed dice: the faces of roll n are fixed by the key, so replaying a table state cannot reroll."""
from collections import Counter

from glasscreen.dice import Ledger


def test_keyed_rolls_repeat_for_the_same_roll_number():
    a, b = Ledger(key=b"k1"), Ledger(key=b"k1")
    assert [a.roll("1d20", "x", "y", 1).total for _ in range(5)] == [b.roll("1d20", "x", "y", 1).total for _ in range(5)]


def test_different_keys_differ():
    a, b = Ledger(key=b"k1"), Ledger(key=b"k2")
    assert [a.roll("3d20", "x", "y", 1).faces for _ in range(5)] != [b.roll("3d20", "x", "y", 1).faces for _ in range(5)]


def test_keyed_d20_is_roughly_uniform():
    led = Ledger(key=b"fair")
    counts = Counter(f for _ in range(1000) for f in led.roll("20d20", "x", "y", 1).faces)
    assert set(counts) == set(range(1, 21))
    assert all(700 < c < 1300 for c in counts.values())  # 20,000 faces, 1,000 expected each


def test_table_round_trip_keeps_the_dice_sequence():
    from glasscreen.table import Creature, Table
    key = b"table-key"
    t = Table("s", [Creature("Wisp", "pc", 12, 12)], "scene", key=key)
    t.turn = 1
    t.roll("1d20", "Wisp", "sneak")
    saved = t.to_dict()
    a, b = Table.from_dict(saved, key=key), Table.from_dict(saved, key=key)
    assert a.roll("1d20", "Wisp", "again").faces == b.roll("1d20", "Wisp", "again").faces
    assert a.to_dict()["rolls"][0] == saved["rolls"][0]
