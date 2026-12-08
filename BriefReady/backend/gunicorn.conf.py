"""Gunicorn settings for production (Render and any other host).

Run with: gunicorn --config gunicorn.conf.py app:app
"""

import multiprocessing
import os


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


bind = f"0.0.0.0:{os.getenv('PORT', '5000')}"

# A single small worker set keeps memory inside a free Render instance while
# threads keep the service responsive during slow Gemini calls.
workers = _int("WEB_CONCURRENCY", min(2, multiprocessing.cpu_count()))
threads = _int("GUNICORN_THREADS", 4)

# Must exceed the Gemini timeout (default 45s) so the app, not gunicorn,
# decides whether a request timed out.
timeout = _int("GUNICORN_TIMEOUT", 120)
graceful_timeout = 30
keepalive = 5

accesslog = "-"
errorlog = "-"
loglevel = os.getenv("GUNICORN_LOG_LEVEL", "info")

# Do not preload: the Gemini client is created lazily per worker.
preload_app = False
