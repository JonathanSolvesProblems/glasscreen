"""Send turn 7's last model call again, as Sentry kept it, and record what gpt-oss-120b answers.

    .venv/Scripts/python.exe tools/resend_last_call.py [--n 50]

Release v1's turn 7 ended on a 15th model call that returned 37 output tokens and no text or tool
call, and Sentry records no finish reason for it. Sentry did keep that call's request: the system
prompt, the 73 items of history and the tool list (span a8964a8eda08b768). This rebuilds the Chat
Completions request from them with the Agents SDK's own converter, sends it to the same model on
Nebius with release v1's settings (max_tokens 1200), and keeps every answer's finish reason, text,
tool calls and token counts in results/turn7_last_call.json. Sampling varies, so it sends the call
n times and reports how many came back empty.

It reads Sentry with the read-only token and spends a few cents on Nebius.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from agents.models.chatcmpl_converter import Converter  # noqa: E402

from eval.from_sentry import http_get  # noqa: E402
from glasscreen.config import nebius_client  # noqa: E402

TRACE, SPAN = "516501e9a58a4fe29c5f8fa8676787f4", "a8964a8eda08b768"
WINDOW = [("start", "2026-12-10T00:00:00"), ("end", "2026-12-11T00:00:00")]
FIELDS = ("gen_ai.request.model", "gen_ai.system_instructions", "gen_ai.request.messages", "gen_ai.request.available_tools")
OUT = ROOT / "results" / "turn7_last_call.json"


def from_sentry() -> dict:
    get = http_get(os.environ["SENTRY_ORG"])
    got = {}
    for f in FIELDS:   # one field a request: the messages alone are 21 KB
        rows = get([("dataset", "spans"), ("query", f"trace:{TRACE} id:{SPAN}"), *WINDOW, ("per_page", "1"),
                    ("field", "id"), ("field", f)]).get("data") or []
        if not rows or not rows[0].get(f):
            raise SystemExit(f"Sentry returned no {f} for span {SPAN}")
        got[f] = rows[0][f]
    return got


def items(messages: list[dict]) -> list[dict]:
    """Sentry keeps the SDK's input items grouped by role; give them back to the SDK as items."""
    out: list[dict] = []
    for m in messages:
        for c in m["content"]:
            if m["role"] == "user":
                out.append({"role": "user", "content": c["text"]})
            elif c.get("type") in ("function_call", "function_call_output"):
                out.append({k: v for k, v in c.items() if k != "provider_data"})
            else:   # the game master's own words in an earlier turn
                out.append({"type": "message", "role": "assistant", "status": "completed", "id": "__fake_id__",
                            "content": [{"type": "output_text", "text": c["text"], "annotations": []}]})
    return out


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    a = ap.parse_args()
    req = from_sentry()
    system = "".join(p["content"] for p in json.loads(req["gen_ai.system_instructions"]))
    history = items(json.loads(req["gen_ai.request.messages"]))
    tools = [{"type": "function", "function": {k: t[k] for k in ("name", "description", "parameters") if k in t}}
             for t in json.loads(req["gen_ai.request.available_tools"])]
    messages = [{"role": "system", "content": system}, *Converter.items_to_messages(history)]
    client = nebius_client()

    async def once(i: int) -> dict:
        r = await client.chat.completions.create(model=req["gen_ai.request.model"], messages=messages, tools=tools,
                                                 max_tokens=1200)
        ch, u = r.choices[0], r.usage
        msg = ch.message
        extra = msg.model_extra or {}
        return {"i": i, "finish_reason": ch.finish_reason, "text": msg.content or "",
                "tool_calls": [t.function.name for t in (msg.tool_calls or [])],
                "reasoning": extra.get("reasoning_content") or extra.get("reasoning") or "",
                "output_tokens": u.completion_tokens if u else None,
                "reasoning_tokens": getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", None) if u else None}

    answers = []
    for start in range(0, a.n, 5):   # five at a time
        answers += await asyncio.gather(*(once(i) for i in range(start, min(a.n, start + 5))))
    empty = [x for x in answers if not x["text"].strip() and not x["tool_calls"]]
    summary = {
        "span": SPAN, "trace": TRACE, "model": req["gen_ai.request.model"], "sent": len(answers),
        "history_items": len(history), "chat_messages": len(messages), "tools": [t["function"]["name"] for t in tools],
        "max_tokens": 1200,
        "empty": len(empty),
        "empty_finish_reasons": dict(Counter(x["finish_reason"] for x in empty)),
        "empty_output_tokens": sorted(x["output_tokens"] for x in empty if x["output_tokens"] is not None),
        "empty_with_reasoning": sum(1 for x in empty if x["reasoning"].strip()),
        "output_tokens_range": [min(x["output_tokens"] for x in answers), max(x["output_tokens"] for x in answers)],
        "reasoning_tokens_reported": sum(1 for x in answers if x["reasoning_tokens"]),
        "told": sum(1 for x in answers if x["text"].strip() and not x["tool_calls"]),
        "tool_call": sum(1 for x in answers if x["tool_calls"]),
        "tools_called": dict(Counter(n for x in answers for n in x["tool_calls"])),
        "answers": answers,
    }
    OUT.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print({k: v for k, v in summary.items() if k != "answers"})


if __name__ == "__main__":
    asyncio.run(main())
