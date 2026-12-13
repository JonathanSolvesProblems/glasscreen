"""Ask Sentry how many of the record runs' chat spans carry a finish reason, and save its answer.

    .venv/Scripts/python.exe tools/finish_reasons.py

Writes devpost/sentry/finish_reasons.json. It reads the same fixed window as the grade (10 December
2026, UTC) and environment eval, so the answer does not move, and refuses to write when Sentry
returns nothing.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from eval.from_sentry import http_get  # noqa: E402

WINDOW = [("start", "2026-12-10T00:00:00"), ("end", "2026-12-11T00:00:00")]
QUERIES = {
    "chat_spans": "span.op:gen_ai.chat environment:eval",
    "with_finish_reasons": "span.op:gen_ai.chat environment:eval has:gen_ai.response.finish_reasons",
}


def main() -> None:
    get = http_get(os.environ["SENTRY_ORG"])
    out = {"window": dict(WINDOW), "queries": QUERIES}
    for key, q in QUERIES.items():
        data = get([("dataset", "spans"), ("query", q), *WINDOW, ("per_page", "1"), ("field", "count()")]).get("data")
        if not data:
            raise SystemExit(f"Sentry returned nothing for {q!r}; not writing")
        out[key] = int(data[0]["count()"])
    if not out["chat_spans"]:
        raise SystemExit("no chat spans in the window; not writing")
    (ROOT / "devpost" / "sentry" / "finish_reasons.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
