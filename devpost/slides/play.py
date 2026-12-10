"""Play a short table on a running Glasscreen server, through its own page, and keep the game.

    py devpost/slides/play.py [BASE_URL]      # default the local server, http://127.0.0.1:8123/

The receipt slide is captured from this game, so every die on it has a span in Sentry when the
server runs with tracing on. The game is written to tmp/game_state_sentry.json (the page's own
sessionStorage copy), and each turn's trace id is printed so it can be opened in Sentry.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "tmp" / "game_state_sentry.json"
LINES = [
    "Wisp sneaks down the salt stair first, keeping to the shadows, to see what waits at the bottom.",
    "Wisp throws a dagger at the nearest goblin while Brannoc charges down the last steps with his axe.",
    "Brannoc keeps swinging at the wounded goblin; Wisp looks for the lens.",
]


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8123/"
    health = None
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        health = pg.request.get(base + "api/health").json()
        if health.get("tracing") != "sentry":
            raise SystemExit(f"the server is not tracing to Sentry: {health}")
        pg.goto(base)
        pg.wait_for_function("typeof sessionStorage !== 'undefined'")
        pg.evaluate("sessionStorage.clear()")
        pg.reload(); pg.wait_for_timeout(1500)
        for n, line in enumerate(LINES, 1):
            pg.fill("#say", line)
            pg.click("#go")
            pg.wait_for_function(
                f"(() => {{ const g = JSON.parse(sessionStorage.getItem('glasscreen.table') || 'null');"
                f" return g && g.turns && g.turns.length >= {n}; }})()", timeout=180_000)
            pg.wait_for_timeout(800)
        game = pg.evaluate("sessionStorage.getItem('glasscreen.table')")
        b.close()
    OUT.write_text(game, encoding="utf-8")
    g = json.loads(game)
    for t in g["turns"]:
        print(t["turn"], len(t["rolls"]), "rolls", t.get("trace_id"), "error" if t.get("error") else "")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
