
import json
from pathlib import Path

RULES_FILE = Path(__file__).parent / "dependencies.json"


def load_risk_rules():
    """Load risk keywords from dependencies.json."""

    with open(RULES_FILE, "r", encoding="utf-8") as file:
        rules = json.load(file)

    return rules


def assess_missing_risks(missing_items):
    """
    Assign risk levels using dependency rules.
    """

    rules = load_risk_rules()

    for item in missing_items:
        field = item.field.lower()

        if any(word in field for word in rules["high"]):
            item.risk = "high"

        elif any(word in field for word in rules["medium"]):
            item.risk = "med"

        elif any(word in field for word in rules["low"]):
            item.risk = "low"

        else:
            item.risk = "med"

    risk_order = {
        "high": 0,
        "med": 1,
        "low": 2
    }

    return sorted(
        missing_items,
        key=lambda item: risk_order[item.risk]
    )
