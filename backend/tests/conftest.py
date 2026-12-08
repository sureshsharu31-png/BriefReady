import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Tests never reach Gemini: the client is lazy and the calls are patched.
# An empty key keeps the "not configured" path deterministic.
os.environ.setdefault("GEMINI_API_KEY", "")


@pytest.fixture(autouse=True)
def reset_rate_limit_state():
    """Keep rate limit counters from leaking between tests."""

    import app as app_module

    app_module.reset_rate_limits()

    yield
