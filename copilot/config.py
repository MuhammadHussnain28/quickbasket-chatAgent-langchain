"""Configuration and model factory for QuickBasket Support Copilot."""

from __future__ import annotations

import os
import sys
from typing import Any

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.rate_limiters import InMemoryRateLimiter


def store_today() -> str:
    """Return the store's current date string from STORE_TODAY."""
    load_dotenv()
    today = os.getenv("STORE_TODAY", "2026-12-21").strip()
    return today or "2026-12-21"


def _require_api_key(model_name: str) -> None:
    """Verify the matching API key exists for the configured model provider."""
    if model_name.startswith("groq:"):
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise RuntimeError(
                "Missing GROQ_API_KEY. Copy .env.example to .env and add your Groq API key."
            )
        return

    if model_name.startswith("google_genai:"):
        if not os.getenv("GOOGLE_API_KEY", "").strip():
            raise RuntimeError(
                "Missing GOOGLE_API_KEY. Copy .env.example to .env and add your Gemini API key."
            )
        return

    has_groq = bool(os.getenv("GROQ_API_KEY", "").strip())
    has_google = bool(os.getenv("GOOGLE_API_KEY", "").strip())
    if not (has_groq or has_google):
        raise RuntimeError(
            "Missing API key. Set GROQ_API_KEY (or GOOGLE_API_KEY) in your .env file."
        )


def _get_requests_per_minute() -> float:
    """Read and validate REQUESTS_PER_MINUTE from the environment."""
    raw = os.getenv("REQUESTS_PER_MINUTE", "6").strip()
    try:
        rpm = float(raw)
    except ValueError as exc:
        raise RuntimeError(
            f"Invalid REQUESTS_PER_MINUTE value {raw!r}; expected a positive number."
        ) from exc
    if rpm <= 0:
        raise RuntimeError("REQUESTS_PER_MINUTE must be greater than 0.")
    return rpm


def get_model() -> Any:
    """Create and return the configured chat model with retries and rate limiting."""
    load_dotenv()

    model_name = os.getenv("MODEL", "").strip()
    if not model_name:
        raise RuntimeError(
            "Missing MODEL. Set MODEL in .env (for example: groq:llama-3.3-70b-versatile)."
        )

    _require_api_key(model_name)
    rpm = _get_requests_per_minute()

    rate_limiter = InMemoryRateLimiter(
        requests_per_second=rpm / 60.0,
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )

    # Keep default temperature per S4; pass max_retries directly so BaseChatModel APIs stay intact.
    return init_chat_model(
        model_name,
        rate_limiter=rate_limiter,
        max_retries=3,
    )


def main() -> None:
    """Make one real call to the configured model and print its reply."""
    try:
        model = get_model()
        response = model.invoke("Reply with one short sentence confirming you are ready.")
        print(response.content)
    except Exception as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
