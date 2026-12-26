"""Offline fake chat model for deterministic unit tests."""

from __future__ import annotations

import math
from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.vectorstores import InMemoryVectorStore
from pydantic import Field, PrivateAttr


def make_tool_call(
    name: str,
    args: dict[str, Any],
    call_id: str = "call_1",
    content: str = "",
) -> AIMessage:
    """Build an AIMessage containing a single scripted tool call."""
    return AIMessage(
        content=content,
        tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}],
    )


def fake_embeddings() -> DeterministicFakeEmbedding:
    """Return offline embeddings: the same text always gives the same 64 numbers."""
    return DeterministicFakeEmbedding(size=64)


def memory_vector_store() -> InMemoryVectorStore:
    """Return an empty in-memory vector store that stands in for Pinecone in tests."""
    return InMemoryVectorStore(fake_embeddings())


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Return the cosine similarity: 1 means the same direction, 0 means unrelated."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.hypot(*a) * math.hypot(*b))


class FakePineconeIndex:
    """One in-memory index with the few methods that langchain-pinecone uses."""

    def __init__(self, dimension: int) -> None:
        self.dimension = dimension
        self.records: dict[str, tuple[list[float], dict[str, Any]]] = {}
        self.config = SimpleNamespace(host="fake-host", api_key="fake-key")

    def upsert(self, vectors: Sequence[Any], **kwargs: Any) -> Any:
        """Add records, or replace the ones with the same id."""
        for record_id, values, metadata in vectors:
            assert len(values) == self.dimension
            self.records[record_id] = (list(values), dict(metadata))
        return SimpleNamespace(get=lambda: None)

    def query(self, vector: Sequence[float], top_k: int, **kwargs: Any) -> dict[str, Any]:
        """Return the closest records, best first."""
        matches = [
            {"id": record_id, "score": _cosine(vector, values), "metadata": dict(metadata)}
            for record_id, (values, metadata) in self.records.items()
        ]
        matches.sort(key=lambda match: match["score"], reverse=True)
        return {"matches": matches[:top_k]}

    def describe_index_stats(self) -> dict[str, int]:
        """Return how many records are stored."""
        return {"total_vector_count": len(self.records)}


class FakePinecone:
    """In-memory Pinecone client. Set `down = True` to pretend it cannot be reached."""

    def __init__(self) -> None:
        self.indexes: dict[str, FakePineconeIndex] = {}
        self.down = False

    def _check(self) -> None:
        if self.down:
            raise ConnectionError("fake Pinecone is down, key=secret-key")

    def has_index(self, name: str) -> bool:
        self._check()
        return name in self.indexes

    def delete_index(self, name: str) -> None:
        self._check()
        del self.indexes[name]

    def create_index(self, name: str, dimension: int, **kwargs: Any) -> None:
        self._check()
        assert name not in self.indexes
        self.indexes[name] = FakePineconeIndex(dimension)

    def Index(self, name: str) -> FakePineconeIndex:  # noqa: N802 (Pinecone's own name)
        self._check()
        return self.indexes[name]


class FakeChatModel(BaseChatModel):
    """Fake chat model that returns scripted replies and records every message list."""

    _responses: list[Any] = PrivateAttr(default_factory=list)
    _structured_responses: list[Any] = PrivateAttr(default_factory=list)
    recorded_messages: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)

    def __init__(
        self,
        responses: Sequence[Any] | None = None,
        structured_responses: Sequence[Any] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._responses = list(responses or [])
        self._structured_responses = list(structured_responses or [])

    @property
    def _llm_type(self) -> str:
        return "fake-quickbasket-chat-model"

    def _next_ai_message(self) -> AIMessage:
        if not self._responses:
            raise IndexError("FakeChatModel ran out of scripted responses.")
        item = self._responses.pop(0)
        if isinstance(item, AIMessage):
            return item
        if isinstance(item, str):
            return AIMessage(content=item)
        if isinstance(item, dict) and "name" in item:
            return make_tool_call(
                name=item["name"],
                args=item.get("args", {}),
                call_id=item.get("id", "call_1"),
            )
        raise TypeError(f"Unsupported scripted response type: {type(item).__name__}")

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.recorded_messages.append(list(messages))
        ai_message = self._next_ai_message()
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> FakeChatModel:
        """Accept tool binding for create_agent while returning self so calls stay recorded."""
        self.bound_tools = list(tools)
        return self

    def with_structured_output(
        self,
        schema: Any,
        **kwargs: Any,
    ) -> Runnable[Any, Any]:
        """Return scripted structured objects for triage tests."""

        def _invoke_structured(input_value: Any) -> Any:
            if isinstance(input_value, list):
                self.recorded_messages.append(list(input_value))
            else:
                self.recorded_messages.append([input_value])
            if not self._structured_responses:
                raise IndexError("FakeChatModel ran out of scripted structured responses.")
            return self._structured_responses.pop(0)

        return RunnableLambda(_invoke_structured)
