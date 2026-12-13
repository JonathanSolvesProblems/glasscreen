"""Vercel's entry point: the live table (glasscreen/web.py) as one Python function.

Vercel's FastAPI preset finds the app here and sends it every path that is not a file in
public/, so the API and the 404 page stay the app's own. Deploy with tools/deploy.sh.
"""
from glasscreen.web import app  # noqa: F401
