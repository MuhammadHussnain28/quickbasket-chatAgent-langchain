"""Terminal CLI for QuickBasket Support Copilot (chat with HITL approval and logs)."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from copilot.agent import build_agent
from copilot.config import (
    get_embeddings,
    get_index_name,
    get_min_score,
    get_model,
    get_vector_client,
)
from copilot.knowledge import HelpSearch, build_index
from copilot.logs import log_event, summarize_logs
from copilot.store import Store

DEFAULT_LOG_PATH = Path("logs/copilot.jsonl")


def _extract_reply_text(messages: list[Any]) -> str:
    """Extract the final assistant text from agent state messages."""
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            content = msg.content
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                parts = [
                    item["text"] if isinstance(item, dict) and "text" in item else str(item)
                    for item in content
                ]
                return "\n".join(parts)
    return ""


def _stream_turn(
    agent: Any,
    payload: Any,
    config: dict[str, Any],
    seen_tool_ids: set[str],
) -> None:
    """Stream agent updates and print tool names while working."""
    for update in agent.stream(payload, config=config, stream_mode="updates"):
        if not isinstance(update, dict):
            continue
        for node_output in update.values():
            if not isinstance(node_output, dict):
                continue
            for msg in node_output.get("messages", []):
                if isinstance(msg, AIMessage) and msg.tool_calls:
                    for tc in msg.tool_calls:
                        tc_id = str(tc.get("id") or f"{tc.get('name')}-{len(seen_tool_ids)}")
                        if tc_id not in seen_tool_ids:
                            seen_tool_ids.add(tc_id)
                            print(f"  ...using {tc.get('name')}")


def _prompt_staff_decisions(
    interrupts: tuple[Any, ...],
    thread_id: str,
    log_path: Path,
) -> list[dict[str, Any]]:
    """Prompt staff to approve or reject pending refund calls and log each decision (G8, L6)."""
    decisions: list[dict[str, Any]] = []
    for interrupt in interrupts:
        value = getattr(interrupt, "value", interrupt)
        action_requests = value.get("action_requests", []) if isinstance(value, dict) else []
        for req in action_requests:
            tool_name = req.get("name", "issue_refund")
            args = req.get("args", {})
            print(f"\n[Approval Required] {tool_name} -> {json.dumps(args, ensure_ascii=False)}")

            while True:
                choice = input("  Decision (approve/reject): ").strip().lower()
                if choice in {"approve", "reject"}:
                    break
                print("  Please type 'approve' or 'reject'.")

            reason = input("  Reason: ").strip() or (
                "Approved by staff" if choice == "approve" else "Rejected by staff"
            )
            log_event(
                log_path,
                "approval",
                level="INFO",
                thread_id=thread_id,
                tool=tool_name,
                decision=choice,
                reason=reason,
            )
            if choice == "approve":
                decisions.append({"type": "approve"})
            else:
                decisions.append({"type": "reject", "message": f"Rejected by staff: {reason}"})
    return decisions


def run_chat(log_path: Path = DEFAULT_LOG_PATH) -> None:
    """Run the interactive staff support chat in the terminal."""
    try:
        model = get_model()
    except Exception as exc:
        print(f"Startup error: {exc}", file=sys.stderr)
        sys.exit(1)

    store = Store()
    agent = build_agent(model, store, log_path=log_path)
    thread_id = uuid.uuid4().hex[:8]

    print("QuickBasket Support Copilot (type 'new' for a new chat, 'exit' to quit)")
    print(f"[Chat ID: {thread_id}]")

    while True:
        try:
            user_input = input("\nCustomer: ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        cleaned = user_input.strip()
        if cleaned.lower() == "exit":
            print("Goodbye.")
            break
        if cleaned.lower() == "new":
            thread_id = uuid.uuid4().hex[:8]
            print(f"\nStarted new chat. [Chat ID: {thread_id}]")
            continue

        config = {"configurable": {"thread_id": thread_id}}
        seen_tool_ids: set[str] = set()

        try:
            _stream_turn(
                agent,
                {"messages": [HumanMessage(content=user_input)]},
                config,
                seen_tool_ids,
            )
            state = agent.get_state(config)
            while state.interrupts:
                decisions = _prompt_staff_decisions(state.interrupts, thread_id, log_path)
                _stream_turn(agent, Command(resume={"decisions": decisions}), config, seen_tool_ids)
                state = agent.get_state(config)

            reply = _extract_reply_text(state.values.get("messages", []))
            print(f"Copilot: {reply}")
        except Exception as exc:
            print(f"Copilot: Sorry, something went wrong ({exc}). Please try again.")


def run_logs(last: int | None = None, log_path: Path = DEFAULT_LOG_PATH) -> None:
    """Print the log summary or the last N log entries in readable form."""
    if last is None:
        summary = summarize_logs(log_path)
        print("QuickBasket Log Summary")
        print("-" * 28)
        for key, value in summary.items():
            print(f"{key:18s}: {value}")
        return

    if not log_path.exists():
        print("No log file found yet.")
        return

    lines = [line.strip() for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        print("Log file is empty.")
        return

    for raw in lines[-last:]:
        entry = json.loads(raw)
        ts = entry.get("time", "")
        level = entry.get("level", "INFO")
        event = entry.get("event", "")
        tid = entry.get("thread_id", "-")
        extras = {
            k: v for k, v in entry.items() if k not in {"time", "level", "event", "thread_id"}
        }
        details = json.dumps(extras, ensure_ascii=False) if extras else ""
        print(f"[{ts}] {level:7s} {event:20s} (chat={tid}) {details}")


def run_rebuild_index() -> None:
    """Rebuild the help center index from the pages in data/help (K5)."""
    print("Rebuilding the help index. This takes a moment...")
    counts = build_index(get_vector_client(), get_embeddings(), collection=get_index_name())
    print(f"Pages: {counts['pages']}, chunks: {counts['chunks']}")


def run_search(question: str) -> None:
    """Print the 3 closest help chunks with their scores, to learn and to tune the cutoff."""
    search = HelpSearch(
        get_vector_client(),
        get_embeddings(),
        collection=get_index_name(),
        min_score=get_min_score(),
    )
    results = search.top_chunks(question)
    for number, result in enumerate(results, start=1):
        body = result["text"].split("\n", 1)[-1].replace("\n", " ")
        print(f"{number}. score {result['score']:.3f}  {result['source']}\n   {body}")
    found = bool(results) and results[0]["score"] >= search.min_score
    print(f"Cutoff: {search.min_score}  Result: {'FOUND' if found else 'NOT FOUND'}")


def _run_or_exit(command: Callable[[], None]) -> None:
    """Run a help center command and show a short message instead of a long error."""
    try:
        command()
    except Exception as exc:
        print(f"Help center error: {exc}", file=sys.stderr)
        sys.exit(1)


def main(argv: list[str] | None = None) -> None:
    """Entry point for `python -m copilot.cli`."""
    parser = argparse.ArgumentParser(prog="copilot.cli", description="QuickBasket Support Copilot CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("chat", help="Start interactive support chat")

    logs_parser = subparsers.add_parser("logs", help="View log summary or recent log lines")
    logs_parser.add_argument("--last", type=int, default=None, help="Show the last N log lines")

    subparsers.add_parser("rebuild-index", help="Rebuild the help center index")

    search_parser = subparsers.add_parser("search", help="Search the help center, with scores")
    search_parser.add_argument("question", help="The question to search for")

    args = parser.parse_args(argv)
    if args.command == "chat":
        run_chat()
    elif args.command == "logs":
        run_logs(last=args.last)
    elif args.command == "rebuild-index":
        _run_or_exit(run_rebuild_index)
    elif args.command == "search":
        _run_or_exit(lambda: run_search(args.question))


if __name__ == "__main__":
    main()
