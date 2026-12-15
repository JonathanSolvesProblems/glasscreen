"""preview/ is a copy of eight gallery slides: it must match devpost/slides/out byte for byte, captions included."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "devpost" / "slides" / "out"
PREVIEW = ROOT / "preview"


def blocks(md: Path) -> dict[str, str]:
    """{heading: fenced caption} from a captions file the slide build writes."""
    return dict(re.findall(r"^## (\S+)\n\n```\n(.*?)\n```", md.read_text(encoding="utf-8"), re.M | re.S))


def preview_order() -> list[str]:
    """slides.py's PREVIEW list, read from its source (importing it runs the claims check)."""
    tree = ast.parse((ROOT / "devpost" / "slides" / "slides.py").read_text(encoding="utf-8"))
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
        if isinstance(target, ast.Name) and target.id == "PREVIEW":
            return ast.literal_eval(node.value)
    raise AssertionError("slides.py has no PREVIEW list")


def test_preview_holds_the_listed_slides_in_order():
    order = preview_order()
    assert 1 <= len(order) <= 8
    assert sorted(p.name for p in PREVIEW.glob("*.png")) == sorted(f"{i}-{sid}.png" for i, sid in enumerate(order, 1))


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
