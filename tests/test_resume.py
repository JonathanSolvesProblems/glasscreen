"""+resume: an empty reply that ended normally is not a finished turn.

Found from Sentry on 15 Dec 2026: in six games of release v1, 8 of 48 turns ended with an empty
reply, every one on finish reason `stop`, and 7 of the 8 had the next roll_dice arguments written
in the model's reasoning instead of a tool call. The same run now continues once and is asked for
the call or the reply. No roll is undone or made again.

Tried against plain v1 on the same seeds, it turned none of 7 silent turns into a reply
(results/resume.json), so the live table stays on v2. These tests keep the mechanism honest.
"""
import asyncio

import openai
import httpx
import pytest

from glasscreen import session
from glasscreen.gm_agent import GameMaster, Mechanisms, V2_MECHANISMS, base_release
from glasscreen.session import RESUME_NOTE, RESUME_STEPS, ledger_recap, play_turn
from glasscreen.table import Creature, Table


class R:
    def __init__(self, out, history=None):
        self.final_output, self.raw_responses, self.new_items = out, [], []
        self._history = history or []

    def to_input_list(self):
        return list(self._history)


def _table():
    return Table("s", [Creature("Brannoc", "pc", 18, 18), Creature("Grisk", "foe", 14, 14)], "cave", seed=3)


def _runner(monkeypatch, second):
    """The game master rolls to hit, then stops with nothing to say; `second` is the resumed run."""
    calls = []

    async def run(agent, inp, context=None, max_turns=None):
        calls.append((agent, inp, max_turns))
        if agent == "gm" and len(calls) == 1:
            context.roll("1d20+4", "Brannoc", "axe attack on Grisk")
            return R("", history=[*inp, {"role": "assistant", "content": ""}])
        if agent == "gm":
            return second(context)
        return R("The scribe tells it.")
    monkeypatch.setattr(session.Runner, "run", run)
    return calls


@pytest.mark.parametrize("release, on", [
    ("v1", []),
    ("v1+resume", ["resume"]),
    ("v2", list(V2_MECHANISMS)),
    ("v2+resume", [*V2_MECHANISMS, "resume"]),
    ("v2-no-gate+resume", [m for m in V2_MECHANISMS if m != "gate"] + ["resume"]),
    ("v2-no-recap-no-check", ["gate", "decide", "compact"]),
])
def test_release_names(release, on):
    assert Mechanisms.for_release(release).on() == on
    assert base_release(release) == release[:2]


@pytest.mark.parametrize("bad", ["v3", "v1resume", "v2+nudge", "v2-gate", "v1+resume+"])
def test_release_names_that_do_not_parse(bad):
    with pytest.raises(ValueError):
        Mechanisms.for_release(bad)


def test_resumed_run_makes_the_call_it_skipped_and_replies(monkeypatch):
    def second(table):
        table.roll("1d20+4", "Brannoc", "axe attack on Grisk, again")
        return R("Brannoc swings again and the goblin chief staggers.")
    calls = _runner(monkeypatch, second)
    t = _table()
    gm = GameMaster(release="v1+resume", mech=Mechanisms.for_release("v1+resume"), agent="gm")
    rec, history = asyncio.run(play_turn(t, gm, [], "Keep going until the fight is over.", "m"))

    assert rec.resumed == "replied" and rec.narration.startswith("Brannoc swings")
    assert rec.recovered is None and rec.error is None
    assert len(rec.rolls) == 2                               # the first roll stands; nothing was rolled again
    assert [c[0] for c in calls] == ["gm", "gm"]
    assert calls[1][1][-1] == {"role": "system", "content": RESUME_NOTE} and calls[1][2] == RESUME_STEPS
    assert calls[1][1][-2] == {"role": "assistant", "content": ""}   # it continues the same run


def test_v1_without_resume_leaves_the_turn_silent(monkeypatch):
    calls = _runner(monkeypatch, lambda table: pytest.fail("v1 must not resume"))
    t = _table()
    gm = GameMaster(release="v1", mech=Mechanisms.for_release("v1"), agent="gm")
    rec, _ = asyncio.run(play_turn(t, gm, [], "Keep going.", "m"))
    assert rec.narration == "" and rec.resumed is None and len(calls) == 1


def test_a_resumed_run_that_is_silent_again_is_recorded_as_silent(monkeypatch):
    _runner(monkeypatch, lambda table: R(""))
    t = _table()
    gm = GameMaster(release="v1+resume", mech=Mechanisms.for_release("v1+resume"), agent="gm")
    rec, _ = asyncio.run(play_turn(t, gm, [], "Keep going.", "m"))
    assert rec.narration == "" and rec.resumed == "silent" and rec.error is None


def test_a_resumed_run_that_fails_goes_to_the_recap(monkeypatch):
    req = httpx.Request("POST", "https://api.example/v1/chat/completions")

    def second(table):
        raise openai.APITimeoutError(request=req)
    calls = _runner(monkeypatch, second)
    t = _table()
    gm = GameMaster(release="v2+resume", mech=Mechanisms.for_release("v2+resume"), agent="gm", scribe="scribe")
    rec, _ = asyncio.run(play_turn(t, gm, [], "Keep going.", "m"))
    assert rec.resumed == "error" and rec.error.startswith("APITimeoutError")
    assert rec.recovered == "recap" and rec.narration == "The scribe tells it."
    assert [c[0] for c in calls] == ["gm", "gm", "scribe"]
    assert len(rec.rolls) == 1 and ledger_recap(t, 1)


def test_a_reply_on_the_first_run_is_never_resumed(monkeypatch):
    calls = []

    async def run(agent, inp, context=None, max_turns=None):
        calls.append(agent)
        return R("Brannoc waits.")
    monkeypatch.setattr(session.Runner, "run", run)
    gm = GameMaster(release="v1+resume", mech=Mechanisms.for_release("v1+resume"), agent="gm")
    rec, _ = asyncio.run(play_turn(_table(), gm, [], "Wait.", "m"))
    assert rec.resumed is None and calls == ["gm"]
