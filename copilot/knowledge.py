"""Help center search (RAG): load pages, cut them into chunks, store and search them."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_pinecone import PineconeVectorStore
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from pinecone import ServerlessSpec

DEFAULT_INDEX = "quickbasket-help"
OVERLAP_CHARS = 100
RESULTS_PER_SEARCH = 3
READY_TIMEOUT_SECONDS = 60


def load_help_pages(folder: str | Path = "data/help") -> list[Document]:
    """Read every .md page into a Document that remembers its file and title (K1)."""
    pages: list[Document] = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = next(
            (line[2:].strip() for line in text.splitlines() if line.startswith("# ")),
            path.stem,
        )
        pages.append(Document(page_content=text, metadata={"file": path.name, "title": title}))
    return pages


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    """Cut pages at '## ' headings, then cut long sections by size with overlap (K2)."""
    by_heading = MarkdownHeaderTextSplitter([("#", "title"), ("##", "heading")])
    chunks: list[Document] = []
    for page in pages:
        for section in by_heading.split_text(page.page_content):
            heading = section.metadata.get("heading", "")
            title = page.metadata["title"]
            source = f"{title} › {heading}" if heading else title
            # Every chunk starts with its source, so a short text still shows its topic.
            first_line = f"{source}\n"
            by_size = RecursiveCharacterTextSplitter(
                chunk_size=max_chars - len(first_line),
                chunk_overlap=OVERLAP_CHARS,
            )
            for part in by_size.split_text(section.page_content):
                metadata = {**page.metadata, "heading": heading, "source": source}
                chunks.append(Document(page_content=first_line + part, metadata=metadata))
    return chunks


def _chunk_ids(chunks: list[Document]) -> list[str]:
    """Give each chunk a readable id, like '07-refund-policy.md#2'."""
    seen: dict[str, int] = {}
    ids: list[str] = []
    for chunk in chunks:
        file = chunk.metadata["file"]
        number = seen.get(file, 0)
        seen[file] = number + 1
        ids.append(f"{file}#{number}")
    return ids


def _wait_until_stored(index: Any, expected: int) -> None:
    """Wait until Pinecone counts every new record, because it needs a moment."""
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while index.describe_index_stats()["total_vector_count"] < expected:
        if time.monotonic() > deadline:
            raise TimeoutError("Pinecone did not store every chunk in time. Run the rebuild again.")
        time.sleep(1)


def build_index(
    client: Any,
    embeddings: Any,
    collection: str = DEFAULT_INDEX,
    folder: str | Path = "data/help",
) -> dict[str, int]:
    """Delete the old index, create it again and store every chunk (K3 to K5)."""
    pages = load_help_pages(folder)
    if not pages:
        raise ValueError(f"No help pages found in {folder}. The old index was not changed.")
    chunks = split_pages(pages)
    # One test call first: if the key or model is wrong, we stop before deleting anything.
    size = len(embeddings.embed_query("size check"))

    if client.has_index(collection):
        client.delete_index(collection)
    client.create_index(
        name=collection,
        dimension=size,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )
    index = client.Index(collection)
    PineconeVectorStore(index=index, embedding=embeddings).add_documents(
        chunks, ids=_chunk_ids(chunks)
    )
    _wait_until_stored(index, len(chunks))
    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    """Finds the help chunks whose meaning is closest to a question."""

    def __init__(
        self,
        client: Any,
        embeddings: Any,
        collection: str = DEFAULT_INDEX,
        min_score: float = 0.6,
    ) -> None:
        self._client = client
        self._embeddings = embeddings
        self._collection = collection
        self.min_score = min_score
        self._vector_store: PineconeVectorStore | None = None

    def top_chunks(self, query: str) -> list[dict[str, Any]]:
        """Return the 3 closest chunks, best first, without using the cutoff (K6)."""
        if self._vector_store is None:
            self._vector_store = PineconeVectorStore(
                index=self._client.Index(self._collection), embedding=self._embeddings
            )
        matches = self._vector_store.similarity_search_with_score(query, k=RESULTS_PER_SEARCH)
        return [
            {
                "text": chunk.page_content,
                "source": chunk.metadata["source"],
                "file": chunk.metadata["file"],
                "score": float(score),
            }
            for chunk, score in matches
        ]

    def search(self, query: str) -> dict[str, Any]:
        """Return the best chunks, or 'not found' when even the best one is weak (K7, K8)."""
        if not query.strip():
            return {"found": False, "results": [], "error": None}
        try:
            results = self.top_chunks(query)
        except Exception as exc:
            self._vector_store = None  # connect again next time
            # Only the error type: the full message could contain private details.
            error = f"The help center cannot be reached right now ({type(exc).__name__})."
            return {"found": False, "results": [], "error": error}
        if not results or results[0]["score"] < self.min_score:
            return {"found": False, "results": [], "error": None}
        return {"found": True, "results": results, "error": None}
