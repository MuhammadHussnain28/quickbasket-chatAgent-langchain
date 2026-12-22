"""Setup verification tests (S7)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.messages import HumanMessage, ToolMessage

from copilot.config import get_model, store_today
from tests.fakes import FakeChatModel, make_tool_call

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_S7a_data_files_load_expected_counts() -> None:
    """Data folder contains 25 orders, 20 products, and non-empty policies."""
    orders = json.loads((PROJECT_ROOT / "data" / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((PROJECT_ROOT / "data" / "products.json").read_text(encoding="utf-8"))
    policies = (PROJECT_ROOT / "data" / "policies.md").read_text(encoding="utf-8")

    assert len(orders) == 25
    assert len(products) == 20
    assert "QuickBasket" in policies


def test_S7b_fake_model_works_in_create_agent_with_one_tool() -> None:
    """FakeChatModel works with create_agent, executes one tool, and records calls."""
    tool_calls_seen: list[str] = []

    @tool
    def lookup_sample(order_id: str) -> str:
        """Look up a sample order ID for setup testing."""
        tool_calls_seen.append(order_id)
        return f"{order_id}: delivered"

    fake_model = FakeChatModel(
        responses=[
            make_tool_call("lookup_sample", {"order_id": "QB-1001"}, call_id="call_setup_1"),
            "Order QB-1001 has been delivered.",
        ]
    )
    agent = create_agent(
        model=fake_model,
        tools=[lookup_sample],
        system_prompt="You are a test assistant.",
    )

    result = agent.invoke({"messages": [HumanMessage(content="Where is QB-1001?")]})

    assert tool_calls_seen == ["QB-1001"]
    assert len(fake_model.recorded_messages) == 2
    assert any(isinstance(msg, ToolMessage) for msg in fake_model.recorded_messages[1])
    assert result["messages"][-1].content == "Order QB-1001 has been delivered."


def test_S7c_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """store_today() and get_model() read configuration from environment variables."""
    monkeypatch.setenv("STORE_TODAY", "2026-12-25")
    monkeypatch.setenv("MODEL", "groq:llama-3.3-70b-versatile")
    monkeypatch.setenv("GROQ_API_KEY", "test-fake-groq-key")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "12")

    assert store_today() == "2026-12-25"
    model = get_model()
    assert model is not None


def test_S7d_missing_key_or_model_raises_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_model() fails with a clear message when MODEL or API key is missing."""
    monkeypatch.setenv("MODEL", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")

    with pytest.raises(RuntimeError, match="MODEL"):
        get_model()

    monkeypatch.setenv("MODEL", "groq:llama-3.3-70b-versatile")
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        get_model()
