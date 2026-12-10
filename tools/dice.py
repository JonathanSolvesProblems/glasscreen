"""Cut the dice the table draws from the generated scratchboard dice.

A die stands about 60 px wide on the screen. At that size the engraving's hatching averages to grey
and the die reads as a smudge, so each mask keeps the silhouette's outline and the long edge strokes
at full ink, and the hatching only faintly. The body mask is the solid silhouette, painted in the
night so a die hides the glass behind it.

Run: py tools/dice.py   (reads .design/brand/art/die-*.png, writes public/art/<kind>.webp and
<kind>-body.webp at 240 px).
"""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

ART = Path(".design/brand/art")
OUT = Path("public/art")
SOURCE = {"d20": "die-d20-52", "d6": "die-d6", "d8": "die-d8", "d4": "die-d4"}
SIZE = 240


def square(img: np.ndarray, thr: float = 0.16, pad: int = 40) -> np.ndarray:
    ys, xs = np.where(img > thr)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    s = max(y1 - y0, x1 - x0) + pad
    cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
    big = np.pad(img, s)
    return big[cy + s - s // 2: cy + s + s // 2, cx + s - s // 2: cx + s + s // 2]


def cut(kind: str) -> None:
    src = ART / f"{SOURCE[kind]}.png"  # the full-size png stays local; a clean clone has the webp
    lum = np.array(Image.open(src if src.exists() else src.with_suffix(".webp")).convert("L")).astype(float) / 255
    lum = square(lum)
    body = nd.binary_fill_holes(nd.binary_closing(lum > 0.16, iterations=6))
    body = nd.binary_opening(body, iterations=3)
    scale = lum.shape[0] / SIZE  # source pixels per output pixel

    # the outline: a band just inside the silhouette, about 1.3 px wide on screen
    outline = body & ~nd.binary_erosion(body, iterations=max(1, round(scale * 1.2)))

    # the long edge strokes: thin hatching is opened away, then specks are dropped
    edge = nd.grey_opening(lum, size=(3, 3)) > 0.5
    lab, k = nd.label(nd.binary_dilation(edge, iterations=2))
    if k:
        extent = nd.labeled_comprehension(edge, lab, range(1, k + 1), lambda v: v.size, int, 0)
        boxes = nd.find_objects(lab)
        long_ = [i + 1 for i, b in enumerate(boxes)
                 if b and max(b[0].stop - b[0].start, b[1].stop - b[1].start) > lum.shape[0] * 0.18 and extent[i] > 150]
        edge = np.isin(lab, long_) & edge
    # a glint is a patch of dense hatching, bright on average; a stroke is a line with night either side
    edge &= nd.gaussian_filter(lum, 8) < 0.42
    edge = nd.binary_dilation(edge, iterations=max(1, round(scale * 0.35))) & body

    ink = np.maximum(np.maximum(outline, edge) * 1.0, lum * 0.14) * body  # hatching only as a trace: one hand, no shading
    alpha = Image.fromarray((ink * 255).astype("uint8")).resize((SIZE, SIZE), Image.LANCZOS)
    solid = Image.fromarray((body * 255).astype("uint8")).resize((SIZE, SIZE), Image.LANCZOS)
    white = Image.new("L", (SIZE, SIZE), 255)
    Image.merge("RGBA", (white, white, white, alpha)).save(OUT / f"{kind}.webp", lossless=True)
    Image.merge("RGBA", (white, white, white, solid)).save(OUT / f"{kind}-body.webp", lossless=True)
    print(kind, OUT / f"{kind}.webp")


if __name__ == "__main__":
    for kind in SOURCE:
        cut(kind)
