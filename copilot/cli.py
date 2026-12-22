"""Terminal CLI for QuickBasket Support Copilot (chat and logs)."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from copilot.agent import build_agent
from copilot.config import get_model
from copilot.logs import summarize_logs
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
            user_input = input("\nCustomer: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() == "exit":
            print("Goodbye.")
            break
        if user_input.lower() == "new":
            thread_id = uuid.uuid4().hex[:8]
            print(f"\nStarted new chat. [Chat ID: {thread_id}]")
            continue

        config = {"configurable": {"thread_id": thread_id}}
        seen_tool_ids: set[str] = set()

        try:
            for update in agent.stream(
                {"messages": [HumanMessage(content=user_input)]},
                config=config,
                stream_mode="updates",
            ):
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

            final_state = agent.get_state(config)
            reply = _extract_reply_text(final_state.values.get("messages", []))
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


def main(argv: list[str] | None = None) -> None:
    """Entry point for `python -m copilot.cli`."""
    parser = argparse.ArgumentParser(prog="copilot.cli", description="QuickBasket Support Copilot CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("chat", help="Start interactive support chat")

    logs_parser = subparsers.add_parser("logs", help="View log summary or recent log lines")
    logs_parser.add_argument("--last", type=int, default=None, help="Show the last N log lines")

    args = parser.parse_args(argv)
    if args.command == "chat":
        run_chat()
    elif args.command == "logs":
        run_logs(last=args.last)


if __name__ == "__main__":
    main()
