"""Tests never send to Sentry. glasscreen.config loads .env without overriding what is already
set, so an empty SENTRY_DSN here keeps the real one out of the test process (test_web imports
the app, which starts Sentry at import)."""
import os

os.environ["SENTRY_DSN"] = ""
os.environ.pop("GLASSCREEN_SPAN_DUMP", None)
