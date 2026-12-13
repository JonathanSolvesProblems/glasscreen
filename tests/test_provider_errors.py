"""A provider that fails mid-turn, after dice were rolled, must not hide them.

Found by the pre-registered traced run (10 Dec 2026): Nebius answered 529 and timed out once
each, after the game master had rolled (and in one turn healed Brannoc 6 hit points). The error
escaped play_turn, the recap never ran, and the player was told nothing of 7 rolls.
"""
import asyncio

import httpx
import openai
import pytest

from glasscreen import session
from glasscreen.gm_agent import GameMaster, Mechanisms
from glasscreen.session import ledger_recap, play_turn
from glasscreen.table import Creature, Table

REQ = httpx.Request("POST", "https://api.example/v1/chat/completions")


def overloaded():
    return openai.InternalServerError("Error code: 529 - System is overloaded",
                                      response=httpx.Response(529, request=REQ), body=None)


def _table():
    t = Table("s", [Creature("Brannoc", "pc", 18, 18), Creature("Grisk", "foe", 14, 14)], "cave", seed=3)
    t.find("Brannoc").hp = 4
    return t


def _fake_runner(monkeypatch, scribe_error):
    async def run(agent, inp, context=None, max_turns=None):
        if agent == "gm":   # the tools ran, then the provider failed before the game master could speak
            r = context.roll("2d4+2", "Brannoc", "healing potion")
            context.change_hp(context.find("Brannoc"), r.total, "healing potion", r.roll_id)
            raise overloaded()
        raise scribe_error
    monkeypatch.setattr(session.Runner, "run", run)


@pytest.mark.parametrize("scribe_error", [openai.APITimeoutError(request=REQ), overloaded()])
def test_rolls_made_before_a_provider_error_are_told(monkeypatch, scribe_error):
    _fake_runner(monkeypatch, scribe_error)
    t = _table()
    gm = GameMaster(release="v2", mech=Mechanisms.for_release("v2"), agent="gm", scribe="scribe")
    rec, _ = asyncio.run(play_turn(t, gm, [], "Brannoc drinks his potion.", "m"))

    roll = t.ledger.for_turn(1)[0]
    assert rec.error.startswith("InternalServerError")
    assert rec.recovered == "ledger"                       # the scribe could not reach the model either
    assert rec.narration == ledger_recap(t, 1)
    assert f"= {roll.total}" in rec.narration and f"now {4 + roll.total}" in rec.narration
    assert t.turn == 1 and len(t.log) == 1                 # the turn stands; nothing is rolled again


def test_v1_records_the_failed_turn_instead_of_raising(monkeypatch):
    """v1 has no recap: the turn is a ghost, but it is recorded on the turn's span with its error."""
    _fake_runner(monkeypatch, AssertionError("v1 has no scribe"))
    t = _table()
    gm = GameMaster(release="v1", mech=Mechanisms.for_release("v1"), agent="gm")
    rec, _ = asyncio.run(play_turn(t, gm, [], "Brannoc drinks his potion.", "m"))
    assert rec.narration == "" and rec.error.startswith("InternalServerError") and len(rec.rolls) == 1


def test_an_unnamed_death_the_table_does_not_show_is_retold(monkeypatch):
    """The game master tells a kill in words ("it crumples") while the table has the goblin standing.

    The table's check sends the turn to the scribe; the draft is kept beside the turn.
    """
    told = []

    class R:
        def __init__(self, out):
            self.final_output, self.raw_responses, self.new_items = out, [], []

        def to_input_list(self):
            return []

    async def run(agent, inp, context=None, max_turns=None):
        if agent == "gm":
            r = context.roll("1d4", "Brannoc", "fist damage to Grisk")
            context.change_hp(context.find("Grisk"), -r.total, "fist damage to Grisk", r.roll_id)
            return R("Brannoc's fist lands. The chief staggers, then crumples, lifeless.")
        told.append(inp)
        return R("Brannoc's fist lands and Grisk staggers, still on his feet.")

    monkeypatch.setattr(session.Runner, "run", run)
    t = Table("s", [Creature("Brannoc", "pc", 18, 18), Creature("Grisk", "foe", 14, 14)], "cave", seed=3)
    gm = GameMaster(agent="gm", scribe="scribe", release="v2", mech=Mechanisms.for_release("v2"))
    rec, _ = asyncio.run(play_turn(t, gm, [], "Brannoc punches the chief.", "m"))
    assert rec.recovered == "rewrite"
    assert rec.draft.endswith("crumples, lifeless.")
    assert "still on his feet" in rec.narration
