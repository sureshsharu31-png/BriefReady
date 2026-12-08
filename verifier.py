
import re
import unicodedata

from clause_guard import analyze_clause
from question_engine import generate_questions
from risk_engine import assess_missing_risks

from schemas import (
    GeminiExtraction,
    BriefResponse,
    ConfirmedItem,
    UnclearItem,
    MissingItem,
    ExcludedItem,
    DefinitionOfDone,
)


# ==========================================
# TEXT ANALYSIS PATTERNS
# ==========================================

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
]

NEGATION_PATTERNS = [
    r"\bno\b",
    r"\bnot\b",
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


# ==========================================
# UNICODE NORMALIZATION
# ==========================================

def normalize_with_map(text):
    """
    Normalize Unicode to NFC and collapse whitespace.

    Each normalized character keeps its corresponding
    original character positions.
    """

    normalized = []
    position_map = []

    i = 0

    while i < len(text):
        start = i
        cluster = text[i]
        i += 1

        while (
            i < len(text)
            and unicodedata.combining(text[i])
        ):
            cluster += text[i]
            i += 1

        normalized_cluster = unicodedata.normalize(
            "NFC", cluster
        )

        for char in normalized_cluster:
            if char.isspace():

                if normalized and normalized[-1] == " ":
                    position_map[-1] = (
                        position_map[-1][0],
                        i
                    )
                else:
                    normalized.append(" ")
                    position_map.append((start, i))

            else:
                normalized.append(char)
                position_map.append((start, i))

    return "".join(normalized), position_map


# ==========================================
# EVIDENCE QUOTE MATCHING
# ==========================================

def find_quote_span(original_text, quote):
    """
    Find an exact normalized quote and return
    its original text offsets.

    Returns None if no unique match exists.
    """

    normalized_text, position_map = normalize_with_map(
        original_text
    )

    normalized_quote, _ = normalize_with_map(quote)

    if not normalized_quote.strip():
        return None

    matches = [
        match.start()
        for match in re.finditer(
            re.escape(normalized_quote),
            normalized_text
        )
    ]

    # Repeated quotes are treated as ambiguous.
    if len(matches) != 1:
        return None

    start = matches[0]
    end = start + len(normalized_quote)

    original_start = position_map[start][0]
    original_end = position_map[end - 1][1]

    return original_start, original_end


# ==========================================
# PATTERN CHECKING
# ==========================================

def contains_pattern(text, patterns):
    text = text.lower()

    return any(
        re.search(pattern, text)
        for pattern in patterns
    )


# ==========================================
# RISK CLASSIFICATION
# ==========================================

def get_risk(kind):
    if kind == "unclear":
        return "high"

    return "med"


# ==========================================
# CONTRADICTION DETECTION
# ==========================================

def detect_contradictions(requirements):
    """
    Detect conflicting database choices in extracted
    requirements.

    Returns indexes of requirements involved in conflicts.
    """

    database_options = [
        "mysql",
        "postgresql",
        "postgres",
        "sqlite",
        "mongodb",
        "oracle",
    ]

    conflicts = set()

    for i in range(len(requirements)):

        first_quote = requirements[i].source_quote.lower()

        first_options = {
            option
            for option in database_options
            if re.search(
                r"\b" + re.escape(option) + r"\b",
                first_quote
            )
        }

        if not first_options:
            continue

        for j in range(i + 1, len(requirements)):

            second_quote = requirements[j].source_quote.lower()

            second_options = {
                option
                for option in database_options
                if re.search(
                    r"\b" + re.escape(option) + r"\b",
                    second_quote
                )
            }

            if first_options and second_options:
                if first_options.isdisjoint(second_options):
                    conflicts.add(i)
                    conflicts.add(j)

    return conflicts


# ==========================================
# MAIN VERIFICATION ENGINE
# ==========================================

def verify_extraction(
    original_text: str,
    extraction: GeminiExtraction
) -> BriefResponse:

    confirmed = []
    unclear = []
    excluded = []
    missing = []
    definition_of_done = []

    # Identify conflicting requirements.
    conflict_indexes = detect_contradictions(
        extraction.requirements
    )

    # Verify every extracted requirement.
    for index, requirement in enumerate(
        extraction.requirements
    ):

        item = requirement.item
        quote = requirement.source_quote
        kind = requirement.kind

        span = find_quote_span(original_text, quote)

        # Conflicting requirements need clarification.
        if index in conflict_indexes and span is not None:

            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="conflict",
                    risk="high"
                )
            )

            continue

        # Explicit exclusions must never become confirmed.
        if kind == "excluded":

            excluded.append(
                ExcludedItem(
                    item=item,
                    source_quote=quote
                )
            )

            continue

        # Unsupported AI-generated claims are downgraded.
        if span is None:

            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=(0, 0),
                    status="unverified",
                    risk="high"
                )
            )

            continue

        # Check the original supporting clause.
        clause_status = analyze_clause(quote)

        # Explicitly negated requirements are excluded.
        if clause_status == "negated":

            excluded.append(
                ExcludedItem(
                    item=item,
                    source_quote=quote
                )
            )

            continue

        # Uncertain requirements are downgraded.
        if clause_status == "hedged" or kind == "unclear":

            unclear.append(
                UnclearItem(
                    item=item,
                    source_quote=quote,
                    span=span,
                    status="downgraded_hedged",
                    risk=get_risk(kind)
                )
            )

            continue

        # Only evidence-backed requirements are confirmed.
        confirmed.append(
            ConfirmedItem(
                item=item,
                source_quote=quote,
                span=span
            )
        )

    # ======================================
    # MISSING INFORMATION
    # ======================================

    for field in extraction.missing:

        missing.append(
            MissingItem(
                field=field,
                status="To be confirmed",
                risk="med"
            )
        )

    # ======================================
    # PROPOSED DEFINITION OF DONE
    # ======================================

    for criterion in extraction.proposed_dod:

        definition_of_done.append(
            DefinitionOfDone(
                criterion=criterion,
                status="Proposed (Needs Approval)"
            )
        )

    # ======================================
    # RISK ASSESSMENT
    # ======================================

    missing = assess_missing_risks(missing)

    # ======================================
    # CLIENT QUESTIONS
    # ======================================

    questions = generate_questions(missing)

    # ======================================
    # FINAL RESPONSE
    # ======================================

    return BriefResponse(
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        excluded=excluded,
        definition_of_done=definition_of_done,
        questions=questions
    )
