"""Vercel's entry point: the live table (glasscreen/web.py) as one Python function.

vercel.json sends every path that is not a file in public/ here, so the API, the 404 page and
the headers stay the app's own. Deploy with tools/deploy.sh.
"""
from glasscreen.web import app  # noqa: F401
