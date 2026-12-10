"""Put the wordmark inline in every page, so it takes the theme. Idempotent.
The screen glyph (GLYPH) is kept for the favicon and app icons only.

    python tools/inline_mark.py
"""
import re
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent.parent / "public"
GLYPH = ('<svg class="glyph" viewBox="6 13 52 40" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" '
         'stroke-width="3.4" stroke-linejoin="round"><path d="M8 21 23 16V50L8 45Z"/><path d="M23 16H41V50H23Z"/>'
         '<path d="M41 16 56 21V45L41 50Z"/></g><circle class="lamp" cx="35" cy="39" r="4.5"/></svg>')
svg = (PUBLIC / "wordmark.svg").read_text(encoding="utf-8").replace(' xmlns="http://www.w3.org/2000/svg"', "", 1).strip()
for page in PUBLIC.glob("*.html"):
    html = page.read_text(encoding="utf-8")
    new = re.sub(r'(<a class="mark" href="/"[^>]*>).*?(</a>)', lambda m: m.group(1) + svg + m.group(2), html, count=1, flags=re.S)
    if new != html:
        page.write_text(new, encoding="utf-8")
        print("inlined", page.name)
