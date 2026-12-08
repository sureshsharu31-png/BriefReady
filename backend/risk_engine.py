
import json
from pathlib import Path


DEPENDENCIES_FILE = Path(__file__).resolve().parent / "dependencies.json"


def load_dependencies():
    with open(DEPENDENCIES_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def assess_missing_risks(missing_items):
    """
    Assign risk levels using existing risk rules
    and dependency categories.
    """

    dependencies = load_dependencies()

    high_risk_keywords = [
        "scope", "feature", "functionality", "deliverable",
        "deadline", "timeline", "budget", "cost",
        "purpose", "objective", "payment", "gateway",
        "integration", "third-party", "security",
        "authentication", "critical", "compliance"
    ]

    medium_risk_keywords = [
        "database", "hosting", "deployment",
        "user role", "content", "ownership",
        "technology", "framework"
    ]

    low_risk_keywords = [
        "colour", "color", "font", "visual",
        "ui preference", "design preference", "style"
    ]

    # Map dependency categories to risk levels.
    category_risks = {
        "Scope": "high",
        "Timeline": "high",
        "Budget": "high",
        "Content Ownership": "med",
        "Visual Preferences": "low"
    }

    for item in missing_items:
        field = item.field.lower()

        if any(word in field for word in high_risk_keywords):
            item.risk = "high"

        elif any(word in field for word in medium_risk_keywords):
            item.risk = "med"

        elif any(word in field for word in low_risk_keywords):
            item.risk = "low"

        else:
            item.risk = "med"

            for category, details in dependencies.items():
                keywords = [word.lower() for word in details["keywords"]]

                if any(word in field for word in keywords):
                    item.risk = category_risks.get(category, "med")
                    break

    risk_order = {
        "high": 0,
        "med": 1,
        "low": 2
    }

    return sorted(
        missing_items,
        key=lambda item: risk_order[item.risk]
    )
