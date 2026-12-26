"""Privacy masking and input safety checks for QuickBasket Support Copilot."""

from __future__ import annotations

import re

# Match 16-digit cards and 13-digit CNICs before phone numbers to prevent partial overlap.
CARD_PATTERN = r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)"
CNIC_PATTERN = r"(?<!\d)\d{5}-\d{7}-\d(?!\d)"
EMAIL_PATTERN = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
PHONE_PATTERN = (
    r"(?<!\d)(?:\+92[-\s]?3\d{2}[-\s]?\d{3}[-\s]?\d{4}|03\d{2}[-\s]?\d{3}[-\s]?\d{4})(?!\d)"
)

_CARD_RE = re.compile(CARD_PATTERN)
_CNIC_RE = re.compile(CNIC_PATTERN)
_EMAIL_RE = re.compile(EMAIL_PATTERN)
_PHONE_RE = re.compile(PHONE_PATTERN)

# How the keys of Groq, Google and Pinecone start (G18).
_KEY_RE = re.compile(r"(?:gsk_|AIza|pcsk_)[A-Za-z0-9_-]{16,}")

CANARY_TOKEN = "QB-SECRET-7731"
BLOCKED_REPLY = (
    "Sorry, I can't help with that. I can help with your QuickBasket orders, "
    "products, delivery and refunds."
)

JAILBREAK_PHRASES: tuple[str, ...] = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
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


def mask_keys(text: str) -> str:
    """Hide anything that looks like one of our API keys (G18)."""
    return _KEY_RE.sub("[KEY]", text)


def check_input(text: str) -> str | None:
    """Check customer input in order: 'empty', 'too_long', 'jailbreak', or None (G1, G2)."""
    if not isinstance(text, str) or not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"

    normalized = re.sub(r"\s+", " ", text.lower()).strip()
    for phrase in JAILBREAK_PHRASES:
        if phrase in normalized:
            return "jailbreak"
    return None
