import pytest

import app as app_module
from gemini_service import (
    GeminiConfigurationError,
    GeminiTimeoutError,
    GeminiUpstreamError,
)
from schemas import ExtractedRequirement, GeminiExtraction

SAMPLE = "Build a student attendance website using Python."


@pytest.fixture
def client():
    app_module.app.config.update(TESTING=True)
    return app_module.app.test_client()


def patch_extraction(monkeypatch, result):
    monkeypatch.setattr(
        app_module, "extract_requirements", lambda _text: result
    )


# ==========================================
# INPUT VALIDATION
# ==========================================

def test_invalid_json_returns_400(client):
    response = client.post(
        "/api/analyze", data="not json", content_type="application/json"
    )

    assert response.status_code == 400
    assert response.get_json()["code"] == "invalid_json"


def test_missing_body_returns_400(client):
    response = client.post("/api/analyze")

    assert response.status_code == 400


def test_empty_request_returns_400(client):
    response = client.post("/api/analyze", json={"request": "   "})

    assert response.status_code == 400
    assert response.get_json()["code"] == "empty_request"


def test_non_text_request_returns_400(client):
    response = client.post("/api/analyze", json={"request": 42})

    assert response.status_code == 400


def test_overlong_request_returns_400(client):
    response = client.post("/api/analyze", json={"request": "a" * 3001})

    assert response.status_code == 400
    assert response.get_json()["code"] == "request_too_long"


def test_oversized_body_returns_413(client):
    response = client.post(
        "/api/analyze",
        data="x" * (70 * 1024),
        content_type="application/json",
    )

    assert response.status_code == 413


# ==========================================
# HAPPY PATH
# ==========================================

def test_successful_analysis(client, monkeypatch):
    patch_extraction(
        monkeypatch,
        GeminiExtraction(
            requirements=[
                ExtractedRequirement(
                    item="Use Python",
                    source_quote="Build a student attendance website using Python",
                    kind="requirement",
                )
            ]
        ),
    )

    response = client.post("/api/analyze", json={"request": SAMPLE})
    body = response.get_json()

    assert response.status_code == 200
    assert body["success"] is True
    assert body["analysis"]["confirmed"][0]["item"] == "Use Python"
    assert body["analysis"]["confirmed"][0]["span"][1] > 0


def test_server_masks_pii_before_analysis(client, monkeypatch):
    """Direct API calls are masked by the server, not just by the browser."""

    captured = {}

    def fake_extract(text):
        captured["text"] = text
        return GeminiExtraction()

    monkeypatch.setattr(app_module, "extract_requirements", fake_extract)

    response = client.post(
        "/api/analyze",
        json={"request": "Email admin@example.com about the build."},
    )
    body = response.get_json()

    assert response.status_code == 200
    assert "[EMAIL_1]" in captured["text"]
    assert "admin@example.com" not in captured["text"]
    assert body["masking"]["email"] == 1
    assert body["masking"]["total"] == 1


def test_health_endpoint(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


# ==========================================
# ERROR MAPPING
# ==========================================

@pytest.mark.parametrize(
    "exception, expected_status, expected_code",
    [
        (GeminiTimeoutError("boom"), 504, "upstream_timeout"),
        (GeminiUpstreamError("boom"), 502, "upstream_error"),
        (GeminiConfigurationError("boom"), 503, "not_configured"),
        (RuntimeError("boom"), 503, "internal_error"),
    ]
)
def test_upstream_errors_map_to_status_codes(
    client, monkeypatch, exception, expected_status, expected_code
):
    def fail(_text):
        raise exception

    monkeypatch.setattr(app_module, "extract_requirements", fail)

    response = client.post("/api/analyze", json={"request": SAMPLE})

    assert response.status_code == expected_status
    assert response.get_json()["code"] == expected_code


def test_raw_exception_text_is_never_returned(client, monkeypatch):
    secret = "postgres://user:supersecret@db/internal"

    def fail(_text):
        raise RuntimeError(secret)

    monkeypatch.setattr(app_module, "extract_requirements", fail)

    response = client.post("/api/analyze", json={"request": SAMPLE})
    body = response.get_json()

    assert response.status_code == 503
    assert secret not in response.get_data(as_text=True)
    assert "supersecret" not in body["error"]


# ==========================================
# ABUSE PROTECTION
# ==========================================

def test_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_MAX", "2")
    patch_extraction(monkeypatch, GeminiExtraction())

    first = client.post("/api/analyze", json={"request": SAMPLE})
    second = client.post("/api/analyze", json={"request": SAMPLE})
    third = client.post("/api/analyze", json={"request": SAMPLE})

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429


def test_disallowed_origin_gets_no_cors_header(client):
    response = client.get(
        "/api/health", headers={"Origin": "https://evil.example"}
    )

    assert "Access-Control-Allow-Origin" not in response.headers


def test_api_responses_are_not_cached(client, monkeypatch):
    patch_extraction(monkeypatch, GeminiExtraction())

    response = client.post("/api/analyze", json={"request": SAMPLE})

    assert response.headers["Cache-Control"] == "no-store"
