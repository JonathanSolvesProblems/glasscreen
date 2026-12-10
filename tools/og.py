"""Render public/og.png, the 1200x630 share image, from the live page's own stylesheet and drawing.

The dice are a real recorded turn (turn 2 of the game in tools/og_turn.json), sorted into their
panes by the same public/screen.js the table uses. Needs the table running locally:

    uvicorn glasscreen.web:app --port 8123
    python tools/og.py [--base http://127.0.0.1:8123]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"


def page(base: str, turn: dict, table: dict) -> str:
    mark = (PUBLIC / "wordmark.svg").read_text(encoding="utf-8")
    return f"""<!DOCTYPE html><html lang="en" data-theme="night"><head><meta charset="utf-8">
<base href="{base}/"><link rel="stylesheet" href="{base}/glasscreen.css">
<style>
  html, body {{ width: 1200px; height: 630px; overflow: hidden; }}
  .og {{ position: relative; width: 1200px; height: 630px; }}
  .og .words {{ position: absolute; left: 64px; top: 52px; width: 1072px; }}
  .og .mark {{ width: 190px; }}
  .og h1 {{ font-size: 60px; margin: 34px 0 14px; max-width: none; }}
  .og .words p {{ color: var(--lamp-dim); font-size: 24px; line-height: 1.4; margin: 0; }}
  .og .screen {{ position: absolute; left: 0; right: 0; bottom: 0; padding: 0; }}
  .og .stage {{ width: 1200px; min-width: 0; }}
</style></head><body>
<div class="og">
  <div class="words"><div class="mark">{mark}</div>
    <h1>A game master who cannot hide a roll</h1>
    <p>Every die it rolls stands behind the glass with the Sentry span that recorded it.</p></div>
  <aside class="screen"><div class="stage" id="stage"><div class="art"></div><span class="flame"></span><ol class="panes" id="panes"></ol></div></aside>
</div>
<script type="module">
  import {{ sortRolls, renderPanes }} from "{base}/screen.js";
  const turn = {json.dumps(turn)}, table = {json.dumps(table)};
  const cs = [...table.party, ...table.foes];
  const {{ byPane, stray }} = sortRolls(turn.rolls, cs);
  renderPanes(document.getElementById("panes"), cs, byPane, stray, {{ refusedIds: new Set((turn.gate_blocks || []).map((b) => b.roll_id)) }});
  document.body.dataset.ready = "1";
</script></body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8123")
    a = ap.parse_args()
    rec = json.loads((ROOT / "tools" / "og_turn.json").read_text(encoding="utf-8"))
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 630})
        pg.goto(a.base + "/api/health")  # the table's own origin, so the module import is same-origin
        pg.set_content(page(a.base, rec["turn"], rec["table"]))
        pg.wait_for_selector("body[data-ready]")
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(PUBLIC / "og.png"))
        b.close()
    print(PUBLIC / "og.png")


if __name__ == "__main__":
    main()
