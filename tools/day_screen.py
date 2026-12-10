"""Cut the day view's screen from its own drawing: a positive book engraving, black ink on white.

By night the screen is a scratchboard (light lines on black). Printed dark on a light page that
drawing reads as a negative, so the day view has its own drawing, made in the same composition
(five glass panes, the lamp behind the middle one, a timber table), and its own pane map in
public/screen.js (PANES_DAY). This crops it into the night drawing's frame (860 x 704) and turns
the ink into an alpha mask the page fills with its own ink colour.

Run: py tools/day_screen.py
"""

from pathlib import Path

import numpy as np
from PIL import Image

SRC = Path(".design/brand/art/screen-day-b36.png")
OUT = Path("public/art/screen-day.webp")
X0, Y0, W, H = 12, 19, 1145, 937  # the frame, in source pixels: same 1.2216 aspect as the night drawing

src = SRC if SRC.exists() else SRC.with_suffix(".webp")  # the full-size png stays local; a clean clone has the webp
ink = 1 - np.array(Image.open(src).convert("L")).astype(float) / 255
frame = np.zeros((H, W))
h = min(H, ink.shape[0] - Y0)
w = min(W, ink.shape[1] - X0)
frame[:h, :w] = ink[Y0:Y0 + h, X0:X0 + w]
frame = np.clip((frame - 0.08) / 0.84, 0, 1)  # paper to nothing, ink to full
alpha = Image.fromarray((frame * 255).astype("uint8")).resize((860, 704), Image.LANCZOS)
white = Image.new("L", alpha.size, 255)
Image.merge("RGBA", (white, white, white, alpha)).save(OUT, quality=88)
print(OUT, OUT.stat().st_size, "bytes")
