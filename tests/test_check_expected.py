"""The pre-registered check counts only the record run and scores misses as misses."""
import json

from eval.check_expected import evaluate, record_runs

DESIGN = {"releases": ["v1", "v2"], "models": ["a/m1", "b/m2"], "seeds": [7, 8, 9],
          "turns_per_session": 24, "environment": "eval"}


def _run(root, release, stamp, **over):
    d = root / release / stamp
    d.mkdir(parents=True)
    s = {"commit": "abc", "dirty": False, "seeds": [9, 8, 7], "models": ["b/m2", "a/m1"],
         "turns_per_session": 24, "environment": "eval", **over}
    (d / "summary.json").write_text(json.dumps(s), encoding="utf-8")
    return d


def test_record_is_the_earliest_clean_frozen_run(tmp_path):
    _run(tmp_path, "v1", "20261211T000000Z", dirty=True)            # changed files: not counted
    _run(tmp_path, "v1", "20261211T010000Z", commit="other")        # another commit: not counted
    _run(tmp_path, "v1", "20261211T020000Z", seeds=[1, 2, 3])       # other seeds: not counted
    first = _run(tmp_path, "v1", "20261211T030000Z")
    again = _run(tmp_path, "v1", "20261211T040000Z")                # a later try does not replace it
    record, later = record_runs(DESIGN, tmp_path, "abc")
    assert record == {"v1": first}
    assert later == {"v1": [again]}


def test_verdicts():
    prereg = {"expectations": [
        {"id": "a", "release": "v2", "metric": "ghost_rolls", "per": "total", "op": "==", "value": 0, "why": ""},
        {"id": "b", "release": "v1", "metric": "ghost_rolls", "per": "sessions_with", "op": ">=", "value": 2, "why": ""},
        {"id": "c", "release": "v2", "metric": "skipped_roll_turns", "per": "total", "op": "<=", "other": "v1", "why": ""},
        {"id": "d", "release": "v2", "metric": "unbacked_hp", "per": "total", "op": "==", "value": 0, "why": ""},
        {"id": "e", "release": "v3", "metric": "ghost_rolls", "per": "total", "op": "==", "value": 0, "why": ""},
    ]}
    graded = {
        "v1": {"totals": {"v1": {"ghost_rolls": 9, "skipped_roll_turns": 4}},
               "sessions": [{"release": "v1", "ghost_rolls": 9}, {"release": "v1", "ghost_rolls": 0}]},
        "v2": {"totals": {"v2": {"ghost_rolls": 0, "skipped_roll_turns": 6, "unbacked_hp": 0}}, "sessions": []},
    }
    got = {r["id"]: (r["found"], r["verdict"]) for r in evaluate(prereg, graded)}
    assert got["a"] == (0, "PASS")
    assert got["b"] == (1, "MISS")          # one session of two had ghosts, two were expected
    assert got["c"] == (6, "MISS")          # v2 skipped more than v1
    assert got["d"] == (0, "PASS")
    assert got["e"] == (None, "PENDING")    # not graded yet
