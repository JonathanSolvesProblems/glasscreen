"""What Sentry charges for a Nebius call on its own, with the cost hook off. Saves results/sentry_own_prices.json.

telemetry.py writes Nebius's published prices on every chat span. This checks what Sentry would show without
it: one call per model, GLASSCREEN_COST_HOOK=off, in an environment of its own, then the cost Sentry put on
each span read back through its API and set beside the cost at Nebius's prices (data/nebius_prices.json).
check_claims.py reads the file, so the post's sentence about it is this measurement.

    python tools/sentry_own_prices.py play pricecheck                       # the five models the game runs on
    python tools/sentry_own_prices.py play pricecheck2 reflection/beam ...  # any other Nebius models
    python tools/sentry_own_prices.py read pricecheck pricecheck2           # about 10 minutes later (Sentry's search lags)

Measured 13 December 2026 with sentry-sdk 3.0.2: 10 models, environments pricecheck and pricecheck2.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GLASSCREEN_COST_HOOK"] = "off"

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
OUT = ROOT / "results" / "sentry_own_prices.json"


async def play(env: str, models: list[str]) -> None:
    import sentry_sdk
    from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
    from sentry_sdk.traces import new_trace

    from glasscreen.config import EVAL_MODELS, nebius_client
    from glasscreen.telemetry import init_sentry

    set_tracing_disabled(True)
    if init_sentry("pricecheck", environment=env) != "sentry":
        raise SystemExit("SENTRY_DSN is not set")
    for model in models or EVAL_MODELS:
        new_trace()
        agent = Agent(name="Price Check", instructions="Answer in one word.",
                      model=OpenAIChatCompletionsModel(model=model, openai_client=nebius_client()))
        with sentry_sdk.traces.start_span(name=f"price check {model}",
                                          attributes={"sentry.op": "game.turn", "game.model": model}) as span:
            r = await Runner.run(agent, "Say yes.", max_turns=2)
            print(model, span.trace_id, str(r.final_output)[:20])
    sentry_sdk.flush(10)


def read(envs: list[str]) -> None:
    from eval.from_sentry import http_get
    from glasscreen.config import EVAL_MODELS

    get = http_get(os.environ["SENTRY_ORG"])
    prices = json.loads((ROOT / "data" / "nebius_prices.json").read_text(encoding="utf-8"))
    n = "tags[{},number]".format
    fields = ["gen_ai.request.model", "trace", "glasscreen.price_source", n("gen_ai.usage.input_tokens"),
              n("gen_ai.usage.input_tokens.cached"), n("gen_ai.usage.output_tokens"), n("gen_ai.cost.total_tokens")]
    rows = []
    for env in envs:
        body = get([("dataset", "spans"), ("query", f"span.op:gen_ai.chat environment:{env}"), ("statsPeriod", "30d"),
                    ("per_page", "50")] + [("field", f) for f in fields])
        for s in body.get("data", []):
            model = s["gen_ai.request.model"]
            p = prices["models"][model]
            inp, out = int(s[n("gen_ai.usage.input_tokens")]), int(s[n("gen_ai.usage.output_tokens")])
            cached = int(s.get(n("gen_ai.usage.input_tokens.cached")) or 0)
            nebius = (inp - cached) * p["input"] + cached * p["cache_read"] + out * p["output"]
            sentry = s.get(n("gen_ai.cost.total_tokens"))
            rows.append({"environment": env, "model": model, "eval_model": model in EVAL_MODELS, "trace": s["trace"],
                         "hook": s.get("glasscreen.price_source"), "input_tokens": inp, "cached_input_tokens": cached,
                         "output_tokens": out, "sentry_cost": sentry, "nebius_cost": round(nebius, 10),
                         "sentry_over_nebius": round(sentry / nebius, 4) if sentry and nebius else None})
    if not rows:
        raise SystemExit("Sentry returned no spans; results/sentry_own_prices.json is unchanged")
    empty = [e for e in envs if not any(r["environment"] == e for r in rows)]
    if empty:   # search lags ingestion by about ten minutes: a partial read is not the measurement
        raise SystemExit(f"no spans yet in {empty}; results/sentry_own_prices.json is unchanged")
    repeated = sorted({r["model"] for r in rows if sum(1 for x in rows if x["model"] == r["model"]) > 1})
    if repeated:   # one call per model, so a second span means a second play in the same environment
        raise SystemExit(f"more than one span for {repeated}: play into a fresh environment")
    if any(r["hook"] for r in rows):
        raise SystemExit("a span carries glasscreen.price_source: the hook was on, so this is not Sentry's own price")
    out = {"read_from": "GET /organizations/{org}/events/ (dataset=spans)", "environments": envs,
           "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "nebius_prices_read_on": prices["read_on"],
           "priced_by_sentry": sum(1 for r in rows if r["sentry_cost"]), "models": len(rows), "spans": rows}
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for r in rows:
        print(f'{r["model"]:42s} sentry ${r["sentry_cost"]:.8f}  nebius ${r["nebius_cost"]:.8f}  x{r["sentry_over_nebius"]}')


if __name__ == "__main__":
    if sys.argv[1] == "play":
        asyncio.run(play(sys.argv[2], sys.argv[3:]))
    else:
        read(sys.argv[2:])
