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
    ProposedBlocker,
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

def find_quote_span(original_text, quote, context=""):
    """Locate quote in original_text and return a UTF-16 span.

    Matching ignores case and quote style. When a phrase appears more than
    once, the occurrence whose surroundings share the most words with the
    extracted item wins, so a second mention of "login page" is not highlighted
    at the first mention. Returns None when the quote is absent, which is what
    marks an AI claim as unverified.
    """

    if not isinstance(original_text, str) or not isinstance(quote, str):
        return None

    normalized_quote = normalize_with_map(quote)[0].strip(" ")

    if not normalized_quote:
        return None

    normalized_text, spans = normalize_with_map(original_text)

    starts = []
    search_from = 0

    while True:
        found = normalized_text.find(normalized_quote, search_from)

        if found == -1:
            break

        starts.append(found)
        search_from = found + 1

    if not starts:
        return None

    start = starts[0]

    if len(starts) > 1 and context:
        context_words = _content_words(context)
        best_score = -1.0

        for candidate in starts:
            quote_end = candidate + len(normalized_quote)
            score = 0.0

            # Words nearer this occurrence count for more, so a mention next to
            # "SSO" beats an identical phrase earlier in the request.
            for word in context_words:
                position = normalized_text.find(word)

                while position != -1:
                    if candidate <= position < quote_end:
                        distance = 0
                    else:
                        distance = min(
                            abs(position - candidate),
                            abs(position - quote_end),
                        )

                    score += 1.0 / (1 + distance)
                    position = normalized_text.find(word, position + 1)

            if score > best_score:
                best_score = score
                start = candidate

    end = start + len(normalized_quote)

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

    A single requirement can also contradict itself ("Use MySQL and
    PostgreSQL"), so each quote is checked against the rules on its own as
    well as against the other quotes.
    """

    rules = rules or load_rules()

    conflicts = []

    for rule in rules.get("conflict_rules", []):
        groups = rule.get("groups", [])

        for first_index in range(len(requirements)):
            first = requirements[first_index]

            if first.kind == "excluded":
                continue

            # "We do not need a mobile app" is not an instruction to build one,
            # so it cannot contradict a web-only requirement.
            if analyze_clause(first.source_quote) == "negated":
                continue

            own_hits = _matched_groups(first.source_quote, rule)

            if len(own_hits) >= 2:
                conflicts.append(
                    {
                        "rule_id": rule.get("id", "conflict"),
                        "label": rule.get("label", "requirement"),
                        "indexes": (first_index, first_index),
                        "values": (
                            groups[own_hits[0]].get("label", ""),
                            groups[own_hits[1]].get("label", ""),
                        ),
                        "items": (first.item, first.item),
                        "self": True,
                    }
                )

            first_hits = own_hits

            if not first_hits:
                continue

            for second_index in range(
                first_index + 1, len(requirements)
            ):
                second = requirements[second_index]

                if second.kind == "excluded":
                    continue

                if analyze_clause(second.source_quote) == "negated":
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
# MISSING-INFORMATION COVERAGE
# ==========================================

# Fields that ask for a date, and the date shapes that answer them.
DATE_FIELDS = (
    "deadline",
    "timeline",
    "due date",
    "launch date",
    "delivery date",
    "completion date",
)

MONEY_FIELDS = ("budget", "cost", "price", "payment", "salary", "fee")
MONEY_EXPRESSION = re.compile(r"(?:₹|\brs\.?|\binr\b|\$|\b\d)", re.IGNORECASE)

DATE_EXPRESSION = re.compile(
    r"(?:\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?"
    r"|\b\d+\s*(?:day|days|week|weeks|month|months|year|years)\b"
    r"|\b(?:january|february|march|april|may|june|july|august|september"
    r"|october|november|december)\b"
    r"|\bq[1-4]\b)",
    re.IGNORECASE,
)


def field_is_answered(field, request_text):
    """True when the request already talks about the field we call missing.

    The model proposes the missing list; nothing else checks it. Without this,
    a request that states its deadline in days could still be told the deadline
    is missing, which is the same kind of invented fact as a fabricated quote.
    The check is deliberately conservative: any shared content word counts as
    covered, because a needless question is cheaper than a false gap.
    """

    lowered = str(field).lower()

    if any(term in lowered for term in DATE_FIELDS):
        return bool(DATE_EXPRESSION.search(request_text))

    shared = _content_words(field) & _content_words(request_text)

    if not shared:
        return False

    # A money word alone is not an answer: "the budget is limited" still has
    # no amount, so the question is still worth asking.
    if any(term in lowered for term in MONEY_FIELDS):
        return bool(MONEY_EXPRESSION.search(request_text))

    return True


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

        span = find_quote_span(original_text, quote, item)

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

            if conflict.get("self"):
                note = (
                    f"This sentence asks for both "
                    f"{conflict['values'][0]} and "
                    f"{conflict['values'][1]} for the "
                    f"{conflict['label']}. Confirm which one applies."
                )
            else:
                other_item = (
                    conflict["items"][1]
                    if conflict["items"][0] == item
                    else conflict["items"][0]
                )
                note = (
                    f"Conflicts with \"{other_item}\" on "
                    f"{conflict['label']}: "
                    f"{conflict['values'][0]} vs "
                    f"{conflict['values'][1]}."
                )

            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="conflict",
                    risk="high",
                    note=note,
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

        # The model proposes gaps; it cannot be trusted to spot that the
        # request already answered one.
        if field_is_answered(label, original_text):
            continue

        missing.append(
            MissingItem(
                field=label,
                status="To be confirmed",
                risk=classify_risk(label),
            )
        )

    missing = assess_missing_risks(missing)

    # ======================================
    # PROPOSED BLOCKERS (never confirmed scope)
    # ======================================

    # Round 1 promised that domain-specific blockers suggested by the model stay
    # "Proposed (Needs Approval)". The status is fixed by the schema, so nothing
    # here can promote one into the confirmed list.

    proposed_blockers = []
    seen_blockers = {item.field.lower() for item in missing}

    for raw in extraction.proposed_blockers:
        if len(proposed_blockers) >= limits["max_proposed_blockers"]:
            break

        label = " ".join(str(raw).split())

        if not label or label.lower() in seen_blockers:
            continue

        seen_blockers.add(label.lower())

        proposed_blockers.append(
            ProposedBlocker(
                item=label,
                reason=(
                    "Suggested for this kind of project; the client has not "
                    "stated it."
                ),
                risk=classify_risk(label),
            )
        )

    # When the model suggests none, use the curated domain rules instead. This
    # keeps the Round 1 promise that non-web projects still get proposed (never
    # confirmed) blockers, and makes the suggestion explainable without the AI.
    if not proposed_blockers:
        for domain in rules.get("domain_blockers", []):
            if not keyword_matches(
                original_text, domain.get("keywords", [])
            ):
                continue

            for raw in domain.get("blockers", []):
                if len(proposed_blockers) >= limits["max_proposed_blockers"]:
                    break

                label = " ".join(str(raw).split())

                if not label or label.lower() in seen_blockers:
                    continue

                seen_blockers.add(label.lower())

                proposed_blockers.append(
                    ProposedBlocker(
                        item=label,
                        reason=(
                            f"Common blocker for {domain['label']} "
                            "projects; the client has not stated it."
                        ),
                        risk=classify_risk(label),
                    )
                )

            break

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
        proposed_blockers=proposed_blockers,
        questions=questions,
    )
