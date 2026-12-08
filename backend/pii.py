"""PII masking shared by the frontend contract and the backend backup mask.

Placeholders are numbered ([EMAIL_1], [PHONE_2], [UPI_1]) so the analysis can
refer to them and the user can see how many items were hidden.
"""

import re

EMAIL_PLACEHOLDER = "[EMAIL_{n}]"
PHONE_PLACEHOLDER = "[PHONE_{n}]"
UPI_PLACEHOLDER = "[UPI_{n}]"

# The trailing guard deliberately allows a full stop: "me@example.com." at the
# end of a sentence is still an email address, and the old guard skipped it.
EMAIL_PATTERN = re.compile(
    r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)*\.[A-Z]{2,}(?![\w@-])",
    re.IGNORECASE,
)

# UPI handles: name@bankhandle (no dot required, e.g. name@okhdfcbank).
# The trailing guard allows sentence punctuation and closing brackets.
UPI_PATTERN = re.compile(
    r"(?<![\w.@-])[A-Z0-9._-]{2,}@[A-Z][A-Z0-9]{1,}(?![\w@-])",
    re.IGNORECASE,
)

# Numbers written with an explicit country prefix are always phone numbers.
PHONE_PREFIXED_PATTERN = re.compile(
    r"(?<!\d)(?:\+|00)?91[\s-]?\d{10}(?!\d)"
)

# Grouped mobile numbers (98765 43210) are always phone numbers.
PHONE_GROUPED_PATTERN = re.compile(r"(?<!\d)[6-9]\d{4}[\s-]\d{5}(?!\d)")

# A bare ten-digit run is only masked when it does not look like an amount.
BARE_MOBILE_PATTERN = re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)")

# A money word can sit a few words before the digits ("Budget is 9000000000",
# "the total cost comes to ..."). Matching only the immediately preceding word
# let a rupee figure be replaced by a phone placeholder.
CURRENCY_CONTEXT = re.compile(
    r"(?:₹|\brs\.?|\binr\b|\$|\busd\b|\beur\b|"
    r"\b(?:amount|budget|cost|price|total|salary|worth|fee|quote)\b[^\d]{0,20})$",
    re.IGNORECASE,
)

AMOUNT_WINDOW = 24


def _replace_numbered(pattern, template, text):
    counter = {"value": 0}

    def replace(_match):
        counter["value"] += 1
        return template.format(n=counter["value"])

    return pattern.sub(replace, text), counter["value"]


def _mask_phones(text):
    """Mask phone numbers without eating plain ten-digit amounts."""

    count = {"value": 0}

    def replace_number(match):
        count["value"] += 1
        return PHONE_PLACEHOLDER.format(n=count["value"])

    text = PHONE_PREFIXED_PATTERN.sub(replace_number, text)
    text = PHONE_GROUPED_PATTERN.sub(replace_number, text)

    def replace_bare(match):
        before = text[max(0, match.start() - AMOUNT_WINDOW) : match.start()]

        if CURRENCY_CONTEXT.search(before):
            return match.group(0)

        count["value"] += 1
        return PHONE_PLACEHOLDER.format(n=count["value"])

    text = BARE_MOBILE_PATTERN.sub(replace_bare, text)

    return text, count["value"]


def empty_counts():
    return {"email": 0, "phone": 0, "upi": 0, "total": 0}


def mask_pii(text):
    """Mask PII and return (masked_text, counts).

    Email runs before UPI so an address such as name@example.com is labelled as
    an email instead of a UPI handle.
    """

    counts = empty_counts()

    if not isinstance(text, str) or not text:
        return "", counts

    text, counts["email"] = _replace_numbered(
        EMAIL_PATTERN, EMAIL_PLACEHOLDER, text
    )

    text, counts["upi"] = _replace_numbered(
        UPI_PATTERN, UPI_PLACEHOLDER, text
    )

    text, counts["phone"] = _mask_phones(text)

    counts["total"] = counts["email"] + counts["upi"] + counts["phone"]

    return text, counts
