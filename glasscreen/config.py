"""Settings, the Nebius client, and Nebius's published per-model prices."""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import httpx
from dotenv import load_dotenv
from openai import AsyncOpenAI

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

NEBIUS_BASE_URL = os.environ.get("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/")

# The five open-weight models every scenario runs on. One per family, all with tool calling.
EVAL_MODELS = [
    "openai/gpt-oss-120b",
    "Qwen/Qwen3-30B-A3B-Instruct-2507",
    "deepseek-ai/DeepSeek-V4.1-Flash-1017",
    "moonshotai/Kimi-K3",
    "zai-org/GLM-5.3-Flash",
]
DEFAULT_MODEL = os.environ.get("GLASSCREEN_MODEL", "openai/gpt-oss-120b")

PRICES_FILE = DATA / "nebius_prices.json"


def nebius_client() -> AsyncOpenAI:
    key = os.environ.get("NEBIUS_API_KEY")
    if not key:
        raise RuntimeError("NEBIUS_API_KEY is not set")
    # every model call is bounded: a hung call fails in a minute instead of holding a turn for ten
    return AsyncOpenAI(base_url=NEBIUS_BASE_URL, api_key=key, timeout=60.0, max_retries=1)


def refresh_prices() -> dict:
    """Read every model's price from Nebius's models API and save it with today's date.

    Prices are USD per token, as Nebius publishes them (the `pricing` block of
    GET /v1/models?verbose=true).
    """
    key = os.environ["NEBIUS_API_KEY"]
    r = httpx.get(f"{NEBIUS_BASE_URL}models", params={"verbose": "true"},
                  headers={"Authorization": f"Bearer {key}"}, timeout=30)
    r.raise_for_status()
    prices = {}
    for m in r.json()["data"]:
        p = m.get("pricing") or {}
        if "prompt" not in p:
            continue
        prices[m["id"]] = {
            "input": float(p["prompt"]),
            "cache_read": float(p.get("input_cache_read") or p["prompt"]),
            "output": float(p["completion"]),
        }
    payload = {"source": f"{NEBIUS_BASE_URL}models?verbose=true", "read_on": date.today().isoformat(),
               "unit": "USD per token", "models": prices}
    DATA.mkdir(exist_ok=True)
    PRICES_FILE.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return payload


def load_prices() -> dict:
    if not PRICES_FILE.exists():
        return refresh_prices()["models"]
    return json.loads(PRICES_FILE.read_text(encoding="utf-8"))["models"]
