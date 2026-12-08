"""Client questions.

One specific question per unresolved item. Conflicts come first, then unclear
items, then missing information. Nothing is ever dropped: a field that matches
no keyword still gets a plain "please clarify" question.
"""

import re

from rules import keyword_matches, load_rules
from schemas import ClientQuestion

PRIORITY_CONFLICT = 1
PRIORITY_UNCLEAR = 2
PRIORITY_MISSING = 3

FALLBACK_TEMPLATE = "Can you clarify the {field} for this project?"
FALLBACK_CATEGORY = "Other"


def _field_text(field):
    """The label as it reads inside a sentence (no mid-sentence capitals)."""

    text = " ".join(str(field).split())

    if text[:1].isupper() and not text.isupper():
        text = text[0].lower() + text[1:]

    return text


def _ownership_question(field):
    """"Content ownership" asks who owns the content, not who owns ownership."""

    subject = re.sub(
        r"\bownership\b", "", _field_text(field), flags=re.IGNORECASE
    ).strip(" ,.;:-")

    subject = subject or "the content"

    return (
        f"Who owns the {subject}, and who provides it? "
        f"What happens if it arrives late?"
    )


def _tier_for(text):
    """Return the question tier whose keywords match text, or None."""

    tiers = sorted(
        load_rules().get("question_tiers", []),
        key=lambda tier: tier.get("tier", 99),
    )

    for tier in tiers:
        if keyword_matches(text, tier.get("keywords", [])):
            return tier

    return None


def _category_for(text):
    tier = _tier_for(text)

    if tier:
        return tier.get("category", FALLBACK_CATEGORY)

    return FALLBACK_CATEGORY


def _conflict_question(conflict):
    first, second = conflict["values"]

    return ClientQuestion(
        priority=PRIORITY_CONFLICT,
        category="Conflict",
        question=(
            f"You asked for both {first} and {second} for the "
            f"{conflict['label']}. Which one should we follow?"
        ),
        reason="Two statements in the request cannot both be true.",
    )


def _unclear_question(item):
    category = _category_for(item.item)
    quote = item.source_quote

    if item.status == "unverified":
        question = (
            f'We could not find "{quote}" in your request. What did you '
            f"mean for: {item.item}?"
        )
    elif item.status == "conflict":
        question = (
            f'"{item.item}" contradicts another requirement. Which version '
            f"is correct? {item.note}"
        )
    elif item.status == "downgraded_vague":
        terms = ", ".join(item.vague_terms) or "vague wording"
        question = (
            f'You described "{item.item}" as {terms}. What would a good '
            f"result look like in concrete, checkable terms?"
        )
    elif item.status == "guard_disagreement":
        question = (
            f'You wrote "{quote}". Should "{item.item}" be included in '
            f"this project or left out?"
        )
    elif item.status == "negated_fragment":
        question = (
            f'You rejected part of "{quote}". Should "{item.item}" be in '
            f"scope or not?"
        )
    else:
        question = (
            f'You wrote "{quote}". Is "{item.item}" a firm requirement, '
            f"or optional?"
        )

    return ClientQuestion(
        priority=PRIORITY_UNCLEAR,
        category=category,
        question=question,
        reason=item.note or "The requirement needs clarification.",
    )


def _missing_question(item):
    tier = _tier_for(item.field)

    template = (
        tier.get("template", FALLBACK_TEMPLATE)
        if tier
        else FALLBACK_TEMPLATE
    )

    category = (
        tier.get("category", FALLBACK_CATEGORY)
        if tier
        else FALLBACK_CATEGORY
    )

    field_text = _field_text(item.field)

    if "ownership" in field_text.lower():
        question = _ownership_question(item.field)
    else:
        try:
            question = template.format(field=field_text)
        except (KeyError, IndexError):
            question = FALLBACK_TEMPLATE.format(field=field_text)

    return ClientQuestion(
        priority=PRIORITY_MISSING,
        category=category,
        question=question,
        reason=f"Not stated in the request: {item.field}.",
    )


def generate_questions(
    unclear=None,
    missing=None,
    excluded=None,
    conflicts=None,
):
    """Build the ordered client question list."""

    questions = []

    for conflict in conflicts or []:
        questions.append(_conflict_question(conflict))

    for item in unclear or []:
        questions.append(_unclear_question(item))

    for item in missing or []:
        questions.append(_missing_question(item))

    questions.sort(key=lambda question: question.priority)

    return questions
