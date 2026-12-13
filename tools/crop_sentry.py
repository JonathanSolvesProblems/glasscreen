"""Crop the Sentry screenshots the post shows to the panel that matters, and ring what the caption names.

The full screenshots stay as they were captured (devpost/sentry/<name>.png). This writes
devpost/sentry/post/<name>.png: Sentry's sidebar and top bar cut away, and a ring in the
table's sector red (#ee5955, the red sector of a lighthouse lamp) around the rows the caption
talks about. Nothing inside a ring is redrawn; the pixels are Sentry's.

    py tools/crop_sentry.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "devpost" / "sentry"
OUT = SRC / "post"
RING = (238, 89, 85)

# name: (crop box in the captured 1920x916 image, rings in the same coordinates)
SHOTS = {
    "empty-output-t7": ((285, 50, 1900, 905), [
        (298, 868, 1068, 902),    # the 15th model call, selected
        (1236, 388, 1422, 412),   # 5.7K in + 37 out
        (1110, 528, 1880, 584),   # No output for this span
    ]),
    "refusal-output": ((285, 50, 1900, 722), [
        (298, 380, 1082, 424),    # deal_damage paying with r58, failed
        (1108, 616, 1882, 716),   # the table's reason, as the span's output
    ]),
    "conversation-t7": ((285, 140, 1490, 905), [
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


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, (box, rings) in SHOTS.items():
        im = Image.open(SRC / f"{name}.png").convert("RGB")
        if im.size != (1920, 916):
            raise SystemExit(f"{name}.png is {im.size}, the boxes here are for 1920x916")
        draw = ImageDraw.Draw(im)
        for x0, y0, x1, y1 in rings:
            draw.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=8, outline=RING, width=4)
        im.crop(box).save(OUT / f"{name}.png", optimize=True)
        print(f"{name}: {box[2] - box[0]}x{box[3] - box[1]}, {len(rings)} ring(s)")


if __name__ == "__main__":
    main()
