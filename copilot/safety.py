"""Privacy masking and input safety checks for QuickBasket Support Copilot."""

from __future__ import annotations

import re

# Match 16-digit cards and 13-digit CNICs before phone numbers to prevent partial overlap.
_CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)")
_CNIC_RE = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+92[-\s]?3\d{2}[-\s]?\d{3}[-\s]?\d{4}|03\d{2}[-\s]?\d{3}[-\s]?\d{4})(?!\d)"
)


def mask_pii(text: str) -> str:
    """Replace phone numbers, CNICs, emails, and 16-digit card numbers with R5 labels."""
    if not text:
        return text

    masked = _CARD_RE.sub("[CARD]", text)
    masked = _CNIC_RE.sub("[CNIC]", masked)
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    return masked
