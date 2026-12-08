"""Clause-level reading of a single quoted requirement.

The guard answers one question: does this clause read as a requirement, a
hedge, an exclusion, or a mixed clause such as "Use Tailwind, not Bootstrap"?
It never decides that something is Confirmed - the verifier does that.
"""

import re
import unicodedata

# Curly apostrophes and quotes are folded to ASCII before any pattern runs, so
# "can’t" and "can't" behave the same.
PUNCTUATION_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u2032": "'",
        "\u02bc": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u2033": '"',
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
    }
)

HEDGE_PATTERNS = [
    r"\bmaybe\b",
    r"\bmight\b",
    r"\bcould\b",
    r"\bpossibly\b",
    r"\bprobably\b",
    r"\bperhaps\b",
    r"\bif possible\b",
    r"\bas needed\b",
    r"\bif time permits\b",
    r"\bnice to have\b",
    r"\bwould like\b",
    r"\bwe think\b",
    r"\bi think\b",
    r"\bnot sure\b",
    r"\bsort of\b",
    r"\bkind of\b",
    r"\bsome\b",
    r"\beventually\b",
    r"\btbd\b",
    r"\bconsider\b",
    # Deferral: the client wants it, but not in this delivery. Deferred work is
    # not confirmed scope, so it is held out with the other uncertain wording.
    r"\blater\b",
    r"\bdown the line\b",
    r"\bafter launch\b",
    r"\bpost-launch\b",
    r"\bin the future\b",
    r"\bfuture release\b",
    r"\bnext version\b",
    r"\bphase (?:2|two)\b",
    r"\bdefer(?:red)?\b",
    r"\bnot now\b",
]

NEGATION_PATTERNS = [
    r"\bnot\b",
    r"\bno\b",
    r"\bnever\b",
    r"\bwithout\b",
    r"\bcannot\b",
    r"\bcan not\b",
    r"\bcan't\b",
    r"\bdon't\b",
    r"\bdoesn't\b",
    r"\bdidn't\b",
    r"\bwon't\b",
    r"\bwouldn't\b",
    r"\bshouldn't\b",
    r"\bisn't\b",
    r"\baren't\b",
    r"\bexclude\b",
    r"\bexcluded\b",
    r"\bexcluding\b",
    r"\bomit\b",
    r"\bavoid\b",
    r"\bout of scope\b",
]

# Phrases that constrain a value instead of excluding a feature.
# "no later than 30 days" is a deadline, not an exclusion.
NEGATION_EXCEPTIONS = [
    r"\bnot only\b",
    r"\bno later than\b",
    r"\bnot later than\b",
    r"\bno more than\b",
    r"\bnot more than\b",
    r"\bno fewer than\b",
    r"\bno less than\b",
    r"\bnot less than\b",
    r"\bno earlier than\b",
    r"\bif not\b",
]

# "Use Tailwind, not Bootstrap" - the negation belongs to the final fragment,
# not to the whole sentence.
PARTIAL_NEGATION_PATTERN = re.compile(r",\s*not\s+([^,.;!?]+)")


def normalize_text(text):
    """Lowercase, fold punctuation and collapse whitespace."""

    text = unicodedata.normalize("NFKC", str(text))
    text = text.translate(PUNCTUATION_MAP)

    return " ".join(text.lower().split())


def _strip_exceptions(text):
    for exception in NEGATION_EXCEPTIONS:
        text = re.sub(exception, " ", text)

    return text


def _has_negation(text):
    return any(
        re.search(pattern, text) for pattern in NEGATION_PATTERNS
    )


def _has_hedging(text):
    return any(
        re.search(pattern, text) for pattern in HEDGE_PATTERNS
    )


def split_partial_negation(text):
    """Split "X, not Y" into ("X", "Y").

    Returns ("<normalized text>", "") when there is no such clause.
    """

    normalized = normalize_text(text)

    match = PARTIAL_NEGATION_PATTERN.search(normalized)

    if not match:
        return normalized, ""

    primary = normalized[: match.start()] + " " + normalized[match.end() :]

    return primary.strip(), match.group(1).strip()


def negated_fragment(text):
    """Return the rejected fragment of an "X, not Y" clause, or ""."""

    return split_partial_negation(text)[1]


def analyze_clause(text):
    """Classify a requirement clause.

    Returns:
        "negated" - explicitly rejected or prohibited.
        "hedged"  - uncertain or optional.
        "partial" - "X, not Y"; the sentence is not wholly negated.
        "clear"   - no detected uncertainty or negation.
        "unclear" - empty or non-text input.
    """

    if not isinstance(text, str) or not text.strip():
        return "unclear"

    primary, rejected = split_partial_negation(text)
    primary = _strip_exceptions(primary)

    if _has_negation(primary):
        return "negated"

    if _has_hedging(primary):
        return "hedged"

    if rejected:
        return "partial"

    return "clear"
