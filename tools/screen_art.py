"""Cut the screen drawing the page uses from the generated engraving.

The drawing is a game master's screen of five landscape glass panes on a long timber table
(.design/brand/art/gmscreen-47, art direction .design/brand/art-direction-wide.md). It is
contour-led with sparse hatching, so the same mask prints as light lines on the night and dark
lines on the day canvas without turning into a negative. The pane map in public/screen.js
(PANES) is measured on this crop: x in percent of 1536, y in percent of 374 from row 150.

Two marks of the generator are taken out: the crop ends on the table's bottom edge (row 521), so no
stubs of legs hang under it, and the sparkle rays drawn around the flame are erased, leaving the
flame itself (the page lays its colour under it).

Run: py tools/screen_art.py
"""

from pathlib import Path

import numpy as np
from PIL import Image

SRC = Path(".design/brand/art/gmscreen-47.png")
OUT = Path("public/art/screen.webp")
Y0, H = 150, 374  # the panes and the table, ending on the table's bottom edge, without the legs

src = SRC if SRC.exists() else SRC.with_suffix(".webp")  # the full-size png stays local; a clean clone has the webp
lum = np.array(Image.open(src).convert("L")).astype(float) / 255
lum = lum.copy()
# the rays: everything in the box round the flame that is not inside the flame's own outline
FX, FY, RX, RY = 768, 276, 14, 31
yy, xx = np.mgrid[228:306, 712:826]
outside = ((xx - FX) / RX) ** 2 + ((yy - FY) / RY) ** 2 > 1
lum[228:306, 712:826][outside] = 0
crop = lum[Y0:Y0 + H]
alpha = np.clip((crop - 0.06) / 0.86, 0, 1)
a = Image.fromarray((alpha * 255).astype("uint8"))
white = Image.new("L", a.size, 255)
Image.merge("RGBA", (white, white, white, a)).save(OUT, quality=90)
print(OUT, a.size, OUT.stat().st_size, "bytes")
