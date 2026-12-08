import pytest

from clause_guard import (
    analyze_clause,
    negated_fragment,
    split_partial_negation,
)


@pytest.mark.parametrize(
    "text",
    [
        "Do not include social login",
        "No social login",
        "We don't need a blog",
        "The site must never show ads",
        "Exclude PDF export",
        "We cannot support IE11",
        "We can’t support IE11",  # curly apostrophe
        "a blog is out of scope",
    ],
)
def test_exclusions_are_detected(text):
    assert analyze_clause(text) == "negated"


@pytest.mark.parametrize(
    "text",
    [
        "Complete the build no later than 30 days from now",
        "Deliver it not later than March",
        "Keep it to no more than 5 pages",
        "Support at least 100 users",
        "Not only mobile but desktop too",
    ],
)
def test_value_constraints_are_not_exclusions(text):
    """ "no later than" states a limit, it does not rule something out."""

    assert analyze_clause(text) == "clear"


@pytest.mark.parametrize(
    "text",
    [
        "Maybe add a payment gateway",
        "I might want analytics",
        "If possible, add dark mode",
        "A blog would be nice to have",
    ],
)
def test_hedged_wording(text):
    assert analyze_clause(text) == "hedged"


@pytest.mark.parametrize(
    "text",
    [
        "We can add a blog later",
        "Add analytics in phase 2",
        "Phase two can include a shop page",
        "We will consider dark mode down the line",
        "A customer portal is a future release",
        "Add payments after launch",
        "That is deferred for now",
    ],
)
def test_deferred_work_is_hedged_not_confirmed(text):
    """Work pushed to a later delivery is not confirmed scope."""

    assert analyze_clause(text) == "hedged"


def test_deadline_exception_is_still_not_a_deferral():
    """\"no later than 30 days\" is the opposite of deferral."""

    assert analyze_clause("Complete it no later than 30 days") == "clear"


def test_comma_not_is_a_partial_negation():
    text = "Use Tailwind for styling, not Bootstrap"

    assert analyze_clause(text) == "partial"
    assert negated_fragment(text) == "bootstrap"

    primary, rejected = split_partial_negation(text)

    assert "tailwind" in primary
    assert rejected == "bootstrap"


def test_comma_not_does_not_exclude_the_whole_sentence():
    assert analyze_clause("Use Tailwind, not Bootstrap") != "negated"


def test_plain_requirements_are_clear():
    assert analyze_clause("The site must include student login") == "clear"


def test_empty_input_is_unclear():
    assert analyze_clause("") == "unclear"
    assert analyze_clause("   ") == "unclear"
    assert analyze_clause(None) == "unclear"


def test_negation_wins_over_hedging():
    assert analyze_clause("Maybe don't add a blog") == "negated"
