"""Crop the Sentry screenshots the post shows to the panel that matters, and ring what the caption names.

The full screenshots stay as they were captured (devpost/sentry/<name>.png). This writes
devpost/sentry/post/<name>.png: Sentry's sidebar and top bar cut away, and a ring in the
table's sector red (#ee5955, the red sector of a lighthouse lamp) around the rows the caption
talks about. Nothing inside a ring is redrawn; the pixels are Sentry's.

A screen too wide to read in DEV's 800 px column is stacked instead: a few pieces of the one
screen, each cut whole from the capture and never scaled, set one under another with a thin
rule between them, so each reads at full size. The caption says it is stacked.

    py tools/crop_sentry.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "devpost" / "sentry"
OUT = SRC / "post"
RING = (238, 89, 85)
PANEL = (45, 43, 48)    # Sentry's panel grey, behind and between stacked pieces
RULE = (80, 76, 88)

# name: (crop box in the captured 1920x916 image, rings in the same coordinates)
SHOTS = {
    "empty-output-t7-full": ((285, 50, 1900, 905), [
        (298, 868, 1068, 902),    # the 15th model call, selected
        (1236, 388, 1422, 412),   # 5.7K in + 37 out
        (1110, 528, 1880, 584),   # No output for this span
    ]),
    "refusal-output-full": ((285, 50, 1900, 722), [
        (298, 380, 1082, 424),    # deal_damage paying with r58, failed
        (1108, 616, 1882, 716),   # the table's reason, as the span's output
    ]),
    "conversation-t7-full": ((285, 140, 1490, 905), [
        (1120, 530, 1466, 564),   # turn 7's line, and no reply under it
        (298, 644, 1470, 670),    # 14 tool calls, under turn 8's reply
    ]),
    "issues": ((285, 50, 1140, 860), []),   # the issue column: titles, ids, and the turn each began with
    "agents": ((285, 125, 1350, 525), [
        (298, 138, 482, 164),     # Estimated Cost $5.58
        (300, 416, 802, 442),     # moonshotai/Kimi-K3 $4.46
        (836, 416, 1336, 442),    # Game Master 720
    ]),
}

# name: (rows of pieces, each piece a box in the captured image; rings as above, drawn before cutting)
STACKS = {
    "empty-output-t7": ("empty-output-t7", [
        [(285, 52, 805, 122), (1765, 56, 1900, 92)],   # the trace: turn 7, release v1, env eval | Spans 46, Issues 0
        [(1105, 232, 1900, 600)],                      # the 15th model call: 37 tokens out, no output
        [(290, 715, 1075, 905)],                       # the timeline's last rows, the 15th call selected
    ], [
        (298, 868, 1068, 902),
        (1236, 388, 1422, 412),
        (1110, 528, 1880, 584),
        (1843, 60, 1898, 88),     # Issues 0
    ]),
    "refusal-output": ("refusal-output", [
        [(285, 52, 805, 122), (1765, 56, 1900, 92)],   # the trace: turn 17, release v2, env eval | Spans 16, Issues 1
        [(290, 270, 1085, 600)],                       # the timeline: the refused deal_damage, the 1d8+1, the deal_damage that paid
        [(1105, 232, 1900, 420)],                      # the refused call: gen_ai.execute_tool, deal_damage
        [(1105, 535, 1900, 718)],                      # its output, the table's reason
    ], [
        (298, 380, 1082, 424),
        (1108, 616, 1882, 716),
    ]),
    # Conversations: turn 7's trace with its line ringed and no reply under it, turn 8's trace and line, the
    # "14 tool calls" row (its size and time at the right, as on the screen), and the start of turn 8's reply
    "conversation-t7": ("conversation-t7", [
        [(805, 500, 1475, 635)],                       # Trace 516501e9 | the line, ringed | Trace 05917979 | turn 8's line
        [(290, 638, 885, 676), (1335, 638, 1475, 676)],  # 14 tool calls | 1.06 kB, 15.78 ms
        [(300, 680, 1105, 730)],                       # turn 8's reply begins
    ], [
        (1120, 530, 1466, 564),   # turn 7's line, and no reply under it
        (300, 647, 392, 669),     # 14 tool calls, under turn 8's line
    ]),
    # A silent turn from the 15 Dec games (seed 7, turn 7, env reasons), captured at 67% zoom so the span panel holds
    # every attribute matching "reason": the trace with Issues 1 (the empty-reply warning), the last model call with
    # 44 tokens out, its reasoning holding the roll it never made, finish reason stop; then the timeline's last rows
    "finish-reason-t7": ("finish-reason-t7", [
        [(234, 44, 700, 106), (1668, 50, 1910, 80)],   # turn 7, release v1, env reasons | Spans 37, Issues 1
        [(1240, 190, 1902, 690)],                      # the last gen_ai.chat: tokens, then the filtered attributes
        [(236, 844, 742, 912), (1128, 844, 1234, 912)],  # roll_dice, the selected chat call, its POST | durations
    ], [
        (1857, 57, 1903, 72),     # Issues 1
        (1367, 364, 1518, 379),   # 5.3K in + 44 out
        (1272, 540, 1868, 567),   # game.reasoning, with the roll_dice JSON
        (1290, 644, 1452, 684),   # gen_ai.response.finish_reasons: stop
        (242, 868, 736, 887),     # the last model call, selected
    ]),
    # Explore, captured at 1545x767: the environment, the query and the group-by, then the table in two pieces,
    # release and game.recovered, then count, with the empty width between them cut away (rows still in line)
    "explore-recovered": ("explore-recovered", [
        [(168, 10, 262, 54), (395, 10, 662, 58), (50, 62, 358, 102)],   # eval | span.op is game.turn | game.recovered
        [(438, 284, 1000, 762), (1365, 284, 1530, 762)],                # release and game.recovered | count(spans)
    ], [], (1545, 767)),
}


def stack(src: str, rows: list, rings: list, size: tuple = (1920, 916)) -> Image.Image:
    im = Image.open(SRC / f"{src}.png").convert("RGB")
    if im.size != size:
        raise SystemExit(f"{src}.png is {im.size}, the boxes here are for {size[0]}x{size[1]}")
    draw = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in rings:
        draw.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=8, outline=RING, width=4)
    pad, gap = 10, 14
    cut = [[im.crop(b) for b in row] for row in rows]
    width = max(sum(p.width for p in row) + gap * (len(row) - 1) for row in cut) + 2 * pad
    height = sum(max(p.height for p in row) for row in cut) + gap * (len(cut) - 1) + 2 * pad
    out = Image.new("RGB", (width, height), PANEL)
    d = ImageDraw.Draw(out)
    y = pad
    for i, row in enumerate(cut):
        if i:
            d.line((pad, y - gap // 2, width - pad, y - gap // 2), fill=RULE, width=1)
        x = pad
        for j, piece in enumerate(row):
            if j == len(row) - 1 and len(row) > 1:
                x = width - pad - piece.width          # a row's last piece sits at the right, as on the screen
            out.paste(piece, (x, y))
            x += piece.width + gap
        y += max(p.height for p in row) + gap
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, (box, rings) in SHOTS.items():
        im = Image.open(SRC / f"{name.removesuffix('-full')}.png").convert("RGB")
        if im.size != (1920, 916):
            raise SystemExit(f"{name}.png is {im.size}, the boxes here are for 1920x916")
        draw = ImageDraw.Draw(im)
        for x0, y0, x1, y1 in rings:
            draw.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=8, outline=RING, width=4)
        im.crop(box).save(OUT / f"{name}.png", optimize=True)
        print(f"{name}: {box[2] - box[0]}x{box[3] - box[1]}, {len(rings)} ring(s)")
    for name, (src, rows, rings, *size) in STACKS.items():
        out = stack(src, rows, rings, *size)
        out.save(OUT / f"{name}.png", optimize=True)
        print(f"{name}: stacked {sum(len(r) for r in rows)} pieces into {out.width}x{out.height}, {len(rings)} ring(s)")


if __name__ == "__main__":
    main()
