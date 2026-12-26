"""Structured JSON Lines logging with recursive PII masking and summaries."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_keys, mask_pii


# Lets one thread write at a time, so lines from two chats never mix. Holds no data.
_WRITE_LOCK = threading.Lock()


def _sanitize_value(value: Any) -> Any:
    """Recursively mask personal data inside strings, dicts, and lists."""
    if isinstance(value, str):
        return mask_pii(mask_keys(value))
    if isinstance(value, dict):
        return {str(k): _sanitize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item) for item in value]
    return value


def log_event(
    path: str | Path,
    event: str,
    level: str = "INFO",
    **fields: Any,
) -> dict[str, Any]:
    """Write one masked JSON line to path and return the logged dictionary."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    entry: dict[str, Any] = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "event": event,
    }

    thread_id = fields.pop("thread_id", None)
    if thread_id is not None:
        entry["thread_id"] = _sanitize_value(thread_id)

    for key, value in fields.items():
        sanitized = _sanitize_value(value)
        if key == "text" and isinstance(sanitized, str):
            limit = 200 if event == "guardrail_blocked" else 500
            sanitized = sanitized[:limit]
        entry[key] = sanitized

    with _WRITE_LOCK, target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    return entry


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Return exact summary counters across all events in a JSONL log file."""
    summary = {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }

    target = Path(path)
    if not target.exists():
        return summary

    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        entry = json.loads(line)
        event = entry.get("event")

        if event == "message_in":
            summary["messages_in"] += 1
        elif event == "message_out":
            summary["messages_out"] += 1
        elif event == "tool_call":
            summary["tool_calls"] += 1
            if entry.get("ok") is False:
                summary["tool_errors"] += 1
        elif event in {"guardrail_blocked", "prompt_leak_blocked"}:
            summary["blocked"] += 1
        elif event == "approval" and entry.get("tool") == "issue_refund":
            decision = entry.get("decision")
            if decision in {"approve", "auto"}:
                summary["refunds_approved"] += 1
            elif decision == "reject":
                summary["refunds_rejected"] += 1

        if entry.get("level") == "ERROR":
            summary["errors"] += 1

    return summary
