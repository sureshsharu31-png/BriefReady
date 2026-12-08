"""BriefReady API.

Error handling rules:
- Users never see raw exception text; details go to the server log only.
- 400 malformed input, 413 payload too large, 429 rate limited,
  502 upstream failure, 503 service unavailable/not configured,
  504 upstream timeout.
"""

import os
import threading
import time
from collections import deque

from flask import Flask, jsonify, request
from flask_cors import CORS

from gemini_service import (
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiTimeoutError,
    GeminiUnavailableError,
    GeminiUpstreamError,
    extract_requirements,
    model_name,
)
from pii import mask_pii
from schemas import MaskingSummary
from verifier import verify_extraction

MAX_INPUT_LENGTH = 3000
MAX_CONTENT_LENGTH = 64 * 1024
RESPONSE_SCHEMA_VERSION = 2

DEFAULT_ORIGINS = (
    "http://localhost:3000,"
    "http://localhost:5500,"
    "http://127.0.0.1:5500,"
    "http://localhost:8080"
)

RATE_LIMIT_WINDOW_SECONDS = 300
DEFAULT_RATE_LIMIT = 20


def _allowed_origins():
    raw = os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS)

    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]

    return origins or None


def _rate_limit_max():
    try:
        return max(1, int(os.getenv("RATE_LIMIT_MAX", DEFAULT_RATE_LIMIT)))
    except (TypeError, ValueError):
        return DEFAULT_RATE_LIMIT


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": _allowed_origins(),
            "methods": ["GET", "POST", "OPTIONS"],
            "allow_headers": ["Content-Type"],
        }
    },
)


# ==========================================
# RATE LIMITING (per client, in memory)
# ==========================================

_rate_lock = threading.Lock()
_rate_buckets = {}
MAX_TRACKED_CLIENTS = 2000


def _client_key():
    forwarded = request.headers.get("X-Forwarded-For", "")

    if forwarded:
        # The proxy appends the address it actually saw. Earlier entries come
        # from the caller, so using them let a client rotate its own key.
        return forwarded.split(",")[-1].strip()

    return request.remote_addr or "unknown"


def _is_rate_limited(key):
    now = time.monotonic()

    with _rate_lock:
        if len(_rate_buckets) > MAX_TRACKED_CLIENTS:
            for stale_key in [
                candidate
                for candidate, bucket in _rate_buckets.items()
                if not bucket or now - bucket[-1] > RATE_LIMIT_WINDOW_SECONDS
            ]:
                _rate_buckets.pop(stale_key, None)

        bucket = _rate_buckets.setdefault(key, deque())

        while bucket and now - bucket[0] > RATE_LIMIT_WINDOW_SECONDS:
            bucket.popleft()

        if len(bucket) >= _rate_limit_max():
            return True

        bucket.append(now)

    return False


def reset_rate_limits():
    """Clear counters (used by tests)."""

    with _rate_lock:
        _rate_buckets.clear()


# ==========================================
# HELPERS
# ==========================================

def error(message, code, status):
    return jsonify(
        {
            "success": False,
            "error": message,
            "code": code,
        }
    ), status


@app.after_request
def add_headers(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"

    return response


# ==========================================
# ROUTES
# ==========================================

@app.get("/api/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "service": "BriefReady API",
            "model": model_name(),
            # Bumped whenever the response contract changes, so a stale
            # deployment can be spotted from one health call.
            "schema": RESPONSE_SCHEMA_VERSION,
        }
    )


@app.errorhandler(413)
def payload_too_large(_error):
    return error(
        "That request is too large. Please shorten it and try again.",
        "payload_too_large",
        413,
    )


@app.errorhandler(405)
def method_not_allowed(_error):
    return error(
        "That endpoint does not support this method.",
        "method_not_allowed",
        405,
    )


@app.post("/api/analyze")
def analyze():

    if _is_rate_limited(_client_key()):
        response, status = error(
            "Too many analyses from this network. Please wait a few "
            "minutes and try again.",
            "rate_limited",
            429,
        )
        # Tell the client how long to wait instead of leaving it to guess.
        response.headers["Retry-After"] = str(RATE_LIMIT_WINDOW_SECONDS)

        return response, status

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error("Please send valid JSON.", "invalid_json", 400)

    original_text = data.get("request", "")

    if not isinstance(original_text, str):
        return error("Request must be text.", "invalid_request", 400)

    original_text = original_text.strip()

    if not original_text:
        return error(
            "Please enter a project request.", "empty_request", 400
        )

    if len(original_text) > MAX_INPUT_LENGTH:
        return error(
            f"Request must be {MAX_INPUT_LENGTH} characters or fewer.",
            "request_too_long",
            400,
        )

    # Server-side backup mask: the frontend masks first, this catches direct
    # API calls and anything the browser regex missed.
    masked_text, masking = mask_pii(original_text)

    try:
        extraction = extract_requirements(masked_text)
        result = verify_extraction(masked_text, extraction)

    except GeminiConfigurationError:
        app.logger.exception("Gemini is not configured")
        return error(
            "The analysis service is not configured right now. "
            "Please try again later.",
            "not_configured",
            503,
        )

    except GeminiTimeoutError:
        app.logger.warning("Gemini timed out")
        return error(
            "The analysis service took too long to respond. "
            "Please try again.",
            "upstream_timeout",
            504,
        )

    except GeminiRateLimitError:
        app.logger.warning("Gemini rate limited the request")
        response, status = error(
            "The analysis service is busy right now. Please wait a minute "
            "and try again.",
            "upstream_rate_limited",
            429,
        )
        response.headers["Retry-After"] = "60"

        return response, status

    except GeminiUnavailableError:
        app.logger.warning("Gemini is unavailable")
        return error(
            "The analysis service is temporarily unavailable. "
            "Please try again in a minute.",
            "upstream_unavailable",
            503,
        )

    except GeminiUpstreamError:
        app.logger.warning("Gemini returned an unusable response")
        return error(
            "The analysis service returned an unexpected response. "
            "Please try again.",
            "upstream_error",
            502,
        )

    except Exception:  # noqa: BLE001 - never leak internals to the user
        app.logger.exception("BriefReady analysis failed")
        return error(
            "Something went wrong while analysing the request. "
            "Please try again.",
            "internal_error",
            503,
        )

    result.masking = MaskingSummary(**masking)

    return jsonify(
        {
            "success": True,
            "original_request": masked_text,
            "masking": masking,
            "analysis": result.model_dump(mode="json"),
        }
    ), 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=False,
    )
