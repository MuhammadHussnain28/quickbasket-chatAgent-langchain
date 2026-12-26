"""Help center tests (K1 to K8). They never call Gemini or Pinecone."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from langchain_core.documents import Document

from copilot import cli
from copilot.knowledge import HelpSearch, build_index, load_help_pages, split_pages
from tests.fakes import FakePinecone, fake_embeddings

HELP_DIR = Path(__file__).resolve().parent.parent / "data" / "help"
INDEX = "quickbasket-help"
FEE_SOURCE = "Delivery times and fees › Delivery fee"


class BrokenEmbeddings:
    """An embedding model that always fails, and counts how often it was asked."""

    def __init__(self) -> None:
        self.calls = 0

    def embed_query(self, text: str) -> list[float]:
        self.calls += 1
        raise RuntimeError("embedding model is down")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        raise RuntimeError("embedding model is down")


def _page(body: str) -> Document:
    return Document(page_content=body, metadata={"file": "test.md", "title": "Test page"})


def _built_client() -> FakePinecone:
    client = FakePinecone()
    build_index(client, fake_embeddings(), folder=HELP_DIR)
    return client


def _fee_text() -> str:
    chunks = split_pages(load_help_pages(HELP_DIR))
    return next(c.page_content for c in chunks if c.metadata["source"] == FEE_SOURCE)


def test_K1a_loads_20_pages_with_titles() -> None:
    pages = load_help_pages(HELP_DIR)
    titles = {page.metadata["file"]: page.metadata["title"] for page in pages}
    assert len(pages) == 20
    assert titles["07-refund-policy.md"] == "Refund policy"


def test_K2a_page_is_cut_at_headings() -> None:
    pages = [p for p in load_help_pages(HELP_DIR) if p.metadata["file"].startswith("03-")]
    chunks = split_pages(pages)
    assert [c.metadata["heading"] for c in chunks] == [
        "Delivery hours",
        "Delivery fee",
        "Same day and next day",
    ]
    assert chunks[1].metadata["source"] == FEE_SOURCE
    assert chunks[1].metadata["file"] == "03-delivery-times-and-fees.md"
    assert "Rs 150" in chunks[1].page_content


def test_K2b_all_pages_give_53_small_chunks() -> None:
    chunks = split_pages(load_help_pages(HELP_DIR))
    assert len(chunks) == 53
    assert max(len(c.page_content) for c in chunks) <= 800


def test_K2c_long_section_is_cut_with_overlap() -> None:
    words = " ".join(f"word{i}" for i in range(250))
    chunks = split_pages([_page(f"# Test page\n\n## Long\n{words}\n")])
    assert len(chunks) > 2
    for chunk in chunks:
        assert len(chunk.page_content) <= 800
        assert chunk.metadata["source"] == "Test page › Long"
    bodies = [set(c.page_content.split("\n", 1)[1].split()) for c in chunks]
    assert all(first & second for first, second in zip(bodies, bodies[1:]))
    assert set.union(*bodies) == set(words.split())


@pytest.mark.parametrize(("size", "expected"), [(800, 1), (801, 2)])
def test_K2d_limit_is_exactly_800(size: int, expected: int) -> None:
    first_line = "Test page › Long\n"
    body = ("abcd " * 200)[: size - len(first_line) - 1] + "x"
    assert len(split_pages([_page(f"# Test page\n\n## Long\n{body}")])) == expected


def test_K2e_text_before_first_heading_is_kept() -> None:
    chunks = split_pages([_page("# Test page\n\nHello intro.\n\n## Part\nBody text.")])
    assert [c.metadata["source"] for c in chunks] == ["Test page", "Test page › Part"]
    assert "Hello intro." in chunks[0].page_content


def test_K3a_index_size_comes_from_embedding_model() -> None:
    assert _built_client().indexes[INDEX].dimension == 64


def test_K5a_build_stores_every_chunk() -> None:
    client = FakePinecone()
    assert build_index(client, fake_embeddings(), folder=HELP_DIR) == {"pages": 20, "chunks": 53}
    assert len(client.indexes[INDEX].records) == 53


def test_K5b_building_twice_gives_no_duplicates() -> None:
    client = _built_client()
    client.indexes[INDEX].records["old-page.md#0"] = ([1.0] * 64, {"text": "old"})
    assert build_index(client, fake_embeddings(), folder=HELP_DIR) == {"pages": 20, "chunks": 53}
    assert len(client.indexes[INDEX].records) == 53
    assert "old-page.md#0" not in client.indexes[INDEX].records


def test_K5c_empty_folder_keeps_old_index(tmp_path: Path) -> None:
    client = _built_client()
    with pytest.raises(ValueError, match="No help pages"):
        build_index(client, fake_embeddings(), folder=tmp_path)
    assert len(client.indexes[INDEX].records) == 53


def test_K5d_broken_embeddings_keep_old_index() -> None:
    client = _built_client()
    with pytest.raises(RuntimeError):
        build_index(client, BrokenEmbeddings(), folder=HELP_DIR)
    assert len(client.indexes[INDEX].records) == 53


def test_K6a_exact_text_is_first_with_high_score() -> None:
    answer = HelpSearch(_built_client(), fake_embeddings()).search(_fee_text())
    scores = [r["score"] for r in answer["results"]]
    assert answer["found"] is True
    assert answer["error"] is None
    assert answer["results"][0]["source"] == FEE_SOURCE
    assert scores[0] > 0.99
    assert len(scores) == 3
    assert scores == sorted(scores, reverse=True)


def test_K6b_result_has_exact_parts() -> None:
    result = HelpSearch(_built_client(), fake_embeddings()).search(_fee_text())["results"][0]
    assert set(result) == {"text", "source", "file", "score"}
    assert result["file"] == "03-delivery-times-and-fees.md"
    assert "Rs 150" in result["text"]


def test_K7a_unrelated_text_is_not_found() -> None:
    answer = HelpSearch(_built_client(), fake_embeddings()).search("Do you have a shop in Lahore?")
    assert answer == {"found": False, "results": [], "error": None}


def test_K7b_score_at_and_below_cutoff() -> None:
    client = _built_client()
    best = HelpSearch(client, fake_embeddings()).top_chunks("any question")[0]["score"]
    at_cutoff = HelpSearch(client, fake_embeddings(), min_score=best)
    just_above = HelpSearch(client, fake_embeddings(), min_score=best + 0.0001)
    assert at_cutoff.search("any question")["found"] is True
    assert just_above.search("any question")["found"] is False


@pytest.mark.parametrize("question", ["", "   "])
def test_K7c_empty_question_uses_no_ai_call(question: str) -> None:
    embeddings = BrokenEmbeddings()
    answer = HelpSearch(_built_client(), embeddings).search(question)
    assert answer == {"found": False, "results": [], "error": None}
    assert embeddings.calls == 0


def test_K8a_unreachable_database_does_not_crash() -> None:
    client = _built_client()
    client.down = True
    answer = HelpSearch(client, fake_embeddings()).search("How much is delivery?")
    assert answer["found"] is False
    assert answer["results"] == []
    assert "help center" in answer["error"].lower()
    assert "secret-key" not in answer["error"]


def test_K8b_search_recovers_after_failure() -> None:
    client = _built_client()
    search = HelpSearch(client, fake_embeddings())
    client.down = True
    assert search.search(_fee_text())["error"]
    client.down = False
    assert search.search(_fee_text())["found"] is True


@pytest.fixture
def cli_with_fakes(monkeypatch: pytest.MonkeyPatch) -> FakePinecone:
    """Point the terminal commands at the fake database and fake embeddings."""
    client = FakePinecone()
    monkeypatch.setattr(cli, "get_vector_client", lambda: client)
    monkeypatch.setattr(cli, "get_embeddings", fake_embeddings)
    monkeypatch.setenv("PINECONE_INDEX", "test-index")
    monkeypatch.setenv("MIN_SCORE", "0.6")
    return client


def test_K5e_rebuild_command_prints_counts(
    cli_with_fakes: FakePinecone, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["rebuild-index"])
    assert "Pages: 20, chunks: 53" in capsys.readouterr().out
    assert list(cli_with_fakes.indexes) == ["test-index"]


def test_K6c_search_command_prints_scores(
    cli_with_fakes: FakePinecone, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["rebuild-index"])
    cli.main(["search", _fee_text()])
    found: Any = capsys.readouterr().out
    assert FEE_SOURCE in found
    assert "1.000" in found
    assert "Result: FOUND" in found
    cli.main(["search", "Do you have a shop in Lahore?"])
    assert "Result: NOT FOUND" in capsys.readouterr().out
