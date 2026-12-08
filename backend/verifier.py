"""Verification engine.

Every AI claim is checked against the client's own words before it can appear
in the Confirmed list. Nothing here trusts the model's own labels.
"""

import re
import unicodedata
from collections import defaultdict

from clause_guard import analyze_clause, negated_fragment
from question_engine import generate_questions
from risk_engine import assess_missing_risks, classify_risk
from rules import find_vague_terms, keyword_matches, load_rules

from schemas import (
    BriefResponse,
    ConfirmedItem,
    DefinitionOfDone,
    ExcludedItem,
    GeminiExtraction,
    MissingItem,
    UnclearItem,
)

# ==========================================
# TEXT NORMALIZATION
# ==========================================

QUOTE_FOLD = {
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
    "\u00ab": '"',
    "\u00bb": '"',
    "\u2010": "-",
    "\u2011": "-",
    "\u2012": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u2015": "-",
}

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "must", "will",
    "should", "have", "has", "are", "was", "were", "our", "your", "their",
    "using", "use", "needs", "need", "required", "require", "app", "site",
}


def _fold(char):
    """Case-insensitive, quote-insensitive form of a single character."""

    return QUOTE_FOLD.get(char, char).casefold()


def normalize_with_map(text):
    """Normalize text for matching and keep a map back to original offsets.

    Returns (normalized_text, spans) where spans[i] is the (start, end) code
    point range in the original text that produced normalized_text[i].
    """

    normalized = []
    spans = []

    i = 0
    length = len(text)

    while i < length:
        start = i
        cluster = text[i]
        i += 1

        while i < length and unicodedata.combining(text[i]):
            cluster += text[i]
            i += 1

        for char in unicodedata.normalize("NFC", cluster):
            for folded in _fold(char):
                if folded.isspace():
                    if normalized and normalized[-1] == " ":
                        spans[-1] = (spans[-1][0], i)
                    else:
                        normalized.append(" ")
                        spans.append((start, i))
                else:
                    normalized.append(folded)
                    spans.append((start, i))

    return "".join(normalized), spans


def _utf16_units(text):
    return len(text.encode("utf-16-le")) // 2


def to_utf16_span(text, start, end):
    """Convert code point offsets to UTF-16 code unit offsets."""

    return (_utf16_units(text[:start]), _utf16_units(text[:end]))


# ==========================================
# EVIDENCE QUOTE MATCHING
# ==========================================

def find_quote_span(original_text, quote):
    """Locate quote in original_text and return a UTF-16 span.

    Matching ignores case and quote style, and tolerates repeated phrases by
    taking the first occurrence. Returns None when the quote is absent, which
    is what marks an AI claim as unverified.
    """

    if not isinstance(original_text, str) or not isinstance(quote, str):
        return None

    normalized_quote = normalize_with_map(quote)[0].strip(" ")

    if not normalized_quote:
        return None

    normalized_text, spans = normalize_with_map(original_text)

    match = re.search(re.escape(normalized_quote), normalized_text)

    if match is None:
        return None

    start = match.start()
    end = match.end()

    original_start = spans[start][0]
    original_end = spans[end - 1][1]

    return to_utf16_span(original_text, original_start, original_end)


# ==========================================
# CONTENT WORD HELPERS
# ==========================================

def _content_words(text):
    return {
        word
        for word in re.findall(r"[a-z0-9']+", str(text).lower())
        if len(word) > 2 and word not in STOPWORDS
    }


def _mentions_rejected_fragment(item, fragment):
    """True when the extracted item is the thing the client rejected."""

    fragment_words = _content_words(fragment)

    if not fragment_words:
        return False

    return bool(_content_words(item) & fragment_words)


# ==========================================
# CONFLICT DETECTION
# ==========================================

def _matched_groups(text, rule):
    """Indexes of the rule's option groups mentioned in text."""

    hits = []

    for position, group in enumerate(rule.get("groups", [])):
        if keyword_matches(text, group.get("terms", [])):
            hits.append(position)

    return hits


def detect_conflicts(requirements, rules=None):
    """Find requirements that state mutually exclusive choices.

    Excluded items are never compared: "do not use MySQL" plus "use
    PostgreSQL" is agreement, not a conflict.
    """

    rules = rules or load_rules()

    conflicts = []

    for rule in rules.get("conflict_rules", []):
        groups = rule.get("groups", [])

        for first_index in range(len(requirements)):
            first = requirements[first_index]

            if first.kind == "excluded":
                continue

            first_hits = _matched_groups(first.source_quote, rule)

            if not first_hits:
                continue

            for second_index in range(
                first_index + 1, len(requirements)
            ):
                second = requirements[second_index]

                if second.kind == "excluded":
                    continue

                second_hits = _matched_groups(
                    second.source_quote, rule
                )

                if not second_hits:
                    continue

                if set(first_hits).isdisjoint(second_hits):
                    conflicts.append(
                        {
                            "rule_id": rule.get("id", "conflict"),
                            "label": rule.get("label", "requirement"),
                            "indexes": (first_index, second_index),
                            "values": (
                                groups[first_hits[0]].get("label", ""),
                                groups[second_hits[0]].get("label", ""),
                            ),
                            "items": (first.item, second.item),
                        }
                    )

    return conflicts


# ==========================================
# MAIN VERIFICATION ENGINE
# ==========================================

def verify_extraction(
    original_text: str,
    extraction: GeminiExtraction
) -> BriefResponse:

    rules = load_rules()
    limits = rules["limits"]

    requirements = extraction.requirements[
        : limits["max_requirements"]
    ]

    conflicts = detect_conflicts(requirements, rules)

    conflicts_by_index = defaultdict(list)

    for conflict in conflicts:
        for index in conflict["indexes"]:
            conflicts_by_index[index].append(conflict)

    confirmed = []
    unclear = []
    excluded = []

    for index, requirement in enumerate(requirements):

        item = requirement.item
        quote = requirement.source_quote
        kind = requirement.kind

        span = find_quote_span(original_text, quote)

        # ---- 1. Evidence is mandatory for every kind of claim ----
        # This is what blocks fabricated quotes and fabricated exclusions.
        if span is None:
            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=(0, 0),
                    status="unverified",
                    risk="high",
                    note=(
                        "This wording does not appear in the client "
                        "request, so it cannot be confirmed."
                    ),
                )
            )
            continue

        # ---- 2. Conflicts need a human decision ----
        if index in conflicts_by_index:
            conflict = conflicts_by_index[index][0]
            other_item = (
                conflict["items"][1]
                if conflict["items"][0] == item
                else conflict["items"][0]
            )

            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="conflict",
                    risk="high",
                    note=(
                        f"Conflicts with \"{other_item}\" on "
                        f"{conflict['label']}: "
                        f"{conflict['values'][0]} vs "
                        f"{conflict['values'][1]}."
                    ),
                )
            )
            continue

        clause_status = analyze_clause(quote)

        # ---- 3. Exclusions must survive the clause guard ----
        if kind == "excluded":
            if clause_status == "negated":
                excluded.append(
                    ExcludedItem(
                        item=item,
                        source_quote=quote,
                        reason="The quote contains explicit negative wording.",
                    )
                )
            elif clause_status == "hedged":
                unclear.append(
                    UnclearItem(
                        item=item,
                        source_quote=quote,
                        span=span,
                        status="downgraded_hedged",
                        risk=classify_risk(item),
                        note=(
                            "Presented as an exclusion but the wording is "
                            "not definite."
                        ),
                    )
                )
            else:
                # Gemini claims an exclusion the text does not support.
                unclear.append(
                    UnclearItem(
                        item=item,
                        source_quote=quote,
                        span=span,
                        status="guard_disagreement",
                        risk="high",
                        note=(
                            "The AI read this as out of scope, but the "
                            "client's wording does not exclude anything. "
                            "Confirm with the client."
                        ),
                    )
                )
            continue

        # ---- 4. Guard and model must agree before anything is confirmed ----

        # The client rejected this, so it must not become a requirement.
        if clause_status == "negated":
            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="guard_disagreement",
                    risk="high",
                    note=(
                        "The client's wording rejects this, but the AI "
                        "extracted it as a requirement. Confirm which "
                        "is intended."
                    ),
                )
            )
            continue

        if clause_status == "hedged":
            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="downgraded_hedged",
                    risk=classify_risk(item),
                    note="The client worded this as uncertain or optional.",
                )
            )
            continue

        # "X, not Y": only the rejected fragment is out of scope.
        if clause_status == "partial":
            rejected = negated_fragment(quote)

            if _mentions_rejected_fragment(item, rejected):
                unclear.append(
                    UnclearItem(
                        item=item,
                        source_quote=quote,
                        span=span,
                        status="negated_fragment",
                        risk="high",
                        note=(
                            f"The client explicitly rejected "
                            f"\"{rejected}\" in this sentence."
                        ),
                    )
                )
                continue

        # The model itself flagged it as unclear.
        if kind == "unclear":
            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="downgraded_hedged",
                    risk=classify_risk(item),
                    note="The AI marked this as unclear.",
                )
            )
            continue

        # ---- 5. Vague wording is never Confirmed ----
        vague_terms = find_vague_terms(f"{item} {quote}")

        if vague_terms:
            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="downgraded_vague",
                    risk=classify_risk(item),
                    vague_terms=vague_terms,
                    note=(
                        "Vague wording ("
                        + ", ".join(vague_terms)
                        + ") needs a measurable definition."
                    ),
                )
            )
            continue

        confirmed.append(
            ConfirmedItem(
                item=item,
                source_quote=quote,
                span=span,
            )
        )

    # ======================================
    # MISSING INFORMATION
    # ======================================

    missing = []
    seen_fields = set()

    for field in extraction.missing[: limits["max_missing"]]:
        label = " ".join(str(field).split())

        if not label or label.lower() in seen_fields:
            continue

        seen_fields.add(label.lower())

        missing.append(
            MissingItem(
                field=label,
                status="To be confirmed",
                risk=classify_risk(label),
            )
        )

    missing = assess_missing_risks(missing)

    # ======================================
    # DEFINITION OF DONE (confirmed vs proposed)
    # ======================================

    definition_of_done = [
        DefinitionOfDone(criterion=entry.item, status="Confirmed")
        for entry in confirmed
    ]

    for criterion in extraction.proposed_dod[: limits["max_dod"]]:
        text = " ".join(str(criterion).split())

        if not text:
            continue

        definition_of_done.append(
            DefinitionOfDone(
                criterion=text,
                status="Proposed (Needs Approval)",
            )
        )

    # ======================================
    # CLIENT QUESTIONS
    # ======================================

    questions = generate_questions(
        unclear=unclear,
        missing=missing,
        excluded=excluded,
        conflicts=conflicts,
    )

    return BriefResponse(
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        excluded=excluded,
        definition_of_done=definition_of_done,
        questions=questions,
    )
