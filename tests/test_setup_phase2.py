"""Phase 2 setup tests (P3, P4, P6). They never use the internet or a real key."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from copilot import config
from tests.fakes import fake_embeddings, memory_vector_store

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_P1_phase2_data_files_load() -> None:
    """There are 20 help pages and 25 customers, and every customer order exists."""
    pages = list((PROJECT_ROOT / "data" / "help").glob("*.md"))
    customers = json.loads((PROJECT_ROOT / "data" / "customers.json").read_text(encoding="utf-8"))
    orders = json.loads((PROJECT_ROOT / "data" / "orders.json").read_text(encoding="utf-8"))
    order_ids = {order["order_id"] for order in orders}

    assert len(pages) == 20
    assert len(customers) == 25
    assert all(oid in order_ids for customer in customers for oid in customer["order_ids"])


def test_P3a_embeddings_use_model_and_size_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_embeddings() reads the model name and vector size from the settings."""
    monkeypatch.setenv("GOOGLE_API_KEY", "test-fake-google-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")

    embeddings = config.get_embeddings()

    assert embeddings.model.endswith("gemini-embedding-001")
    assert embeddings.output_dimensionality == 768


def test_P3b_missing_google_key_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without GOOGLE_API_KEY the embeddings stop with a clear message."""
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        config.get_embeddings()


def test_P3c_missing_pinecone_key_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without PINECONE_API_KEY the vector client stops with a clear message."""
    monkeypatch.setenv("PINECONE_API_KEY", "")
    with pytest.raises(RuntimeError, match="PINECONE_API_KEY"):
        config.get_vector_client()


@pytest.mark.parametrize("value", ["abc", "0", "-5"])
def test_P3d_bad_embedding_size_gives_clear_error(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """EMBEDDING_DIM must be a positive whole number."""
    monkeypatch.setenv("EMBEDDING_DIM", value)
    with pytest.raises(RuntimeError, match="EMBEDDING_DIM"):
        config.get_embedding_dim()


def test_P3e_rag_check_prints_size_and_pinecone_ok(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The rag check prints the length of one embedding and 'Pinecone OK'."""

    class FakePinecone:
        def list_indexes(self) -> list[Any]:
            return []

    monkeypatch.setattr(config, "get_embeddings", fake_embeddings)
    monkeypatch.setattr(config, "get_vector_client", FakePinecone)

    config.main(["rag"])

    output = capsys.readouterr().out
    assert "64" in output
    assert "Pinecone OK" in output


def test_P4_fake_vector_store_finds_exact_text() -> None:
    """The in-memory store finds the same text with a score near 1."""
    store = memory_vector_store()
    store.add_texts(["The delivery fee is Rs 150.", "Boil water and vinegar."])

    document, score = store.similarity_search_with_score("The delivery fee is Rs 150.", k=1)[0]

    assert document.page_content == "The delivery fee is Rs 150."
    assert score > 0.99
