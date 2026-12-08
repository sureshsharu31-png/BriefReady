from rules import load_rules
from risk_engine import assess_missing_risks, classify_risk
from schemas import MissingItem


def test_rules_file_drives_the_tiers():
    rules = load_rules()

    assert "deadline" in rules["risk_tiers"]["high"]
    assert rules["question_tiers"]
    assert rules["vague_terms"]
    assert rules["conflict_rules"]


def test_high_risk_keywords():
    assert classify_risk("Project deadline") == "high"
    assert classify_risk("Budget") == "high"


def test_low_risk_keywords():
    assert classify_risk("Visual design preference") == "low"


def test_unknown_fields_default_to_medium():
    assert classify_risk("Recipient mailing list") == "med"


def test_keywords_match_whole_words_only():
    """ "Shipping" must not be read as containing the short keyword "ip"."""

    assert classify_risk("Shipping address") == "med"


def test_items_are_sorted_high_risk_first():
    items = [
        MissingItem(field="Visual style", risk="low"),
        MissingItem(field="Project deadline", risk="low"),
        MissingItem(field="Database technology", risk="low"),
    ]

    results = assess_missing_risks(items)

    assert [item.risk for item in results] == ["high", "med", "low"]
    assert results[0].field == "Project deadline"
