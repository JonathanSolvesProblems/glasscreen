"""Put the wordmark inline in every page, so its lamp can flash with the dice. Idempotent.

    python tools/inline_mark.py
"""
import re
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent.parent / "public"
svg = (PUBLIC / "wordmark.svg").read_text(encoding="utf-8").replace(' xmlns="http://www.w3.org/2000/svg"', "", 1).strip()
for page in PUBLIC.glob("*.html"):
    html = page.read_text(encoding="utf-8")
    new = re.sub(r'(<a class="mark" href="/"[^>]*>).*?(</a>)', lambda m: m.group(1) + svg + m.group(2), html, count=1, flags=re.S)
    if new != html:
        page.write_text(new, encoding="utf-8")
        print("inlined", page.name)
