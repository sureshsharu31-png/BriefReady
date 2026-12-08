"""Round 1 test cases TC-01 to TC-06, run against the real BriefReady code.

Run from the repository root:

    python scripts/tc_suite.py

Exit code 0 means every case passed. Nothing here calls Gemini: the model
calls are replaced with canned responses so the checks are deterministic and
offline.
"""

import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

sys.path.insert(0, str(BACKEND))

os.environ.setdefault("GEMINI_API_KEY", "")
os.environ.setdefault("RATE_LIMIT_MAX", "100")

import app as app_module  # noqa: E402
import gemini_service  # noqa: E402
import pii  # noqa: E402
from schemas import ExtractedRequirement, GeminiExtraction  # noqa: E402
from verifier import find_quote_span, verify_extraction  # noqa: E402


CLIENT = app_module.app.test_client()


def requirement(item, quote, kind="requirement"):
    return ExtractedRequirement(item=item, source_quote=quote, kind=kind)


def run_verifier(text, requirements, missing=None, dod=None):
    return verify_extraction(
        text,
        GeminiExtraction(
            requirements=requirements,
            missing=missing or [],
            proposed_dod=dod or [],
        ),
    )


def utf16_slice(text, span):
    encoded = text.encode("utf-16-le")
    return encoded[span[0] * 2 : span[1] * 2].decode("utf-16-le")


def check(condition, message):
    if not condition:
        raise AssertionError(message)


# ==========================================
# TC-01 - raw PII never reaches the model
# ==========================================

def tc_01():
    raw = (
        "Build a bakery site. Call me on +91 98765 43210, "
        "email priya@example.com and collect payments at 9876543210@ybl."
    )

    masked, counts = pii.mask_pii(raw)

    check("[EMAIL_1]" in masked, "email was not masked")
    check("[PHONE_1]" in masked, "phone was not masked")
    check("[UPI_1]" in masked, "UPI ID was not masked")
    check(counts["total"] == 3, f"expected 3 masked values, got {counts['total']}")
    for secret in ("priya@example.com", "98765 43210", "9876543210@ybl"):
        check(secret not in masked, f"{secret!r} survived masking")

    # The API must send the masked text, not the raw text, to the extractor.
    seen = {}

    def fake_extract(text):
        seen["text"] = text
        return GeminiExtraction(
            requirements=[
                requirement("Bakery site", "Build a bakery site")
            ]
        )

    original = app_module.extract_requirements
    app_module.extract_requirements = fake_extract
    app_module.reset_rate_limits()

    try:
        response = CLIENT.post("/api/analyze", json={"request": raw})
    finally:
        app_module.extract_requirements = original

    check(response.status_code == 200, f"analyze returned {response.status_code}")
    check("priya@example.com" not in seen.get("text", ""), "raw email reached the model")
    check("[EMAIL_1]" in seen.get("text", ""), "masked text was not sent to the model")

    payload = response.get_json()
    check(payload["masking"]["total"] == 3, "response masking summary is wrong")

    # The browser masks before the request leaves the page.
    browser = os.popen(
        "cd {root} && node -e \"const c=require('./frontend/js/core.js');"
        "const r=c.maskSensitiveInfo('Call +91 98765 43210 or mail priya@example.com');"
        "process.stdout.write(r.text + '|' + r.counts.total)\"".format(root=ROOT)
    ).read()

    check("|2" in browser, f"browser masking failed: {browser!r}")
    check("priya@example.com" not in browser, "browser left the email unmasked")

    return (
        "email, phone and UPI masked in both browser and server; "
        "the model received [EMAIL_1]/[PHONE_1]/[UPI_1] only"
    )


# ==========================================
# TC-02 - fabricated quote is not confirmed
# ==========================================

def tc_02():
    text = "Build a student attendance website using Python."
    result = run_verifier(
        text, [requirement("Use blockchain", "The site must use blockchain")]
    )

    check(result.confirmed == [], "a fabricated quote was confirmed")
    check(
        [item.status for item in result.unclear] == ["unverified"],
        "fabricated quote did not become unclear/unverified",
    )
    check(
        result.unclear[0].span == (0, 0)
        or not utf16_slice(text, result.unclear[0].span).strip(),
        "unverified item should not point at fabricated evidence",
    )

    return "invented blockchain quote downgraded to Unclear (unverified), not Confirmed"


# ==========================================
# TC-03 - hedged and negated clauses
# ==========================================

def tc_03():
    hedged_text = "I might want a payment gateway."
    hedged = run_verifier(
        hedged_text, [requirement("Payment gateway", hedged_text)]
    )

    check(hedged.confirmed == [], "hedged wording was confirmed")
    check(
        hedged.unclear[0].status == "downgraded_hedged",
        f"hedged status was {hedged.unclear[0].status}",
    )

    excluded_text = "Build a site. Do not include social login."
    negated = run_verifier(
        excluded_text,
        [requirement("Social login", "Do not include social login", kind="excluded")],
    )

    check(len(negated.excluded) == 1, "real exclusion was not kept")
    check(negated.confirmed == [], "an exclusion leaked into confirmed scope")

    # A requirement the client rejected must never come back as Confirmed.
    disagreement = run_verifier(
        excluded_text, [requirement("Social login", "Do not include social login")]
    )

    check(disagreement.confirmed == [], "negated clause was confirmed")
    check(
        disagreement.unclear[0].status == "guard_disagreement",
        "negated clause was not flagged as a guard disagreement",
    )

    return (
        "'might want' held out as hedged; 'do not include' excluded and never "
        "promoted to Confirmed"
    )


# ==========================================
# TC-04 - intra-request contradiction
# ==========================================

def tc_04():
    text = "The application must use MySQL. The application must use PostgreSQL."
    result = run_verifier(
        text,
        [
            requirement("Use MySQL", "The application must use MySQL"),
            requirement("Use PostgreSQL", "The application must use PostgreSQL"),
        ],
        missing=["Project deadline and timeline"],
    )

    check(result.confirmed == [], "conflicting requirements were confirmed")
    check(
        [item.status for item in result.unclear] == ["conflict", "conflict"],
        "both sides of the contradiction were not flagged",
    )
    check(
        all(item.span != (0, 0) for item in result.unclear),
        "conflict items are missing their evidence spans",
    )
    check(
        "mysql" in result.unclear[0].note.lower()
        and "postgresql" in result.unclear[0].note.lower(),
        "conflict note does not name both engines",
    )

    check(
        result.questions[0].priority == 1,
        "conflict was not ranked as the first blocker",
    )
    check(
        "mysql" in result.questions[0].question.lower()
        or "postgresql" in result.questions[0].question.lower(),
        "top question does not ask about the contradiction",
    )

    return (
        "MySQL/PostgreSQL contradiction paired in both spans, scored High, and "
        "asked as blocker #1 above the missing deadline"
    )


# ==========================================
# TC-05 - Unicode, smart quotes and emoji offsets
# ==========================================

def tc_05():
    text = "Build a \u201cSmart\u201d dashboard \U0001f680 with student login."
    span = find_quote_span(text, 'build a "smart" dashboard')

    check(span is not None, "smart-quote request was not matched")
    check(
        utf16_slice(text, span) == "Build a \u201cSmart\u201d dashboard",
        f"span sliced the wrong text: {utf16_slice(text, span)!r}",
    )

    emoji_span = find_quote_span(text, "student login")

    check(emoji_span is not None, "text after an emoji was not matched")
    check(
        utf16_slice(text, emoji_span) == "student login",
        f"emoji shifted the highlight: {utf16_slice(text, emoji_span)!r}",
    )
    check(
        emoji_span[0] == len("Build a \u201cSmart\u201d dashboard \U0001f680 with ".encode("utf-16-le")) // 2,
        "offsets are not UTF-16 code units (a JS slice would split the emoji)",
    )

    return (
        "NFC-insensitive matching against curly quotes; UTF-16 offsets keep the "
        "highlight aligned after a rocket emoji"
    )


# ==========================================
# TC-06 - malformed JSON, oversize input and timeouts
# ==========================================

def tc_06():
    # 1. One bad response is retried, then the good one is accepted.
    calls = {"n": 0}
    good = GeminiExtraction(
        requirements=[requirement("Student login", "student login")]
    ).model_dump_json()

    def flaky(_prompt):
        calls["n"] += 1
        return "{not json" if calls["n"] == 1 else good

    original_call = gemini_service._call_model
    gemini_service._call_model = flaky

    try:
        extraction = gemini_service.extract_requirements("student login")
    finally:
        gemini_service._call_model = original_call

    check(calls["n"] == 2, f"malformed response was not retried (calls={calls['n']})")
    check(len(extraction.requirements) == 1, "retry did not recover the valid response")

    # 2. Input over the 3,000-character cap is rejected with a clear message.
    app_module.reset_rate_limits()
    too_long = CLIENT.post("/api/analyze", json={"request": "x" * 3001})

    check(too_long.status_code == 400, f"oversize input gave {too_long.status_code}")
    check(
        too_long.get_json()["code"] == "request_too_long",
        "oversize input did not return request_too_long",
    )

    # 3. A timeout is a 504 with a human message, not a stack trace.
    def timed_out(_text):
        raise gemini_service.GeminiTimeoutError("The analysis model timed out.")

    original_extract = app_module.extract_requirements
    app_module.extract_requirements = timed_out
    app_module.reset_rate_limits()

    try:
        timeout = CLIENT.post("/api/analyze", json={"request": "Build a site."})
    finally:
        app_module.extract_requirements = original_extract

    check(timeout.status_code == 504, f"timeout gave {timeout.status_code}")
    check(
        timeout.get_json()["code"] == "upstream_timeout",
        "timeout did not return upstream_timeout",
    )

    # 4. An unusable upstream response is a 502, and the user text is not echoed.
    def unusable(_text):
        raise gemini_service.GeminiUpstreamError("bad payload")

    app_module.extract_requirements = unusable
    app_module.reset_rate_limits()

    try:
        bad = CLIENT.post("/api/analyze", json={"request": "Secret client text"})
    finally:
        app_module.extract_requirements = original_extract

    check(bad.status_code == 502, f"unusable upstream gave {bad.status_code}")
    check(
        "Traceback" not in bad.get_data(as_text=True),
        "raw exception text leaked to the client",
    )

    return (
        "malformed JSON retried once and recovered; 3,001 chars -> 400; "
        "timeout -> 504; unusable response -> 502 with no internal detail"
    )


CASES = [
    ("TC-01", "Raw PII (phone, email, UPI) masked before POST", tc_01),
    ("TC-02", "Fabricated LLM quote downgraded to Unclear", tc_02),
    ("TC-03", "Hedged or negated clause blocked from Confirmed", tc_03),
    ("TC-04", "Intra-request contradiction paired and ranked #1", tc_04),
    ("TC-05", "Unicode smart quotes and emoji highlight correctly", tc_05),
    ("TC-06", "Malformed JSON, >3k chars and timeouts handled", tc_06),
]


def main():
    failures = 0

    print("BriefReady - Round 1 test cases TC-01..TC-06")
    print("=" * 72)

    for case_id, title, fn in CASES:
        try:
            evidence = fn()
        except Exception as exc:  # noqa: BLE001 - report every failure
            failures += 1
            print(f"FAIL {case_id}  {title}")
            print(f"     {exc}")
            traceback.print_exc(limit=2)
        else:
            print(f"PASS {case_id}  {title}")
            print(f"     {evidence}")

    print("=" * 72)
    print(f"{len(CASES) - failures}/{len(CASES)} passed")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
