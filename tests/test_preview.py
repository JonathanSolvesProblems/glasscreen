"""preview/ is a copy of eight gallery slides: it must match devpost/slides/out byte for byte, captions included."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "devpost" / "slides" / "out"
PREVIEW = ROOT / "preview"


def blocks(md: Path) -> dict[str, str]:
    """{heading: fenced caption} from a captions file the slide build writes."""
    return dict(re.findall(r"^## (\S+)\n\n```\n(.*?)\n```", md.read_text(encoding="utf-8"), re.M | re.S))


def test_preview_images_are_the_built_slides():
    images = sorted(PREVIEW.glob("*.png"))
    assert 1 <= len(images) <= 8
    for img in images:
        n, sid = img.stem.split("-", 1)
        built = list(OUT.glob(f"[0-9][0-9]-{sid}.png"))
        assert len(built) == 1, img.name
        assert img.read_bytes() == built[0].read_bytes(), f"{img.name} is stale: rebuild with py devpost/slides/build.py"


def test_preview_captions_are_the_slide_captions():
    slide_caps = {k.split("-", 1)[1].removesuffix(".png"): v for k, v in blocks(OUT.parent / "README.md").items()}
    preview_caps = blocks(PREVIEW / "captions.md")
    assert sorted(preview_caps) == sorted(p.name for p in PREVIEW.glob("*.png"))
    for name, cap in preview_caps.items():
        sid = name.split("-", 1)[1].removesuffix(".png")
        assert cap == slide_caps[sid], name
        assert len(cap) <= 200
