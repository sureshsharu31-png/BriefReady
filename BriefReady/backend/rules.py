"""Access to dependencies.json.

One file drives risk tiers, client-question tiers, vague wording, conflict
rules and item limits, so behaviour can be tuned without touching code.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

RULES_FILE = Path(__file__).parent / "dependencies.json"

DEFAULT_LIMITS = {
    "max_requirements": 40,
    "max_missing": 25,
    "max_dod": 20,
}


@lru_cache(maxsize=1)
def load_rules():
    """Load and validate the rules file (cached for the process)."""

    with open(RULES_FILE, "r", encoding="utf-8") as file:
        rules = json.load(file)

    rules.setdefault("risk_tiers", {"high": [], "medium": [], "low": []})
    rules.setdefault("question_tiers", [])
    rules.setdefault("vague_terms", [])
    rules.setdefault("conflict_rules", [])

    limits = dict(DEFAULT_LIMITS)
    limits.update(rules.get("limits") or {})
    rules["limits"] = limits

    return rules


def keyword_matches(text, keywords):
    """Return the first keyword that appears as a whole word in text.

    Word-boundary matching (not plain substring search) is deliberate: the old
    substring check matched "ip" inside "shipping" and "ui" inside
    "requirements", which sent items to the wrong tier.
    """

    if not isinstance(text, str) or not text.strip():
        return None

    lowered = text.lower()

    for keyword in keywords or []:
        if not isinstance(keyword, str) or not keyword.strip():
            continue

        pattern = r"(?<!\w)" + re.escape(keyword.lower()) + r"(?!\w)"

        if re.search(pattern, lowered):
            return keyword

    return None


def find_vague_terms(text):
    """Return the vague terms present in text (for demotion to Unclear)."""

    rules = load_rules()
    lowered = text.lower() if isinstance(text, str) else ""

    found = []

    for term in rules["vague_terms"]:
        if not isinstance(term, str) or not term.strip():
            continue

        pattern = r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)"

        if re.search(pattern, lowered):
            found.append(term)

    return found
