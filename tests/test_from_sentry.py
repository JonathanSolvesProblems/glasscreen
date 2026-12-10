"""The Sentry read-back grades exactly what a local span dump grades.

A stand-in for Sentry's spans API holds typed attributes the way the spans dataset does: a
number answers only to tags[name,number], a string to its name. Grading through it must give
the same totals as grading the flat spans directly.
"""
import json
import re

from eval.from_sentry import grade_run
from eval.grade_traces import grade_spans, totals

S = "salt_stair-v2-test-s1"
ROLL = {"roll_id": "r1", "dice": "1d20+4", "faces": [12], "modifier": 4, "total": 16}
SPANS = [
    {"span_id": "a1", "trace_id": "t1", "sentry.op": "game.turn", "name": "turn 1", "status": "ok", "start": 1.0, "end": 9.0,
     "game.session": S, "game.turn": 1, "game.release": "v2", "game.model": "m", "game.mechanisms": "gate,recap,check",
     "game.narration": "Brannoc swings and the die comes up 16.", "game.recovered": "no", "game.error": "", "game.rolls": 1},
    {"span_id": "a2", "trace_id": "t1", "sentry.op": "gen_ai.chat", "name": "chat m", "status": "ok", "start": 1.1, "end": 2.0,
     "gen_ai.request.model": "m", "gen_ai.usage.input_tokens": 100, "gen_ai.usage.output_tokens": 10, "gen_ai.cost.total_tokens": 0.001},
    {"span_id": "a3", "trace_id": "t1", "sentry.op": "gen_ai.execute_tool", "name": "execute_tool roll_dice", "status": "ok",
     "start": 2.1, "end": 2.2, "gen_ai.tool.name": "roll_dice", "gen_ai.tool.call.arguments": json.dumps({"dice": "1d20+4"}),
     "gen_ai.tool.call.result": json.dumps(ROLL)},
    {"span_id": "b1", "trace_id": "t2", "sentry.op": "game.turn", "name": "turn 2", "status": "ok", "start": 10.0, "end": 19.0,
     "game.session": S, "game.turn": 2, "game.release": "v2", "game.model": "m", "game.mechanisms": "gate,recap,check",
     "game.narration": "", "game.recovered": "no", "game.error": "step limit", "game.rolls": 1},
    {"span_id": "b2", "trace_id": "t2", "sentry.op": "gen_ai.execute_tool", "name": "execute_tool roll_dice", "status": "ok",
     "start": 11.0, "end": 11.1, "gen_ai.tool.name": "roll_dice", "gen_ai.tool.call.arguments": json.dumps({"dice": "1d6"}),
     "gen_ai.tool.call.result": json.dumps({"roll_id": "r2", "dice": "1d6", "faces": [3], "modifier": 0, "total": 3})},
]
BASE = {"id": "span_id", "trace": "trace_id", "span.op": "sentry.op", "span.description": "name",
        "span.status": "status", "precise.start_ts": "start", "precise.finish_ts": "end"}


def fake_api(spans):
    calls = []

    def value(span, field):
        if field in BASE:
            return span.get(BASE[field])
        m = re.fullmatch(r"tags\[(.+),(number|string|boolean)\]", field)
        name, kind = (m.group(1), m.group(2)) if m else (field, "string")
        v = span.get(name)
        ok = {"number": isinstance(v, (int, float)) and not isinstance(v, bool),
              "string": isinstance(v, str), "boolean": isinstance(v, bool)}[kind]
        return v if ok else None

    def get(params):
        calls.append(params)
        q = dict(params)["query"]
        fields = [v for k, v in params if k == "field"]
        sort = dict(params).get("sort", "").lstrip("-")
        if sort and sort not in fields:   # the real API answers 400 to this
            raise ValueError("orderby must also be in the selected columns or groupby")
        op = re.search(r"span\.op:(\S+)", q)
        session = re.search(r"game\.session:(\S+)", q)
        traces = re.findall(r"trace:\[([^\]]*)\]", q)
        rows = []
        for s in spans:
            if op and s["sentry.op"] != op.group(1):
                continue
            if session and s.get("game.session") != session.group(1):
                continue
            if traces and not all(s["trace_id"] in t.split(",") for t in traces):
                continue
            rows.append({f: value(s, f) for f in fields})
        return {"data": rows, "_next": None}
    return get, calls


def test_read_back_grades_the_same_as_the_spans(tmp_path, monkeypatch):
    run = tmp_path / "results" / "runs" / "v2" / "x"
    run.mkdir(parents=True)
    (run / "m__s1.json").write_text(json.dumps({"session_id": S, "log": [
        {"turn": 1, "trace_id": "t1", "rolls": [ROLL]},
        {"turn": 2, "trace_id": "t2", "rolls": [{"roll_id": "r2"}]},
        {"turn": 3, "trace_id": "t3", "rolls": []},          # never reached Sentry
    ]}), encoding="utf-8")
    get, calls = fake_api(SPANS)
    monkeypatch.setattr("eval.from_sentry.ROOT", tmp_path)
    report = grade_run(run, get, "glasscreen")

    assert report["totals"] == totals(grade_spans(SPANS))
    assert report["totals"]["v2"]["ghost_rolls"] == 1          # turn 2 rolled and told nothing
    assert report["fields"]["game.turn"] == "tags[game.turn,number]"
    assert report["fields"]["game.session"] == "game.session"
    assert report["traces_found"] == 2 and report["traces_asked"] == 3
    assert report["disagreements"] == [{"session": S, "turn": 3, "trace_id": "t3", "why": "no spans in Sentry"}]
    assert "game.narration" not in report["attributes_not_found"]
    assert all(dict(c)["query"].startswith("project:glasscreen") for c in calls)


def test_a_turn_the_runner_kept_no_trace_for_is_still_graded(tmp_path, monkeypatch):
    """When a turn's code raises, the runner saves it with no trace id; its spans are in Sentry
    all the same, found through the session's turn spans, and graded."""
    run = tmp_path / "results" / "runs" / "v2" / "x"
    run.mkdir(parents=True)
    (run / "m__s1.json").write_text(json.dumps({"session_id": S, "log": [
        {"turn": 1, "trace_id": "t1", "rolls": [ROLL]},
        {"turn": 2, "trace_id": None, "rolls": [{"roll_id": "r2"}], "error": "RuntimeError: scribe"},
    ]}), encoding="utf-8")
    get, _ = fake_api(SPANS)
    monkeypatch.setattr("eval.from_sentry.ROOT", tmp_path)
    report = grade_run(run, get, "glasscreen")

    assert report["traces_only_in_sentry"] == ["t2"]
    assert report["totals"] == totals(grade_spans(SPANS))
    assert report["totals"]["v2"]["ghost_rolls"] == 1
