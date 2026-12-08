"""Risk scoring for missing information.

Tiers come from dependencies.json (risk_tiers) and are matched on whole words.
"""

from rules import keyword_matches, load_rules

RISK_ORDER = {"high": 0, "med": 1, "low": 2}

DEFAULT_RISK = "med"


def classify_risk(text):
    """Return "high", "med" or "low" for a piece of text."""

    tiers = load_rules()["risk_tiers"]

    if keyword_matches(text, tiers.get("high", [])):
        return "high"

    if keyword_matches(text, tiers.get("medium", [])):
        return "med"

    if keyword_matches(text, tiers.get("low", [])):
        return "low"

    return DEFAULT_RISK


def assess_missing_risks(missing_items):
    """Assign risk from the rules file and sort high risk first."""

    for item in missing_items:
        item.risk = classify_risk(item.field)

    return sorted(
        missing_items,
        key=lambda item: RISK_ORDER.get(item.risk, 1),
    )
