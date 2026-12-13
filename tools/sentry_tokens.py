"""Save Sentry's own token and cost totals for the record runs, by release, to devpost/sentry/tokens_by_release.json.

Every chat span of environment `eval` (which holds the two record runs and nothing else), summed by release:
input tokens, the part of them read from Nebius's prompt cache, output tokens, and the cost the hook wrote;
and the same split by agent (Game Master, Scribe, NPC Voice).
check_claims.py reads the file, so the post's token sentences are Sentry's figures.

    python tools/sentry_tokens.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from eval.from_sentry import http_get  # noqa: E402

FIELDS = ["release", "count()", "sum(tags[gen_ai.usage.input_tokens,number])",
          "sum(tags[gen_ai.usage.input_tokens.cached,number])", "sum(tags[gen_ai.usage.output_tokens,number])",
          "sum(tags[gen_ai.cost.total_tokens,number])"]
QUERY = "span.op:gen_ai.chat environment:eval"
# the two record runs were played on 10 December 2026; a fixed window keeps a later run asking the same question
WINDOW = [("start", "2026-12-10T00:00:00"), ("end", "2026-12-11T00:00:00")]


def main() -> None:
    get = http_get(os.environ["SENTRY_ORG"])
    body = get([("dataset", "spans"), ("query", QUERY), *WINDOW, ("per_page", "10")]
               + [("field", f) for f in FIELDS])
    by_agent = get([("dataset", "spans"), ("query", QUERY), *WINDOW, ("per_page", "20")]
                   + [("field", f) for f in ["gen_ai.agent.name", *FIELDS]])
    if len(body.get("data", [])) < 2 or not by_agent.get("data"):
        # Sentry keeps spans for a limited time: an empty answer means the spans aged out, not that the
        # runs read nothing, so the saved figures stay as they are
        raise SystemExit("Sentry returned no spans for the record runs; devpost/sentry/tokens_by_release.json is unchanged")
    out = {"read_from": "GET /organizations/{org}/events/ (dataset=spans)", "query": QUERY, "fields": FIELDS,
           "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "data": body.get("data", []),
           "by_agent": by_agent.get("data", [])}
    path = ROOT / "devpost" / "sentry" / "tokens_by_release.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for row in out["data"]:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
