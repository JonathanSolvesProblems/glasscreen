"""Did asking the game master again rescue a silent turn? Writes results/resume.json.

Reads two runs played from the same commit with the same model, seeds and turns: release v1+resume (an empty reply
that ended normally continues the same run once, with a note asking for the roll or the reply) and plain v1 as the
control. Counts, per run, the turns the player got no reply in and why, and for v1+resume how each second run ended.
The session files keep one tool list per turn, so they cannot say which calls the second run made; Sentry can.

    py tools/resume_result.py results/runs/v1+resume/<stamp> results/runs/v1/<stamp>
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def kind(t: dict) -> str | None:
    """Why the player got no reply this turn, or None if they got one."""
    if (t.get("narration") or "").strip():
        return None
    e = t.get("error") or ""
    if not e:
        return "empty_stop"
    if e.startswith("MaxTurnsExceeded: the resumed run"):
        return "resume_cap"
    if e.startswith("MaxTurnsExceeded"):
        return "cap"
    return "other"


def read(run: Path) -> dict:
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    turns, why, resumed = 0, Counter(), Counter()
    examples = []
    for f in sorted(run.glob("*__s*.json")):
        for t in json.loads(f.read_text(encoding="utf-8"))["log"]:
            turns += 1
            k = kind(t)
            if k:
                why[k] += 1
            if t.get("resumed"):
                resumed[t["resumed"]] += 1
                examples.append({"session": f.stem, "turn": t["turn"], "trace": t["trace_id"], "resumed": t["resumed"],
                                 "rolls": len(t["rolls"]), "llm_calls": t["llm_calls"]})
    return {"run": run.relative_to(ROOT).as_posix(), "release": summary["release"], "environment": summary["environment"],
            "commit": summary["commit"], "seeds": summary["seeds"], "models": summary["models"],
            "turns_per_session": summary["turns_per_session"], "turns": turns, "no_reply": sum(why.values()),
            "no_reply_by_kind": dict(why), "resumed": dict(resumed),
            "resumed_turns": examples}


def main() -> int:
    resume, control = (read((ROOT / a).resolve()) for a in sys.argv[1:3])
    same = all(resume[k] == control[k] for k in ("commit", "seeds", "models", "turns_per_session", "turns"))
    if not same or not resume["release"].endswith("+resume") or control["release"] != "v1":
        raise SystemExit("the two runs differ in commit, seeds, model or turns, or are not v1+resume and v1")
    out = {"resume": resume, "control": control,
           "first_run_empty_stops": sum(resume["resumed"].values()),
           "replied_after_resume": resume["resumed"].get("replied", 0)}
    path = ROOT / "results" / "resume.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"v1+resume: {out['first_run_empty_stops']} empty stops resumed, {out['replied_after_resume']} replied; "
          f"no reply {resume['no_reply']}/{resume['turns']} {resume['no_reply_by_kind']}")
    print(f"v1 control: no reply {control['no_reply']}/{control['turns']} {control['no_reply_by_kind']}")
    print(f"wrote {path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
