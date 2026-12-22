"""Unit tests for Feature 2: Support chat agent, tools, memory, and logging (R24 to R28, L5)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import Command

from copilot.agent import TOOL_NAMES, build_agent
from copilot.store import Store
from tests.fakes import FakeChatModel, make_tool_call

DATA_DIR = str(Path(__file__).resolve().parent.parent / "data")


def make_store() -> Store:
    """Create an isolated store with fixed project date."""
    return Store(data_dir=DATA_DIR, today="2026-12-21")


def test_R24a_agent_exposes_exact_five_tool_names(tmp_path: Path) -> None:
    """build_agent registers the exact 5 required tools."""
    assert TOOL_NAMES == [
        "get_order",
        "find_products",
        "check_refund",
        "issue_refund",
        "create_ticket",
    ]

    fake_model = FakeChatModel(responses=["Hello!"])
    agent = build_agent(fake_model, make_store(), log_path=str(tmp_path / "copilot.jsonl"))
    agent.invoke(
        {"messages": [HumanMessage(content="Hi")]},
        config={"configurable": {"thread_id": "t-tools"}},
    )

    bound_names = [tool.name for tool in fake_model.bound_tools]
    assert bound_names == TOOL_NAMES


def test_R24b_all_five_tools_execute_store_methods(tmp_path: Path) -> None:
    """All 5 agent tools invoke their matching Store methods with exact inputs."""
    store = make_store()
    fake_model = FakeChatModel(
        responses=[
            make_tool_call("get_order", {"order_id": "qb1001"}, call_id="c1"),
            make_tool_call("find_products", {"query": "rice"}, call_id="c2"),
            make_tool_call(
                "check_refund",
                {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                call_id="c3",
            ),
            make_tool_call(
                "issue_refund",
                {"order_id": "QB-1003", "sku": "E-401", "reason": "damaged"},
                call_id="c4",
            ),
            make_tool_call(
                "create_ticket",
                {
                    "summary": "Rider was rude",
                    "category": "complaint",
                    "priority": "high",
                    "order_id": "qb1005",
                },
                call_id="c5",
            ),
            "All 5 tools completed.",
        ]
    )
    agent = build_agent(fake_model, store, log_path=str(tmp_path / "copilot.jsonl"))

    cfg = {"configurable": {"thread_id": "t-all-tools"}}
    result = agent.invoke(
        {"messages": [HumanMessage(content="Run all checks")]},
        config=cfg,
    )
    if "__interrupt__" in result:
        result = agent.invoke(
            Command(resume={"decisions": [{"type": "approve"}]}),
            config=cfg,
        )

    assert result["messages"][-1].content == "All 5 tools completed."
    assert len(store.list_refunds()) == 1
    assert store.list_refunds()[0]["refund_id"] == "RF-0001"
    assert store.list_refunds()[0]["amount"] == 6500
    assert len(store.list_tickets()) == 1
    assert store.list_tickets()[0]["ticket_id"] == "T-0001"
    assert store.list_tickets()[0]["order_id"] == "QB-1005"


def test_R25a_system_prompt_includes_policies_and_today(tmp_path: Path) -> None:
    """System prompt sent to the model contains policies.md content and today's date."""
    fake_model = FakeChatModel(responses=["Here to help!"])
    agent = build_agent(fake_model, make_store(), log_path=str(tmp_path / "copilot.jsonl"))

    agent.invoke(
        {"messages": [HumanMessage(content="What is your delivery fee?")]},
        config={"configurable": {"thread_id": "t-prompt"}},
    )

    first_call_msgs = fake_model.recorded_messages[0]
    system_msgs = [m for m in first_call_msgs if isinstance(m, SystemMessage)]
    assert len(system_msgs) == 1
    prompt_text = str(system_msgs[0].content)
    assert "Rs 150" in prompt_text
    assert "2026-12-21" in prompt_text


def test_R26a_memory_persists_per_thread_and_isolates_threads(tmp_path: Path) -> None:
    """Messages stay remembered within one thread_id and isolated across different thread_ids."""
    fake_model = FakeChatModel(
        responses=[
            "Order QB-1001 is delivered.",
            "It has Fresh milk and Basmati rice.",
            "Please share your order ID.",
        ]
    )
    agent = build_agent(fake_model, make_store(), log_path=str(tmp_path / "copilot.jsonl"))

    agent.invoke(
        {"messages": [HumanMessage(content="Where is QB-1001?")]},
        config={"configurable": {"thread_id": "chat-1"}},
    )
    agent.invoke(
        {"messages": [HumanMessage(content="And what was in it?")]},
        config={"configurable": {"thread_id": "chat-1"}},
    )
    agent.invoke(
        {"messages": [HumanMessage(content="What was my order number?")]},
        config={"configurable": {"thread_id": "chat-2"}},
    )

    chat1_turn2_texts = [str(m.content) for m in fake_model.recorded_messages[1]]
    chat2_turn1_texts = [str(m.content) for m in fake_model.recorded_messages[2]]

    assert any("QB-1001" in text for text in chat1_turn2_texts)
    assert not any("QB-1001" in text for text in chat2_turn1_texts)


def test_R28a_broken_tool_does_not_crash_and_logs_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A tool raising an exception does not crash the chat and logs tool_call + error."""
    store = make_store()

    def broken_get_order(order_id: str) -> dict:
        raise RuntimeError("Database connection lost")

    monkeypatch.setattr(store, "get_order", broken_get_order)

    log_file = tmp_path / "copilot.jsonl"
    fake_model = FakeChatModel(
        responses=[
            make_tool_call("get_order", {"order_id": "QB-1001"}, call_id="c_err"),
            "Sorry, I ran into a technical problem. Would you like me to create a support ticket?",
        ]
    )
    agent = build_agent(fake_model, store, log_path=str(log_file))

    result = agent.invoke(
        {"messages": [HumanMessage(content="Check QB-1001")]},
        config={"configurable": {"thread_id": "t-err"}},
    )

    assert "ticket" in str(result["messages"][-1].content).lower()

    entries = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    tool_events = [e for e in entries if e["event"] == "tool_call"]
    error_events = [e for e in entries if e["event"] == "error"]

    assert len(tool_events) == 1
    assert tool_events[0]["ok"] is False
    assert len(error_events) == 1
    assert error_events[0]["level"] == "ERROR"


def test_L5a_agent_run_logs_message_in_tool_call_and_message_out(tmp_path: Path) -> None:
    """An agent chat turn logs message_in, tool_call with timing, and message_out."""
    log_file = tmp_path / "copilot.jsonl"
    fake_model = FakeChatModel(
        responses=[
            make_tool_call("get_order", {"order_id": "qb1001"}, call_id="c_log"),
            "Order QB-1001 is delivered.",
        ]
    )
    agent = build_agent(fake_model, make_store(), log_path=str(log_file))

    agent.invoke(
        {"messages": [HumanMessage(content="Where is qb1001?")]},
        config={"configurable": {"thread_id": "t-log-1"}},
    )

    entries = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    events = [e["event"] for e in entries]
    assert "message_in" in events
    assert "tool_call" in events
    assert "message_out" in events

    tool_entry = next(e for e in entries if e["event"] == "tool_call")
    assert tool_entry["thread_id"] == "t-log-1"
    assert tool_entry["tool"] == "get_order"
    assert tool_entry["args"] == {"order_id": "qb1001"}
    assert tool_entry["ok"] is True
    assert isinstance(tool_entry["ms"], int)
    assert tool_entry["ms"] >= 0
