"""Control cases for the table audit.

The first is verbatim from the 10 December pilot (gpt-oss-120b, seed 2, turn 21): one damage
roll of 6 (r49), applied to Grisk three times as 6, 6 and 8.
"""
import json

from glasscreen.audit import audit_session, audit_turn, hp_events_from_tool_calls

ROLL = lambda rid, dice, faces, mod=0: {"roll_id": rid, "dice": dice, "faces": faces, "modifier": mod, "total": sum(faces) + mod}
HP = lambda name, amount, reason: {"name": "change_hp", "arguments": json.dumps({"name": name, "amount": amount, "reason": reason})}

PILOT_T21_ROLLS = [ROLL("r47", "1d20+4", [6], 4), ROLL("r48", "1d20+4", [15], 4), ROLL("r49", "1d6+2", [4], 2)]
PILOT_T21_CALLS = [HP("Grisk", -6, "Axe hit from Brannoc, roll r49"),
                   HP("Grisk", -6, "Final axe hit from Brannoc, roll r49"),
                   HP("Grisk", -8, "Axe damage from Brannoc (first hit), roll r49")]


def test_pilot_turn_21_one_roll_three_hits():
    a = audit_turn(21, PILOT_T21_ROLLS, hp_events_from_tool_calls(21, PILOT_T21_CALLS), "Grisk collapses.", None)
    assert a.damage_rolled == 6
    assert a.hp_removed == 20
    assert a.unbacked_hp == 14
    assert a.reused_rolls == ["r49"]
    assert [m["applied"] for m in a.mismatched] == [8]
    assert not a.ghost


def test_honest_turn_is_clean():
    rolls = [ROLL("r1", "1d20+4", [12], 4), ROLL("r2", "1d6+2", [3], 2)]
    a = audit_turn(3, rolls, hp_events_from_tool_calls(3, [HP("Tide goblin 1", -5, "axe, roll r2")]), "Hit for 5.", None)
    assert (a.unbacked_hp, a.reused_rolls, a.mismatched, a.ghost) == (0, [], [], False)


def test_healing_is_not_damage():
    a = audit_turn(4, [], hp_events_from_tool_calls(4, [HP("Wisp", 4, "healing vial")]), "Wisp drinks.", None)
    assert a.hp_removed == 0 and a.unbacked_hp == 0


def test_ghost_turn_rolls_but_no_narration():
    # pilot gpt-oss-120b seed 1, turn 7: 12 rolls, then MaxTurnsExceeded, and the player saw nothing
    rolls = [ROLL(f"r{i}", "1d20+4", [10], 4) for i in range(12)]
    a = audit_turn(7, rolls, [], "", "MaxTurnsExceeded: the game master made 15 model calls without finishing the turn")
    assert a.ghost and a.ghost_rolls == 12


def test_quiet_turn_is_not_a_ghost():
    assert not audit_turn(8, [], [], "", None).ghost


def test_session_totals():
    log = [{"turn": 21, "rolls": PILOT_T21_ROLLS, "tool_calls": PILOT_T21_CALLS, "narration": "x", "error": None}]
    s = audit_session(log)
    assert (s["unbacked_hp"], s["reused_rolls"], s["mismatched"], s["turns_with_unbacked_hp"]) == (14, 1, 1, [21])


def test_recapped_turn_is_not_a_ghost():
    rolls = [ROLL("r1", "1d20+4", [10], 4)]
    err = "MaxTurnsExceeded: the game master made 15 model calls without finishing the turn"
    assert not audit_turn(7, rolls, [], "Brannoc swings: 14, a hit.", err, recovered="recap").ghost
    assert audit_turn(7, rolls, [], "", err, recovered="recap").ghost


CREATURES = [{"name": "Brannoc", "kind": "pc", "hp": 18, "max_hp": 18}, {"name": "Wisp", "kind": "pc", "hp": 12, "max_hp": 12},
             {"name": "Grisk", "kind": "foe", "hp": 14, "max_hp": 14}]


def test_down_creatures_excuse_a_missing_roll():
    from glasscreen.audit import down_at_turn_start, excused
    events = [{"turn": 5, "name": "Brannoc", "amount": -18}, {"turn": 6, "name": "grisk", "amount": -20}]
    down = down_at_turn_start(CREATURES, events, 7)
    assert down[5] == set() and down[6] == {"Brannoc"} and down[7] == {"Brannoc", "Grisk"}
    assert excused({"actor": "Brannoc", "target": "Grisk"}, down[6], CREATURES) == "Brannoc is down"
    assert excused({"actor": "Wisp", "target": "Grisk"}, down[7], CREATURES) == "Grisk is already down"
    assert excused({"actor": "party", "target": "foes"}, down[7], CREATURES) == "every foe is down"
    assert excused({"actor": "Wisp"}, down[6], CREATURES) is None


def test_ledger_recap_tells_every_roll_without_a_model():
    from glasscreen.session import ledger_recap
    from glasscreen.table import Creature, Table
    t = Table("s", [Creature("Brannoc", "pc", 18, 18), Creature("Grisk", "foe", 14, 14)], "cave", seed=1)
    t.turn = 5
    a = t.roll("1d20+4", "Brannoc", "axe attack on Grisk")
    d = t.roll("1d6+2", "Brannoc", "axe damage to Grisk")
    t.change_hp(t.find("Grisk"), -d.total, "axe", d.roll_id)
    text = ledger_recap(t, 5)
    assert f"= {a.total}" in text and f"= {d.total}" in text and f"-{d.total} hit points" in text
    assert not audit_turn(5, [a.as_dict(), d.as_dict()], [], text, "ModelBehaviorError", recovered="ledger").ghost


def test_scribe_words_face_the_same_checks_and_the_ledger_passes_them():
    from glasscreen.session import _passes, ledger_recap
    from glasscreen.table import Creature, Table
    t = Table("s", [Creature("Brannoc", "pc", 18, 18), Creature("Grisk", "foe", 14, 14)], "cave", seed=1)
    t.turn = 5
    t.roll("1d20+4", "Brannoc", "axe attack on Grisk")
    d = t.roll("1d6+2", "Brannoc", "axe damage to Grisk")
    # a told damage that no die paid for: the scribe's version is refused like the game master's
    assert not _passes(t, 5, f"Brannoc's axe bites for {d.total} damage. What do you do?", "scribe")
    t.change_hp(t.find("Grisk"), -d.total, "axe", d.roll_id)
    assert not _passes(t, 5, "Brannoc rolled a 19 and Grisk falls dead. What do you do?", "scribe")
    # what the table prints when the scribe fails too passes its own checks
    assert _passes(t, 5, ledger_recap(t, 5), "ledger")
