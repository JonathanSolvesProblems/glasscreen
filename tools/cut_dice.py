"""Cut the dice engravings for the size they are shown at.

The drawings in public/art/d*.webp are 240 px masks with lines about 3 px wide. On the screen a die
is about 60 px, so a line lands under one pixel and the die fades into the table. This thickens the
firm lines (alpha over a threshold) and keeps the faint hatching as it was, writing d*-cut.webp.

    py tools/cut_dice.py

The originals stay: .design/brand keeps them as the source.
"""
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter

ART = Path("public/art")
for kind in ("d20", "d6", "d8", "d4"):
    im = Image.open(ART / f"{kind}.webp").convert("RGBA")
    a = im.split()[3]
    firm = a.point(lambda v: 255 if v > 96 else 0)
    thick = firm.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
    out = ImageChops.lighter(a, thick)
    cut = Image.new("RGBA", im.size, (255, 255, 255, 0))
    cut.putalpha(out)
    cut.save(ART / f"{kind}-cut.webp", lossless=True)
    print(kind, (ART / f"{kind}-cut.webp").stat().st_size)
