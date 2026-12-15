"""Render the gallery slides to PNG, check each for overflow, and write the captions README.

    py devpost/slides/build.py                         # render from the captures already on disk
    py devpost/slides/build.py --capture [BASE_URL]    # take fresh captures first (default the local server)
    py devpost/slides/build.py --capture-live          # the receipt slide's capture, from the live site
    py devpost/slides/build.py --only refusal          # one slide

Slides are 1500x1000 at device scale 1, in the brand's night palette. The captures are taken
at device scale 2 so they stay sharp when placed. The DEV cover (1000x420) is built from the
cover slide's parts. Stale PNGs are cleared before a full build.
"""
from __future__ import annotations

import importlib

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import slides as S  # noqa: E402

OUT = HERE / "out"
CAPS = HERE / "captures"
RENDER = HERE / ".render"
W, H = 1500, 1000
GAME_STATE = ROOT / "tmp" / "game_state_sentry.json"   # a table played on the local build, traced to Sentry (play.py)

FONTS = (ROOT / "public" / "fonts").as_uri()
WORDMARK = re.search(r'<svg class="wordmark".*?</svg>', (ROOT / "public" / "index.html").read_text(encoding="utf-8"), re.S).group(0)

CSS = f"""
@font-face {{ font-family: "Newsreader"; src: url("{FONTS}/newsreader-roman.woff2") format("woff2"); font-weight: 200 800; font-style: normal; }}
@font-face {{ font-family: "Newsreader"; src: url("{FONTS}/newsreader-italic.woff2") format("woff2"); font-weight: 200 800; font-style: italic; }}
@font-face {{ font-family: "Fragment Mono"; src: url("{FONTS}/fragment-mono.woff2") format("woff2"); font-weight: 400; }}
:root {{
  --night: #061d21; --night-deep: #021216; --lamp: #f5eede; --lamp-dim: #bdb7a9; --lamp-low: #8da3a6;
  --iron: #24363a; --sector: #ee5955; --line: #a9b3ad; --flame: #f5c578;
  --serif: "Newsreader", Georgia, serif; --mono: "Fragment Mono", Consolas, monospace;
}}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: var(--night); color: var(--lamp); }}
body {{ font-family: var(--serif); font-weight: 370; font-optical-sizing: auto; -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility; }}
.slide {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; padding: 52px 72px 56px; display: flex; flex-direction: column; }}
.salt {{ position: absolute; inset: 0; width: 100%; height: 100%; opacity: .05; mix-blend-mode: overlay; pointer-events: none; }}
.top {{ position: relative; z-index: 1; display: flex; justify-content: space-between; align-items: center; height: 40px; flex: none; }}
.top .wordmark {{ height: 30px; width: auto; color: var(--lamp); }}
.badge {{ font-size: 19px; color: var(--lamp-dim); }}
.addr {{ position: absolute; right: 72px; bottom: 34px; font-size: 18px; color: var(--lamp-low); z-index: 1; }}
.body {{ position: relative; z-index: 1; flex: 1; min-height: 0; display: flex; flex-direction: column; padding-top: 44px; }}
.id {{ font-family: var(--mono); font-size: .86em; font-weight: 400; letter-spacing: 0; }}
.num {{ font-variant-numeric: lining-nums tabular-nums; }}
.red-t {{ color: var(--sector); }}
h1 {{ font-weight: 500; font-variation-settings: "opsz" 72; letter-spacing: -.014em; line-height: 1.06; font-size: 60px; margin: 0; text-wrap: balance; max-width: 26em; }}
.kicker {{ font-size: 27px; line-height: 1.3; color: var(--lamp-dim); margin: 18px 0 0; max-width: 46em; text-wrap: balance; }}
.quote {{ margin: 0; font-style: italic; font-weight: 400; color: var(--lamp); text-wrap: pretty; }}
.attrib {{ margin: 12px 0 0; font-size: 21px; color: var(--lamp-low); }}

/* cover */
.cover {{ flex: 1; display: flex; flex-direction: column; }}
.cover .hero-line {{ font-size: 96px; line-height: 1; max-width: none; letter-spacing: -.02em; }}
.cover .kicker {{ font-size: 35px; margin-top: 16px; color: var(--lamp); max-width: 34em; line-height: 1.25; }}
.slide:has(.cover) .addr {{ bottom: 24px; }}
.cover .cap-screen {{ margin-bottom: 20px; }}
.cap {{ display: block; }}
.cap-screen {{ width: calc(100% + 144px); margin: auto -72px -26px; }}

/* small multiples of bars */
.multiples {{ display: grid; grid-template-columns: 1fr 1fr; gap: 80px; margin-top: 62px; }}
.panel {{ margin: 0; }}
.panel figcaption {{ font-size: 27px; color: var(--lamp); margin-bottom: 14px; font-weight: 450; }}
.rel {{ font-size: 22px; color: var(--lamp-dim); margin: 18px 0 8px; display: flex; gap: 10px; align-items: baseline; }}
.rel .sum {{ color: var(--lamp); font-size: 34px; font-weight: 500; }}
.rel.v2 {{ margin-top: 26px; }}
.v2line {{ margin: 34px 0 0; font-size: 26px; color: var(--lamp-dim); padding-top: 22px; }}
.v2line b {{ color: var(--lamp); font-size: 34px; font-weight: 500; margin-left: 4px; }}
.brow {{ display: grid; grid-template-columns: 220px 1fr; align-items: center; height: 50px; margin-bottom: 6px; }}
.bname {{ font-size: 21px; color: var(--lamp-dim); }}
.btrack {{ position: relative; display: flex; align-items: center; gap: 10px; height: 100%; border-left: 1px solid var(--lamp-low); }}
.bar {{ display: block; height: 26px; background: var(--lamp-dim); border-radius: 0 4px 4px 0; }}
.bar.red {{ background: var(--sector); }}
.zero {{ display: block; width: 0; }}
.bval {{ font-size: 21px; font-weight: 450; color: var(--lamp); }}

/* paired v1 and v2 bars */
.prow {{ display: grid; grid-template-columns: 200px 1fr; align-items: center; margin-bottom: 12px; }}
.pair {{ display: flex; flex-direction: column; gap: 3px; border-left: 1px solid var(--lamp-low); }}
.ptrack {{ position: relative; display: flex; align-items: center; gap: 8px; height: 24px; }}
.prel {{ width: 36px; padding-left: 8px; font-size: 20px; color: var(--lamp-low); flex: none; }}
.ptrack .bar {{ height: 18px; }}
.ptrack {{ height: 26px; }}
.ptrack .bval {{ font-size: 19px; }}
.why {{ margin: auto 0 40px; font-size: 24px; color: var(--lamp-dim); max-width: 50em; }}

/* refusal */
.refusal {{ flex: 1; display: grid; grid-template-columns: 1.05fr 1fr; gap: 84px; align-content: center; padding-bottom: 30px; }}
.refusal .who {{ margin: 0 0 10px; font-size: 25px; color: var(--lamp-dim); }}
.refusal .code {{ margin: 0 0 34px; white-space: nowrap; font-family: var(--mono); font-size: 22px; color: var(--lamp); }}
.refusal .code .id {{ font-size: 1em; }}
.refusal .quote {{ font-size: 33px; line-height: 1.3; border-left: 2px solid var(--lamp-low); padding-left: 28px; }}
.refusal .attrib {{ padding-left: 30px; }}
.hp {{ padding-top: 6px; }}
.hp-name {{ font-size: 28px; margin: 0 0 34px; }}
.hp-row {{ margin-bottom: 44px; }}
.hp-label {{ font-size: 25px; color: var(--lamp-dim); margin: 0 0 12px; }}
.hp-label b {{ font-size: 30px; font-weight: 500; color: var(--lamp); }}
.hp-label b.red-t {{ color: var(--sector); }}
.hp-note {{ font-size: 23px; color: var(--lamp-low); margin: 12px 0 0; }}
.tally {{ display: inline-flex; gap: 22px; vertical-align: middle; height: 84px; align-items: stretch; }}
.tally.over {{ margin-left: 18px; padding-left: 18px; border-left: 2px dotted var(--sector); }}
.five {{ display: inline-flex; gap: 9px; }}
.tk {{ display: block; width: 6px; background: var(--lamp); border-radius: 2px; transform: skewX(-8deg); }}
.tk.gone {{ background: var(--iron); }}
.tk.lost {{ background: var(--lamp-low); opacity: .55; }}
.tk.lost.red {{ background: var(--sector); opacity: 1; }}
.tk.beyond {{ opacity: .5; }}

/* versus figures */
.versus {{ display: grid; grid-template-columns: 1fr 1fr; gap: 72px; margin-top: 56px; }}
.fig {{ display: flex; flex-direction: column; gap: 6px; }}
.fig .big {{ font-size: 320px; line-height: .86; font-weight: 500; font-variation-settings: "opsz" 72; letter-spacing: -.02em; }}
.fig span {{ font-size: 27px; color: var(--lamp-dim); max-width: 22em; }}
.versus.small .big {{ font-size: 170px; }}
.pergame {{ margin-top: 48px; border-collapse: collapse; font-size: 29px; }}
.pergame th, .pergame td {{ text-align: left; padding: 11px 48px 11px 0; font-weight: 400; }}
.pergame thead th {{ font-size: 21px; color: var(--lamp-low); padding-bottom: 12px; }}
.pergame tbody th {{ color: var(--lamp-dim); }}
.pergame td.num {{ font-size: 34px; text-align: right; padding-right: 110px; font-weight: 500; }}
.pergame td.where {{ font-size: 21px; color: var(--lamp-low); }}
.pergame tfoot th {{ padding-top: 16px; color: var(--lamp); }}
.pergame tfoot td.num {{ padding-top: 16px; font-size: 44px; }}
.story {{ margin-top: auto; margin-bottom: 44px; display: grid; grid-template-columns: 1fr 1fr; gap: 72px; }}
.story p {{ margin: 0; font-size: 23px; line-height: 1.45; color: var(--lamp-dim); text-wrap: pretty; }}
.story b {{ color: var(--lamp); font-weight: 500; }}

/* undealt */
.undealt {{ flex: 1; display: grid; grid-template-columns: 1.25fr 1fr; grid-template-rows: 1fr auto; column-gap: 80px; margin-top: 56px; }}
.said {{ grid-column: 1; }}
.big-q {{ font-size: 98px; line-height: 1.04; letter-spacing: -.01em; }}
.ledger {{ grid-column: 2; align-self: start; margin-top: 14px; padding-left: 28px; border-left: 2px solid var(--lamp-low); }}
.lrow.small {{ font-size: 25px; color: var(--lamp-low); }}
.ledger .lh {{ margin: 0 0 10px; font-size: 21px; color: var(--lamp-low); }}
.lrow {{ margin: 0 0 8px; font-size: 31px; color: var(--lamp-dim); }}
.lrow b {{ color: var(--lamp); font-weight: 500; }}
.lrow b.red-t {{ color: var(--sector); }}
.now {{ grid-column: 1 / -1; margin: 0 0 44px; font-size: 24px; color: var(--lamp-dim); max-width: 44em; }}

/* why a turn went silent: the facts, then the Sentry capture at its own size */
.whygrid {{ flex: 1; display: grid; grid-template-columns: minmax(0, 1fr) 742px; column-gap: 40px; margin-top: -8px; align-items: start; }}
.whyh {{ font-size: 52px; margin: 0 0 34px; }}
.whytext .lrow {{ margin: 0 0 22px; font-size: 28px; }}
.whytext .now {{ margin: 26px 0 0; font-size: 22px; }}
.cap-why {{ width: 742px; border-radius: 6px; }}

/* receipt capture */
.cap-play {{ width: calc(100% + 68px); margin: 30px 0 0 -68px; }}
.readback {{ margin: auto 0 46px; }}
.rbh {{ margin: 0 0 10px; font-size: 22px; color: var(--lamp-dim); }}
.rb {{ display: grid; grid-template-columns: 330px 1fr; margin: 0 0 4px; font-size: 21px; }}
.rb .k .id {{ color: var(--lamp-low); }}
.rb .v .id {{ color: var(--lamp); }}

/* flow */
.flow {{ list-style: none; margin: 48px 0 0; padding: 0; counter-reset: step; }}
.flow li {{ display: grid; grid-template-columns: 50px 380px 260px 1fr; align-items: baseline; padding: 15px 0; counter-increment: step; position: relative; }}
.flow li::before {{ content: counter(step); font-size: 26px; color: var(--lamp-low); font-variant-numeric: lining-nums; }}
.flow li + li::after {{ content: ""; position: absolute; left: 6px; top: -10px; height: 20px; width: 1px; background: var(--lamp-low); }}
.flow .step {{ font-size: 32px; font-weight: 450; }}
.flow .op {{ font-size: 25px; color: var(--lamp); }}
.flow .what {{ font-size: 23px; color: var(--lamp-dim); }}
.tallyline {{ margin: auto 0 44px; font-size: 25px; color: var(--lamp-dim); }}
.tallyline b {{ color: var(--lamp); font-weight: 500; }}

/* waterfall */
.waterfall {{ margin-top: 22px; display: flex; flex-direction: column; }}
.wrow {{ display: grid; grid-template-columns: 600px 1fr; align-items: center; height: 26px; }}
.wrow.axis {{ height: 24px; }}
.wlab {{ font-size: 20.5px; color: var(--lamp-dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.wlab .id {{ color: var(--lamp); font-size: 18px; }}
.wrow.d1 .wlab {{ padding-left: 20px; }} .wrow.d2 .wlab {{ padding-left: 40px; }}
.wrow.refused .wlab .ww {{ color: var(--sector); }}
.wtrack {{ position: relative; height: 100%; border-left: 1px solid var(--iron); }}
.tick {{ position: absolute; top: 0; transform: translateX(-50%); font-size: 17px; color: var(--lamp-low); }}
.tick:first-child {{ transform: none; padding-left: 6px; }}
.wbar {{ position: absolute; top: 5px; bottom: 5px; border-radius: 2px; min-width: 5px; }}
.wbar.frame {{ background: var(--lamp-low); opacity: .4; }}
.wbar.chat {{ background: var(--lamp-low); }}
.wbar.tool {{ background: var(--lamp); min-width: 6px; }}
.wbar.refused {{ background: var(--sector); }}
.waterfall.dense .wrow {{ height: 18.5px; }}
.tick {{ white-space: nowrap; }}
.tick:last-child {{ transform: translateX(-100%); }}
.waterfall.dense .wrow.axis {{ height: 22px; }}
.waterfall.dense .wlab {{ font-size: 16.5px; }}
.waterfall.dense .wlab .id {{ font-size: 14.5px; }}
.waterfall.dense .wbar {{ top: 3px; bottom: 3px; }}
.callout {{ position: absolute; bottom: 2px; width: 46%; font-size: 19px; line-height: 1.35; color: var(--lamp-dim); white-space: normal; }}

/* one row per model call */
.calls {{ margin-top: 26px; display: flex; flex-direction: column; }}
.crow {{ display: grid; grid-template-columns: 720px 1fr; align-items: center; height: 33px; }}
.crow.axis {{ height: 26px; }}
.calls.dense .crow {{ height: 30.5px; }} .calls.dense .crow.axis {{ height: 24px; }}
.clab {{ font-size: 23.5px; color: var(--lamp-dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.clab .id {{ color: var(--lamp); font-size: 20.5px; }}
.clab .cn {{ display: inline-block; width: 38px; color: var(--lamp-low); }}
.clab .end {{ color: var(--lamp); }}
.ctrack {{ position: relative; height: 100%; border-left: 1px solid var(--iron); }}
.cbar {{ position: absolute; top: 8px; bottom: 8px; border-radius: 2px; }}
.cbar.chat {{ background: var(--lamp-low); opacity: .55; min-width: 4px; }}
.cbar.tool {{ width: 9px; top: 4px; bottom: 4px; background: var(--lamp); }}
.cbar.tool.ghost {{ background: var(--sector); }}
.cend {{ position: absolute; top: 50%; transform: translateY(-50%); font-size: 19px; color: var(--lamp); white-space: nowrap; }}

/* scorecard */
.score {{ margin-top: 40px; border-collapse: collapse; font-size: 25px; width: 100%; }}
.score th, .score td {{ text-align: left; padding: 9px 28px 9px 0; font-weight: 400; border-bottom: 1px solid var(--iron); }}
.score thead th {{ font-size: 20px; color: var(--lamp-low); border-bottom: 1px solid var(--lamp-low); }}
.score tbody th {{ color: var(--lamp-dim); }}
.score td.num {{ font-size: 28px; text-align: right; font-weight: 500; width: 130px; }}
.score td.verdict {{ font-size: 23px; color: var(--lamp-dim); width: 110px; padding-right: 0; }}
.score tr.miss th {{ color: var(--lamp); }}
.score thead th.num {{ text-align: right; }}
.score tr.group th {{ font-size: 21px; color: var(--lamp); font-weight: 500; padding-top: 22px; border-bottom: 1px solid var(--lamp-low); }}
.score {{ margin-top: 28px; font-size: 24px; }}
.score th, .score td {{ padding-top: 5px; padding-bottom: 5px; }}
.score tr.group th {{ padding-top: 12px; }}

/* sponsor off */
.pergame.off {{ width: 100%; font-size: 29px; margin-top: 56px; }}
.pergame.off tbody th, .pergame.off tbody td {{ padding-top: 20px; padding-bottom: 20px; }}
.pergame.off td.num {{ text-align: left; padding-right: 40px; font-size: 60px; line-height: 1; }}
.pergame.off th:nth-child(2), .pergame.off td:nth-child(2) {{ width: 330px; }}
.pergame.off th:nth-child(3), .pergame.off td:nth-child(3) {{ width: 380px; }}
.pergame.off td.txt {{ font-size: 25px; color: var(--lamp-dim); padding-right: 40px; }}
.pergame.off tbody th {{ max-width: 520px; padding-right: 40px; }}
.pergame.off tbody tr {{ border-bottom: 1px solid var(--iron); }}
.callout i {{ color: var(--lamp); }}

/* honesty */
.claims {{ list-style: none; margin: 40px 0 0; padding: 0; }}
.claims li {{ display: grid; grid-template-columns: 150px 560px 1fr; align-items: baseline; padding: 9px 0; }}
.claims b {{ font-size: 40px; font-weight: 500; }}
.claims .lbl {{ font-size: 25px; color: var(--lamp); }}
.claims .from {{ font-size: 21px; color: var(--lamp-low); }}
.retired {{ margin: auto 0 44px; font-size: 24px; color: var(--lamp-dim); max-width: 48em; }}
.hero-fig {{ display: flex; align-items: baseline; gap: 36px; margin-top: 56px; }}
.hero-fig .big {{ font-size: 220px; line-height: .86; font-weight: 500; font-variation-settings: "opsz" 72; letter-spacing: -.02em; }}
.hero-fig span {{ font-size: 30px; color: var(--lamp-dim); max-width: 18em; }}

/* DEV cover, 1000x420 */
.devcover {{ width: 1000px; height: 420px; padding: 30px 44px 0; }}
.devcover .top {{ height: 28px; }}
.devcover .top .wordmark {{ height: 24px; }}
.devcover .body {{ padding-top: 18px; }}
.devcover h1 {{ font-size: 43px; white-space: nowrap; max-width: none; }}
.devcover .cap-screen {{ position: absolute; left: -44px; bottom: -14px; width: 1000px; margin: 0; }}
.devcover .kicker {{ font-size: 21px; margin-top: 8px; }}
"""

SALT = ('<svg class="salt" aria-hidden="true"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".9" '
        'numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .55 0"/>'
        '</filter><rect width="100%" height="100%" filter="url(#g)"/></svg>')


def page(inner: str, badge: str, cls: str = "slide", addr: bool = True) -> str:
    inner = re.sub(r"\{cap:([a-z_]+)\}", lambda m: (CAPS / f"{m.group(1)}.png").as_uri(), inner)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
            f'<div class="{cls}">{SALT}<div class="top">{WORDMARK}<span class="badge">{badge}</span></div>'
            f'<div class="body">{inner}</div>' + (f'<span class="addr">{S.SITE}</span>' if addr else "") + '</div></body></html>')


def capture(base: str) -> None:
    CAPS.mkdir(exist_ok=True)
    state = GAME_STATE.read_text(encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1040, "height": 900}, device_scale_factor=2)   # narrower: the receipt reads larger
        ctx.add_init_script("localStorage.setItem('glasscreen.theme','night');")
        pg = ctx.new_page()
        pg.goto(base + "replay.html"); pg.wait_for_timeout(1800)
        st = pg.locator(".stage").bounding_box()
        pg.screenshot(path=str(CAPS / "replay_screen.png"),
                      clip={"x": st["x"] + 60, "y": st["y"], "width": st["width"] - 120, "height": st["height"] + 2})
        ctx.close()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2)   # wide: the record stands on the room's two edges
        ctx.add_init_script("localStorage.setItem('glasscreen.theme','night');"
                            f"sessionStorage.setItem('glasscreen.table', {json.dumps(state)});")
        pg = ctx.new_page()
        pg.goto(base); pg.wait_for_timeout(1800)
        die = pg.locator(".pane .die").first
        die.click(); pg.wait_for_timeout(500); pg.evaluate("window.scrollTo(0,0)")
        st = pg.locator(".stage").bounding_box()
        rc = pg.locator(".receipt").bounding_box()
        x0 = min(st["x"], rc["x"]) - 12
        pg.screenshot(path=str(CAPS / "play_receipt.png"),   # the whole table, the receipt under it on both edges
                      clip={"x": x0, "y": st["y"] - 6, "width": max(st["x"] + st["width"], rc["x"] + rc["width"]) + 12 - x0,
                            "height": rc["y"] + rc["height"] - st["y"] + 24})
        b.close()


LIVE_ROLL = "r25"   # Brannoc's attack on Grisk, the last die of turn 7 before the empty reply


def capture_live() -> None:
    """The receipt slide's capture, from the live site: release v1's silent turn 7 on the replay page, its
    last die before the empty reply (never told to the player), and the span the page read back from Sentry."""
    CAPS.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1100, "height": 900}, device_scale_factor=2)   # the narrowest width that keeps the two columns: the record reads larger
        ctx.add_init_script("localStorage.setItem('glasscreen.theme','night');")
        pg = ctx.new_page()
        pg.goto(f"https://{S.SITE}/replay.html#turn-7"); pg.wait_for_timeout(2500)
        pg.locator(f'.die[data-roll="{LIVE_ROLL}"]').click(); pg.wait_for_timeout(500)
        pg.get_by_role("button", name="Read it back from Sentry").click()
        for _ in range(120):   # the live page's CSP refuses wait_for_function's string eval, so poll the text
            if "Sentry returned" in pg.locator(".readback-out").inner_text():
                break
            pg.wait_for_timeout(500)
        pg.wait_for_timeout(600); pg.evaluate("window.scrollTo(0,0)")
        said = pg.locator(".readback-out").inner_text()
        if "Sentry returned" not in said:   # the caption promises a read-back; never save a capture without one
            raise SystemExit(f"Sentry did not answer the read-back within a minute: {said[:200]!r}")
        st = pg.locator(".stage").bounding_box()
        rc = pg.locator(".receipt").bounding_box()
        x0 = min(st["x"], rc["x"]) - 12
        pg.screenshot(path=str(CAPS / "live_receipt.png"),
                      clip={"x": x0, "y": st["y"] - 6, "width": max(st["x"] + st["width"], rc["x"] + rc["width"]) + 12 - x0,
                            "height": rc["y"] + rc["height"] - st["y"] + 24})
        m = re.search(r"Sentry returned this at (.+? on \d+ \w+ \d{4})", said)
        (CAPS / "live_receipt.json").write_text(json.dumps(
            {"url": pg.url, "roll": LIVE_ROLL, "sentry_said": said, "returned_at": m.group(1) if m else None}, indent=1) + "\n",
            encoding="utf-8")
        b.close()


def receipt_for_post() -> None:
    """The post's picture of a die read back from Sentry: the live receipt capture (2x), cut into two pieces set side by
    side, never scaled: the left of the table with the open die, its leader and its record, then Sentry's record of it
    at the height it stands on the page. The far panes and the empty middle are left out, so it reads at DEV's 800 px."""
    from PIL import Image
    im = Image.open(CAPS / "live_receipt.png").convert("RGB")
    if im.size != (2054, 1054):
        raise SystemExit(f"live_receipt.png is {im.size}; the boxes here are for 2054x1054")
    left, right = im.crop((0, 0, 860, 720)), im.crop((1200, 510, 2054, 1010))
    gap = 40
    out = Image.new("RGB", (left.width + gap + right.width, max(left.height, 510 + right.height)), im.getpixel((4, 4)))
    out.paste(left, (0, 0)); out.paste(right, (left.width + gap, 510))
    out.save(CAPS / "live_receipt_post.png", optimize=True)
    print(f"live_receipt_post.png: {out.width}x{out.height}")


def capture_told(base: str | None = None) -> None:
    """The post's picture of the fix working, from the live site: release v2's turn 21 on the replay (#told),
    the headline and the table with its dice, then the player's line and the scribe's telling under it.
    Two pieces of the one page, each cut whole and never scaled, stacked like the Sentry captures."""
    from PIL import Image
    CAPS.mkdir(exist_ok=True)
    url = (base or f"https://{S.SITE}/").rstrip("/") + "/replay.html#told"
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1100, "height": 1000}, device_scale_factor=1)   # 1:1, so the page's own type size reaches DEV's column
        ctx.add_init_script("localStorage.setItem('glasscreen.theme','night');")
        pg = ctx.new_page()
        pg.goto(url); pg.wait_for_timeout(2500)
        if "scribe told every one" not in pg.locator("#headline").inner_text():
            raise SystemExit(f"{url} did not open the told turn: {pg.locator('#headline').inner_text()!r}")
        h = pg.locator("#headline").bounding_box()
        st = pg.locator(".stage").bounding_box()
        tn = pg.locator("#turns .tn").bounding_box()
        you = pg.locator("#turns .you").bounding_box()
        told = pg.locator("#turns .told").bounding_box()
        full = CAPS / ".told_full.png"
        pg.screenshot(path=str(full), full_page=True)
        b.close()
    im = Image.open(full).convert("RGB")
    bg = im.getpixel((5, 5))
    x0 = max(0, int(min(st["x"], tn["x"])) - 16)   # one left edge for both pieces, the turn number inside it
    top = im.crop((x0, int(h["y"]) - 12, int(st["x"] + st["width"]) + 12, int(st["y"] + st["height"]) + 6))
    low = im.crop((x0, int(you["y"]) - 6, int(max(you["x"] + you["width"], told["x"] + told["width"])) + 12,
                   int(told["y"] + told["height"]) + 12))
    gap = 18
    out = Image.new("RGB", (max(top.width, low.width), top.height + gap + low.height), bg)
    out.paste(top, (0, 0)); out.paste(low, (0, top.height + gap))
    out.save(CAPS / "live_told.png", optimize=True)
    full.unlink()
    print(f"live_told.png: {out.width}x{out.height} from {url}")


CHECK = """() => {
  const s = document.querySelector('.slide') || document.querySelector('.devcover');
  const box = s.getBoundingClientRect(); const bad = [];
  for (const el of s.querySelectorAll('.body *')) {
    if (el.closest('.cap')) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    if (el.classList.contains('cap-screen') || el.classList.contains('cap-play')) continue;
    if (r.bottom > box.bottom - 30 || r.right > box.right - 40)
      bad.push(`${el.tagName}.${el.className} bottom ${Math.round(r.bottom - box.bottom)} right ${Math.round(r.right - box.right)}`);
  }
  const body = s.querySelector('.body');
  const bleed = body.querySelector('.cap-screen, .cap-play') ? 56 : 0;  // a capture may run off the bottom edge
  if (body.scrollHeight > body.clientHeight + bleed + 1) bad.push(`body scroll ${body.scrollHeight - body.clientHeight - bleed}px`);
  return bad;
}"""


def render(only: str | None = None) -> int:
    OUT.mkdir(exist_ok=True); RENDER.mkdir(exist_ok=True)
    if not only:
        for old in OUT.glob("*.png"):
            old.unlink()
    problems = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for i, sl in enumerate(S.SLIDES, start=1):
            if only and sl["id"] != only:
                continue
            f = RENDER / f"{i:02d}-{sl['id']}.html"
            f.write_text(page(sl["html"], sl["badge"], addr=True), encoding="utf-8")
            pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(250)
            bad = pg.evaluate(CHECK)
            if bad:
                problems += 1
                print(f"OVERFLOW {i:02d}-{sl['id']}: " + "; ".join(bad[:4]))
            pg.screenshot(path=str(OUT / f"{i:02d}-{sl['id']}.png"))
        if not only or only == "devcover":
            pg.set_viewport_size({"width": 1000, "height": 420})
            inner = (f'<h1>{S.COVER_LINE}</h1>'
                     f'<p class="kicker">An AI game master whose every roll is a span in Sentry</p>'
                     f'<img class="cap cap-screen" src="{{cap:replay_screen}}" alt="">')
            f = RENDER / "dev-cover.html"
            f.write_text(page(inner, "", cls="slide devcover", addr=False), encoding="utf-8")
            pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(250)
            # the cover's headline is one unwrapped line: it must end inside the image (it was cut at "told th")
            over = pg.evaluate("(() => { const h = document.querySelector('.devcover h1'); return h.scrollWidth - h.clientWidth"
                               " + Math.max(0, h.getBoundingClientRect().right - (1000 - 30)); })()")
            if over > 0:
                problems += 1
                print(f"OVERFLOW dev-cover: headline runs {over}px past the edge")
            pg.screenshot(path=str(OUT / "dev-cover.png"))
        b.close()
    lines = ["# Gallery slides", "",
             "Built by `py devpost/slides/build.py` from the results files; do not edit the PNGs by hand.",
             "Captions in upload order, one per image.", ""]
    for i, sl in enumerate(S.SLIDES, start=1):
        lines += [f"## {i:02d}-{sl['id']}.png", "", "```", sl["caption"], "```", ""]
    long = [sl["id"] for sl in S.SLIDES if len(sl["caption"]) > 200]
    if long:
        print("captions over 200 characters:", long)
    (HERE / "README.md").write_text("\n".join(lines), encoding="utf-8")
    if not only:   # a one-slide build leaves the other PNGs as they were, so preview/ waits for a full build
        write_preview()
    print(f"{len(S.SLIDES)} slides, {problems} with overflow, claims {S.CLAIMS['claims']} / failed {S.CLAIMS['failed']}")
    return 1 if problems else 0


PREVIEW_DIR = ROOT / "preview"
README_START = "<!-- preview:start, written by devpost/slides/build.py from preview/captions.md -->"
README_END = "<!-- preview:end -->"


def write_preview() -> None:
    """preview/: eight of the slides in the demo video's order, their captions, and the README's Preview table."""
    import shutil  # noqa: PLC0415
    index = {sl["id"]: i for i, sl in enumerate(S.SLIDES, start=1)}
    if len(S.PREVIEW) > 8 or len(set(S.PREVIEW)) != len(S.PREVIEW):
        raise SystemExit(f"preview wants at most 8 distinct slides, got {S.PREVIEW}")
    PREVIEW_DIR.mkdir(exist_ok=True)
    keep, rows = set(), []
    for n, sid in enumerate(S.PREVIEW, start=1):
        sl = S.SLIDES[index[sid] - 1]
        name = f"{n}-{sid}.png"
        shutil.copyfile(OUT / f"{index[sid]:02d}-{sid}.png", PREVIEW_DIR / name)
        keep.add(name)
        title = re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", sl["html"], re.S).group(1)).strip()
        rows.append((name, sl["caption"], title))
    for old in PREVIEW_DIR.glob("*.png"):
        if old.name not in keep:
            old.unlink()
    md = ["# Preview images", "",
          "Eight of the gallery slides, in the demo video's order, 1500 x 1000 (3:2). Built by",
          "`py devpost/slides/build.py` from the results files; do not edit by hand. One caption per image.", ""]
    for name, cap, _ in rows:
        md += [f"## {name}", "", "```", cap, "```", ""]
    (PREVIEW_DIR / "captions.md").write_text("\n".join(md), encoding="utf-8")
    cell = lambda s: " ".join(s.split()).replace("|", "\\|")   # one line, and a "|" would end the table cell
    cells = [f"![{cell(title)}](preview/{name})<br>{cell(cap)}" for name, cap, title in rows]
    table = ["| | |", "|---|---|"] + [f"| {cells[i]} | {cells[i + 1] if i + 1 < len(cells) else ''} |" for i in range(0, len(cells), 2)]
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if README_START not in text or README_END not in text:
        raise SystemExit("README.md has no preview markers; add them under ## Preview")
    head, rest = text.split(README_START, 1)
    _, tail = rest.split(README_END, 1)
    readme.write_text(head + README_START + "\n" + "\n".join(table) + "\n" + README_END + tail, encoding="utf-8")
    print(f"preview/: {len(rows)} images, captions.md, README table")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--receipt-post" in args:   # recut the post's receipt picture from the capture on disk
        receipt_for_post()
        sys.exit(0)
    if "--capture-told" in args:   # the post's picture of turn 21; pass a base URL to capture a local server instead
        i = args.index("--capture-told")
        capture_told(args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith("--") else None)
        sys.exit(0)
    if "--capture-live" in args:
        capture_live()
        capture_told()
        receipt_for_post()
        args.remove("--capture-live")
        importlib.reload(S)   # the slide list was built at import, from the capture this run replaced
    if "--capture" in args:
        i = args.index("--capture")
        base = args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith("--") else "http://127.0.0.1:8123/"
        capture(base)
    only = args[args.index("--only") + 1] if "--only" in args else None
    sys.exit(render(only))
