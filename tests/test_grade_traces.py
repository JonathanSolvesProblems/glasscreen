"""The trace grader rebuilds a turn from spans alone, shaped as the OpenAI Agents integration sends them."""
import json

from eval.grade_traces import grade_spans
from glasscreen.tools.game_tools import ERROR_PREFIX


def head(trace, session, turn, narration, requires_roll=True, error="", recovered="no", release="v1"):
    return {"trace_id": trace, "span_id": f"h{turn}", "sentry.op": "game.turn", "game.session": session,
            "game.turn": str(turn), "game.requires_roll": str(requires_roll), "game.narration": narration,
            "game.error": error, "game.recovered": recovered, "game.model": "m", "game.release": release,
            "game.seed": "1", "start": turn}


def tool(trace, sid, name, args, result, start):
    return {"trace_id": trace, "span_id": sid, "sentry.op": "gen_ai.execute_tool", "gen_ai.tool.name": name,
            "gen_ai.tool.call.arguments": json.dumps(args), "gen_ai.tool.call.result": result, "start": start}


def roll(trace, sid, rid, dice, faces, mod, start):
    return tool(trace, sid, "roll_dice", {"dice": dice}, json.dumps(
        {"roll_id": rid, "dice": dice, "faces": faces, "modifier": mod, "total": sum(faces) + mod}), start)


def test_pilot_turn_21_from_spans():
    t = "trace21"
    spans = [head(t, "s", 21, "Brannoc lands a crushing blow (19) and deals **8** damage."),
             roll(t, "a", "r48", "1d20+4", [15], 4, 21.1), roll(t, "b", "r49", "1d6+2", [4], 2, 21.2)]
    for i, (amt, why) in enumerate([(-6, "roll r49"), (-6, "roll r49"), (-8, "roll r49")]):
        spans.append(tool(t, f"c{i}", "change_hp", {"name": "Grisk", "amount": amt, "reason": why}, "{}", 21.3 + i / 10))
    s = grade_spans(spans)[0]
    assert (s["rolls"], s["unbacked_hp"], s["reused_rolls"]) == (2, 14, 1)
    assert s["claims_unbacked"] == 1  # the 8: no roll this turn made it


def test_ghost_turn_and_gate_block_from_spans():
    ghost = [head("g", "s", 7, "", error="MaxTurnsExceeded: ..."), roll("g", "x", "r1", "1d20+4", [10], 4, 7.1)]
    block = ERROR_PREFIX + " " + json.dumps({"isError": True, "gate": "roll_reused", "message": "r2 already paid"})
    gated = [head("k", "s", 8, "Wisp strikes for 3.", release="v1"),
             roll("k", "y", "r2", "1d6", [3], 0, 8.1),
             tool("k", "z1", "deal_damage", {"name": "Grisk", "roll_id": "r2"},
                  json.dumps({"name": "Grisk", "damage": 3, "roll_id": "r2", "hp": 11}), 8.2),
             tool("k", "z2", "deal_damage", {"name": "Grisk", "roll_id": "r2"}, block, 8.3)]
    s = grade_spans(ghost + gated)[0]
    assert s["ghost_turns"] == [7] and s["ghost_rolls"] == 1
    assert s["gate_blocks"] == 1 and s["unbacked_hp"] == 0
    assert s["per_turn"][1]["gate_blocks"][0]["kind"] == "roll_reused"
