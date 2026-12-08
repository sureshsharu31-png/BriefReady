#!/usr/bin/env python3
"""Smoke test for a running BriefReady API.

Usage:
    python scripts/smoke_test.py
    python scripts/smoke_test.py https://briefready-1-1xpt.onrender.com

Exits 0 only when every check passes. Uses only the standard library so it
can run on a laptop or in CI without installing anything.
"""

import json
import sys
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://briefready-1-1xpt.onrender.com"

SAMPLE_REQUEST = (
    "We need a simple student attendance website for a college department. "
    "Students should log in and see their attendance. Maybe teachers can "
    "export a report. It must use MySQL. Target launch is no later than "
    "30 days from now. Contact us at admin@example.com."
)

TIMEOUT_SECONDS = 90


def call(url, payload=None):
    data = None
    headers = {}

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=headers)

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read().decode("utf-8", "replace")
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail else ""))
    return condition


def main():
    base_url = (sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE_URL).rstrip("/")

    print(f"Smoke testing {base_url}\n")

    passed = True

    status, body = call(f"{base_url}/api/health")
    passed &= check("GET /api/health returns 200", status == 200, f"status={status}")

    if status == 200:
        try:
            health = json.loads(body)
            passed &= check(
                "health payload reports status=ok",
                health.get("status") == "ok",
                str(health),
            )
            # A stale deployment is the failure mode that matters most: the
            # code in the repository can be correct while the live service
            # still runs an older build.
            passed &= check(
                "deployment runs the current response schema",
                health.get("schema") == 2,
                f"schema={health.get('schema')}",
            )
            passed &= check(
                "health reports the configured model",
                bool(health.get("model")),
                f"model={health.get('model')}",
            )
        except json.JSONDecodeError:
            passed &= check("health payload is JSON", False, body[:120])

    status, body = call(f"{base_url}/api/analyze", {"request": ""})
    passed &= check("empty request rejected with 400", status == 400, f"status={status}")

    status, body = call(f"{base_url}/api/analyze", {"request": SAMPLE_REQUEST})
    passed &= check("analysis returns 200", status == 200, f"status={status}")

    if status == 200:
        try:
            payload = json.loads(body)
            analysis = payload.get("analysis") or {}
            passed &= check(
                "analysis contains the expected sections",
                all(
                    key in analysis
                    for key in (
                        "confirmed",
                        "unclear",
                        "missing",
                        "excluded",
                        "definition_of_done",
                        "questions",
                    )
                ),
                ", ".join(sorted(analysis)),
            )
            passed &= check(
                "email was masked before analysis",
                "[EMAIL_1]" in payload.get("original_request", ""),
                payload.get("original_request", "")[:80],
            )
            passed &= check(
                "masking summary is reported",
                isinstance(payload.get("masking", {}).get("total"), int),
                str(payload.get("masking")),
            )
            passed &= check(
                "questions use the priority contract",
                all(
                    isinstance(question.get("priority"), int)
                    for question in analysis.get("questions", [])
                ),
                f"{len(analysis.get('questions', []))} question(s)",
            )
            vague = [
                item.get("item", "")
                for item in analysis.get("confirmed", [])
                if "simple"
                in (item.get("item", "") + item.get("source_quote", "")).lower()
            ]
            passed &= check(
                "vague wording is not confirmed",
                not vague,
                f"confirmed despite vague wording: {vague[0][:80]}" if vague else "",
            )
            passed &= check(
                "no raw exception text in response",
                "Traceback" not in body,
            )
        except json.JSONDecodeError:
            passed &= check("analysis payload is JSON", False, body[:120])
    else:
        print(f"       response: {body[:200]}")

    print()

    if passed:
        print("All smoke checks passed.")
        return 0

    print("Smoke checks failed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
