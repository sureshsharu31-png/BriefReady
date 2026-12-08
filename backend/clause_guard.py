import re


HEDGE_PATTERNS = [
    r"\bmaybe\b",
    r"\bmight\b",
    r"\bcould\b",
    r"\bpossibly\b",
    r"\bprobably\b",
    r"\bperhaps\b",
    r"\bif possible\b",
    r"\bas needed\b",
    r"\bsome\b",
    r"\beventually\b",
    r"\bwould like\b",
    r"\bi think\b",
    r"\bconsider\b",
]

NEGATION_PATTERNS = [
    r"\bnot\b",
    r"\bno\b",
    r"\bwithout\b",
    r"\bdon't\b",
    r"\bdoesn't\b",
    r"\bdidn't\b",
    r"\bwon't\b",
    r"\bnever\b",
    r"\bexclude\b",
    r"\bexcluded\b",
    r"\bavoid\b",
]

# These phrases should not automatically be treated as negation.
NEGATION_EXCEPTIONS = [
    r"\bnot only\b",
]


def normalize_text(text):
    return " ".join(text.lower().split())


def has_hedging(text):
    text = normalize_text(text)

    return any(
        re.search(pattern, text)
        for pattern in HEDGE_PATTERNS
    )


def has_negation(text):
    text = normalize_text(text)

    for exception in NEGATION_EXCEPTIONS:
        text = re.sub(exception, "", text)

    return any(
        re.search(pattern, text)
        for pattern in NEGATION_PATTERNS
    )


def analyze_clause(text):
    """
    Classify a requirement clause.

    Returns:
        negated: Explicitly rejected or prohibited.
        hedged: Uncertain or optional.
        clear: No detected uncertainty or negation.
    """

    if not isinstance(text, str) or not text.strip():
        return "unclear"

    if has_negation(text):
        return "negated"

    if has_hedging(text):
        return "hedged"

    return "clear"