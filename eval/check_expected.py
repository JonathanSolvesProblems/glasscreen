"""Score the pre-registered expectations against the runs graded from Sentry.

    python -m eval.check_expected            # writes results/expected_vs_found.json

results/preregistered.json was committed and tagged eval-freeze before any of its games was
played. This script finds, for each release, the earliest run played at that commit with no
changed tracked files and the pre-registered design (models, seeds, turns, environment), reads
the counts eval/from_sentry.py wrote from Sentry's spans, and marks each expectation PASS, MISS
or PENDING. A miss is a result to publish, not an error, so the exit code is 0 either way; it is
2 only when the tag or the record runs are missing.
"""
from __future__ import annotations

import json
import operator
import subprocess
import sys
from pathlib import Path

from glasscreen.config import ROOT

OPS = {"==": operator.eq, "<=": operator.le, ">=": operator.ge, "<": operator.lt, ">": operator.gt}


def frozen_commit(root: Path = ROOT) -> str | None:
    r = subprocess.run(["git", "rev-list", "-n", "1", "eval-freeze"], cwd=root, capture_output=True, text=True)
    return r.stdout.strip() or None


def record_runs(design: dict, runs_root: Path, frozen: str) -> tuple[dict, dict]:
    """The record run per release (earliest valid stamp), and the other valid runs, which do not count."""
    record, later = {}, {}
    for release in design["releases"]:
        ok = []
        for f in sorted((runs_root / release).glob("*/summary.json")):
            s = json.loads(f.read_text(encoding="utf-8"))
            if (s.get("commit") == frozen and s.get("dirty") is False
                    and sorted(s.get("seeds") or []) == sorted(design["seeds"])
                    and sorted(s.get("models") or []) == sorted(design["models"])
                    and s.get("turns_per_session") == design["turns_per_session"]
                    and s.get("environment") == design["environment"]):
                ok.append(f.parent)
        if ok:
            record[release], later[release] = ok[0], ok[1:]
    return record, later


def value(graded: dict, release: str, metric: str, per: str):
    if per == "total":
        return (graded.get("totals", {}).get(release) or {}).get(metric)
    if per == "sessions_with":
        return sum(1 for s in graded.get("sessions", []) if s.get("release") == release
                   and (len(s[metric]) if isinstance(s.get(metric), list) else (s.get(metric) or 0)) > 0)
    raise ValueError(f"unknown per {per!r}")


def evaluate(prereg: dict, graded_by_release: dict) -> list[dict]:
    out = []
    for e in prereg["expectations"]:
        g = graded_by_release.get(e["release"])
        found = value(g, e["release"], e["metric"], e["per"]) if g else None
        if "other" in e:
            g2 = graded_by_release.get(e["other"])
            target = value(g2, e["other"], e["metric"], e["per"]) if g2 else None
        else:
            target = e["value"]
        if found is None or target is None:
            verdict = "PENDING"
        else:
            verdict = "PASS" if OPS[e["op"]](found, target) else "MISS"
        out.append({"id": e["id"], "release": e["release"], "metric": e["metric"], "per": e["per"],
                    "expected": f"{e['op']} {e.get('other', e.get('value'))}", "target": target,
                    "found": found, "verdict": verdict, "why": e["why"]})
    return out


def main() -> int:
    prereg = json.loads((ROOT / "results" / "preregistered.json").read_text(encoding="utf-8"))
    frozen = frozen_commit()
    if not frozen:
        print("no eval-freeze tag: nothing has been frozen yet")
        return 2
    record, later = record_runs(prereg["design"], ROOT / "results" / "runs", frozen)
    graded, coverage = {}, {}
    for release, d in record.items():
        p = d / "graded_from_sentry.json"
        if p.exists():
            g = json.loads(p.read_text(encoding="utf-8"))
            graded[release] = g
            coverage[release] = {"traces_asked": g.get("traces_asked"), "traces_found": g.get("traces_found")}
    rows = evaluate(prereg, graded)
    report = {"frozen_commit": frozen,
              "record_runs": {r: str(d.relative_to(ROOT)).replace("\\", "/") for r, d in record.items()},
              "later_runs_not_counted": {r: [str(d.relative_to(ROOT)).replace("\\", "/") for d in ds] for r, ds in later.items() if ds},
              "sentry_coverage": coverage, "expectations": rows,
              "passed": sum(r["verdict"] == "PASS" for r in rows), "missed": sum(r["verdict"] == "MISS" for r in rows),
              "pending": sum(r["verdict"] == "PENDING" for r in rows)}
    (ROOT / "results" / "expected_vs_found.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"eval-freeze {frozen[:7]}  record runs: {report['record_runs'] or 'none yet'}")
    for r in rows:
        print(f"  {r['verdict']:7s} {r['id']:26s} {r['metric']} ({r['per']}) expected {r['expected']}, found {r['found']}")
    print(f"{report['passed']} passed, {report['missed']} missed, {report['pending']} pending")
    return 0 if record else 2


if __name__ == "__main__":
    sys.exit(main())
