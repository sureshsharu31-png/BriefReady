
import re


def mask_pii(text: str) -> str:
    """
    Mask email addresses, UPI IDs and Indian mobile numbers.
    """

    # 1. Mask email addresses first.
    text = re.sub(
        r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b",
        "[EMAIL]",
        text
    )

    # 2. Mask UPI IDs.
    text = re.sub(
        r"\b[a-zA-Z0-9._-]+@[a-zA-Z0-9.-]+\b",
        "[UPI_ID]",
        text
    )

    # 3. Mask Indian mobile numbers.
    text = re.sub(
        r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)",
        "[PHONE]",
        text
    )

    return text
