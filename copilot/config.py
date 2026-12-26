"""Configuration and model factory for QuickBasket Support Copilot."""

from __future__ import annotations

import os
import sys
from typing import Any

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pinecone import Pinecone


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
            "Missing MODEL. Set MODEL in .env (for example: groq:openai/gpt-oss-120b)."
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


def _require_setting(name: str, where: str) -> str:
    """Return a required setting, or stop with a clear message saying where to get it."""
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing {name}. Add it to your .env file. Get it from {where}.")
    return value


def get_embedding_dim() -> int:
    """Return how many numbers each embedding has (EMBEDDING_DIM, default 768)."""
    load_dotenv()
    raw = os.getenv("EMBEDDING_DIM", "768").strip()
    if not raw.isdigit() or int(raw) == 0:
        raise RuntimeError(f"Invalid EMBEDDING_DIM value {raw!r}; expected a number like 768.")
    return int(raw)


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """Create the embedding model that turns text into numbers (P3, K3)."""
    load_dotenv()
    api_key = _require_setting("GOOGLE_API_KEY", "https://aistudio.google.com/apikey")
    model_name = os.getenv("EMBEDDING_MODEL", "").strip() or "gemini-embedding-001"
    return GoogleGenerativeAIEmbeddings(
        model=model_name,
        google_api_key=api_key,
        output_dimensionality=get_embedding_dim(),
    )


def get_vector_client() -> Pinecone:
    """Create the client for Pinecone, our online vector database (P3, K4)."""
    load_dotenv()
    return Pinecone(api_key=_require_setting("PINECONE_API_KEY", "https://app.pinecone.io"))


def get_index_name() -> str:
    """Return the name of the Pinecone index that holds the help chunks (K4)."""
    load_dotenv()
    return os.getenv("PINECONE_INDEX", "").strip() or "quickbasket-help"


def get_min_score() -> float:
    """Return the search cutoff: a best score below it means 'not found' (K7)."""
    load_dotenv()
    raw = os.getenv("MIN_SCORE", "").strip() or "0.69"
    try:
        return float(raw)
    except ValueError as exc:
        raise RuntimeError(f"Invalid MIN_SCORE value {raw!r}; expected a number like 0.69.") from exc


def get_db_path() -> str:
    """Return the SQLite file for tickets and refunds (T1)."""
    load_dotenv()
    return os.getenv("DB_PATH", "").strip() or "db/quickbasket.db"


def get_frontend_origin() -> str:
    """Return the web page address that may call the backend from a browser (A10)."""
    load_dotenv()
    return os.getenv("FRONTEND_ORIGIN", "").strip() or "http://localhost:3000"


def get_max_messages() -> int:
    """Return how many messages a customer may send in 10 minutes (G15)."""
    load_dotenv()
    raw = os.getenv("MAX_MESSAGES_PER_10_MIN", "").strip() or "20"
    if not raw.isdigit() or int(raw) == 0:
        raise RuntimeError(f"Invalid MAX_MESSAGES_PER_10_MIN value {raw!r}; expected 1 or more.")
    return int(raw)


def check_model() -> None:
    """Make one real call to the chat model and print its reply."""
    response = get_model().invoke("Reply with one short sentence confirming you are ready.")
    print(response.content)


def check_rag() -> None:
    """Make one real embedding and one real Pinecone call, and print the results."""
    vector = get_embeddings().embed_query("How much is delivery?")
    print(f"Embedding length: {len(vector)}")
    get_vector_client().list_indexes()
    print("Pinecone OK")


def main(argv: list[str] | None = None) -> None:
    """Check the chat model, or the embeddings and Pinecone when called with 'rag'."""
    args = sys.argv[1:] if argv is None else argv
    try:
        if args == ["rag"]:
            check_rag()
        else:
            check_model()
    except Exception as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
