"""The browser contract.

`app.js` and `core.js` read specific fields and compare specific strings. A
backend change that renames `priority` back to `tier`, stops sending `masking`,
or returns a status the UI does not know would look fine to the rest of the
suite but break the page. These tests pin the contract.
"""

import pytest

import app as app_module
from schemas import ExtractedRequirement, GeminiExtraction

ANALYSIS_KEYS = {
    "confirmed",
    "unclear",
    "missing",
    "excluded",
    "definition_of_done",
    "proposed_blockers",
    "questions",
    "masking",
}

UNCLEAR_STATUSES = {
    "conflict",
    "unverified",
    "downgraded_hedged",
    "downgraded_vague",
    "guard_disagreement",
    "negated_fragment",
}


@pytest.fixture
def client():
    app_module.app.config.update(TESTING=True)
    return app_module.app.test_client()


@pytest.fixture
def body(client, monkeypatch):
    extraction = GeminiExtraction(
        requirements=[
            ExtractedRequirement(
                item="Student login",
                source_quote="The site must include student login.",
                kind="requirement",
            ),
            ExtractedRequirement(
                item="Online payments",
                source_quote="The site must include online payments.",
                kind="requirement",
            ),
            ExtractedRequirement(
                item="Use MySQL",
                source_quote="The site must use MySQL.",
                kind="requirement",
            ),
            ExtractedRequirement(
                item="Use PostgreSQL",
                source_quote="The site must use PostgreSQL.",
                kind="requirement",
            ),
        ],
        missing=["Project deadline and timeline"],
        proposed_dod=["All pages pass accessibility checks"],
        proposed_blockers=["Payment gateway compliance"],
    )

    monkeypatch.setattr(
        app_module, "extract_requirements", lambda _text: extraction
    )

    response = client.post(
        "/api/analyze",
        json={
            "request": (
                "The site must include student login. The site must include "
                "online payments. The site must use MySQL. The site must use "
                "PostgreSQL. Mail me at priya@example.com."
            )
        },
    )

    assert response.status_code == 200

    return response.get_json()


def test_analysis_exposes_exactly_the_fields_the_ui_reads(body):
    assert set(body["analysis"]) == ANALYSIS_KEYS


def test_every_question_uses_the_priority_contract(body):
    questions = body["analysis"]["questions"]

    assert questions

    for question in questions:
        assert isinstance(question["priority"], int)
        assert 1 <= question["priority"] <= 3
        assert "tier" not in question
        assert isinstance(question["question"], str)
        assert question["question"].strip()


def test_evidence_spans_are_utf16_pairs(body):
    for group in ("confirmed", "unclear"):
        for item in body["analysis"][group]:
            span = item["span"]

            assert isinstance(span, list) and len(span) == 2
            assert all(isinstance(value, int) and value >= 0 for value in span)
            assert span[1] > span[0]


def test_unclear_statuses_are_ones_the_ui_can_explain(body):
    for item in body["analysis"]["unclear"]:
        assert item["status"] in UNCLEAR_STATUSES


def test_proposed_blockers_can_never_be_confirmed(body):
    blockers = body["analysis"]["proposed_blockers"]

    assert blockers
    assert all(
        blocker["status"] == "Proposed (Needs Approval)" for blocker in blockers
    )
    assert blockers[0]["item"] not in [
        item["item"] for item in body["analysis"]["confirmed"]
    ]


def test_masking_is_reported_twice_and_agrees(body):
    assert isinstance(body["masking"]["total"], int)
    assert body["masking"]["email"] == 1
    assert body["analysis"]["masking"]["total"] == body["masking"]["total"]

    masked_text = body["original_request"]

    assert "[EMAIL_1]" in masked_text
    assert "priya@example.com" not in masked_text
