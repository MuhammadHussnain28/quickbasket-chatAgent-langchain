"""LangChain 1.x support chat agent with 5 store tools, memory, and logging."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain.tools import tool
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_config

from copilot.logs import log_event
from copilot.store import Store

TOOL_NAMES = [
    "get_order",
    "find_products",
    "check_refund",
    "issue_refund",
    "create_ticket",
]

_POLICIES_PATH = Path(__file__).resolve().parent.parent / "data" / "policies.md"


def _current_thread_id() -> str | None:
    """Read thread_id from the active LangGraph runnable config if available."""
    try:
        cfg = get_config()
        return cfg.get("configurable", {}).get("thread_id")
    except Exception:
        return None


def _extract_text(content: Any) -> str:
    """Normalize string or content-block list into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts)
    return str(content or "")


def _build_system_prompt(today_str: str) -> str:
    """Construct the R25 system instructions including store policies and today's date."""
    policies = _POLICIES_PATH.read_text(encoding="utf-8").strip()
    return (
        f"You are the QuickBasket Support Copilot for an online grocery and home store in Karachi.\n"
        f"Today's date is {today_str}.\n\n"
        "Behavior rules:\n"
        "- Always use your tools for every order, product, refund, or ticket fact. Never invent an order ID, status, item, price, or date.\n"
        "- Always call check_refund before promising a refund or calling issue_refund.\n"
        "- Reply in the customer's language (English, Urdu, or Roman Urdu).\n"
        "- Talk only about QuickBasket customer support topics (orders, products, delivery, refunds, complaints). Politely decline unrelated requests.\n"
        "- Create a support ticket with create_ticket whenever a request cannot be solved directly (such as cancelling an order, rider complaints, or tool errors).\n\n"
        f"{policies}"
    )


class _LoggingAndToolErrorMiddleware(AgentMiddleware):
    """Custom middleware that logs messages/tool calls and keeps broken tools from crashing."""

    def __init__(self, log_path: str | Path) -> None:
        super().__init__()
        self.log_path = log_path

    def before_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        """Log incoming customer message at the start of an agent turn."""
        messages = state.get("messages", []) if isinstance(state, dict) else []
        if messages and isinstance(messages[-1], HumanMessage):
            text = _extract_text(messages[-1].content)
            log_event(
                self.log_path,
                "message_in",
                level="INFO",
                thread_id=_current_thread_id(),
                text=text,
                chars=len(text),
            )
        return None

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Any],
    ) -> ToolMessage | Any:
        """Measure, log, and safeguard every tool invocation."""
        tool_call = request.tool_call
        tool_name = tool_call.get("name", "unknown")
        args = tool_call.get("args", {})
        call_id = tool_call.get("id", "")
        thread_id = _current_thread_id()
        start = time.perf_counter()

        try:
            result = handler(request)
        except Exception as exc:
            ms = int((time.perf_counter() - start) * 1000)
            log_event(
                self.log_path,
                "tool_call",
                level="INFO",
                thread_id=thread_id,
                tool=tool_name,
                args=args,
                ok=False,
                ms=ms,
            )
            log_event(
                self.log_path,
                "error",
                level="ERROR",
                thread_id=thread_id,
                where=tool_name,
                error=str(exc),
            )
            return ToolMessage(
                content=(
                    f"Tool error in {tool_name}: {exc}. "
                    "Please apologize to the customer and offer to create a support ticket."
                ),
                tool_call_id=call_id,
                name=tool_name,
            )

        ms = int((time.perf_counter() - start) * 1000)
        ok = getattr(result, "status", None) != "error"
        log_event(
            self.log_path,
            "tool_call",
            level="INFO",
            thread_id=thread_id,
            tool=tool_name,
            args=args,
            ok=ok,
            ms=ms,
        )
        if not ok:
            log_event(
                self.log_path,
                "error",
                level="ERROR",
                thread_id=thread_id,
                where=tool_name,
                error=_extract_text(getattr(result, "content", "Tool failed")),
            )
        return result

    def after_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        """Log final assistant reply at the end of an agent turn."""
        messages = state.get("messages", []) if isinstance(state, dict) else []
        if messages and isinstance(messages[-1], AIMessage):
            text = _extract_text(messages[-1].content)
            log_event(
                self.log_path,
                "message_out",
                level="INFO",
                thread_id=_current_thread_id(),
                text=text,
            )
        return None


def _make_tools(store: Store) -> list[Any]:
    """Create the 5 LangChain tools bound to a specific Store instance."""

    @tool
    def get_order(order_id: str) -> str:
        """Look up a QuickBasket order by ID (for example 'QB-1001' or 'qb1001').

        Use this when the customer asks about order status, items, delivery note, or dates.
        order_id: The order identifier provided by the customer.
        """
        order = store.get_order(order_id)
        if order is None:
            return "not found"
        return json.dumps(order, ensure_ascii=False)

    @tool
    def find_products(query: str) -> str:
        """Search QuickBasket's product catalog by partial product name or SKU.

        Use this when the customer asks about item availability, stock, or prices.
        query: Search keyword or SKU text (returns at most 5 matching products).
        """
        products = store.find_products(query)
        return json.dumps(products, ensure_ascii=False)

    @tool
    def check_refund(order_id: str, sku: str, reason: str) -> str:
        """Check whether a specific item in an order is eligible for a refund and calculate the amount.

        Always call this before promising a refund or calling issue_refund.
        order_id: Order ID (e.g., 'QB-1001').
        sku: Product SKU inside the order (e.g., 'F-102').
        reason: One of damaged, wrong_item, missing, expired, not_working, changed_mind.
        """
        result = store.check_refund(order_id, sku, reason)
        return json.dumps(result, ensure_ascii=False)

    @tool
    def issue_refund(order_id: str, sku: str, reason: str) -> str:
        """Issue a refund for one item line in a delivered order after checking eligibility.

        Use this only when the customer asks for a refund and check_refund shows eligible.
        order_id: Order ID (e.g., 'QB-1001').
        sku: Product SKU inside the order (e.g., 'F-102').
        reason: One of damaged, wrong_item, missing, expired, not_working, changed_mind.
        """
        result = store.issue_refund(order_id, sku, reason)
        return json.dumps(result, ensure_ascii=False)

    @tool
    def create_ticket(
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> str:
        """Create a support ticket for human staff follow-up.

        Use this for cancellations, complaints, unresolved issues, or when a tool fails.
        summary: Short 1 to 200 character description of the customer issue.
        category: One of order_status, refund, delivery_problem, product_question, complaint, other.
        priority: One of low, normal, high, urgent.
        order_id: Optional related order ID (e.g., 'QB-1005'), or None if unrelated to an order.
        """
        result = store.create_ticket(summary, category, priority, order_id=order_id)
        return json.dumps(result, ensure_ascii=False)

    return [get_order, find_products, check_refund, issue_refund, create_ticket]


def build_agent(
    model: Any,
    store: Store,
    checkpointer: Any = None,
    log_path: str | Path = "logs/copilot.jsonl",
) -> Any:
    """Build and return the QuickBasket LangChain 1.x support agent."""
    saver = checkpointer if checkpointer is not None else InMemorySaver()
    tools = _make_tools(store)
    system_prompt = _build_system_prompt(store.today.isoformat())
    middleware = [_LoggingAndToolErrorMiddleware(log_path)]

    return create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        middleware=middleware,
        checkpointer=saver,
    )
