"""Unit tests for structured JSON Lines logging (L1 to L7)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from copilot.logs import log_event, summarize_logs


def test_L1a_log_event_writes_valid_jsonl_with_required_fields(tmp_path: Path) -> None:
    """log_event creates parent directories, writes 1 JSON line, and returns the entry."""
    log_file = tmp_path / "nested_logs" / "copilot.jsonl"

    entry = log_event(
        log_file,
        "message_in",
        level="INFO",
        thread_id="chat-101",
        text="Where is my order?",
        chars=18,
    )

    assert log_file.exists()
    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1

    parsed = json.loads(lines[0])
    assert parsed == entry
    assert "time" in parsed
    assert parsed["level"] == "INFO"
    assert parsed["event"] == "message_in"
    assert parsed["thread_id"] == "chat-101"
    assert parsed["text"] == "Where is my order?"
    assert parsed["chars"] == 18


def test_L4a_log_event_masks_pii_recursively_and_truncates(tmp_path: Path) -> None:
    """log_event masks PII inside nested dicts/lists and truncates message text."""
    log_file = tmp_path / "copilot.jsonl"
    long_msg = ("Call 0300-1234567 CNIC 42101-1234567-1 email ali@example.com. " * 15).strip()

    entry = log_event(
        log_file,
        "message_in",
        thread_id="chat-pii",
        text=long_msg,
        args={"note": "Brother 0333-7654321", "emails": ["test@example.com"]},
    )

    raw_line = log_file.read_text(encoding="utf-8")
    assert "0300-1234567" not in raw_line
    assert "42101-1234567-1" not in raw_line
    assert "ali@example.com" not in raw_line
    assert "0333-7654321" not in raw_line
    assert "test@example.com" not in raw_line
    assert "[PHONE]" in entry["text"]
    assert len(entry["text"]) <= 500
    assert entry["args"]["note"] == "Brother [PHONE]"
    assert entry["args"]["emails"] == ["[EMAIL]"]

    blocked = log_event(
        log_file,
        "guardrail_blocked",
        level="WARNING",
        thread_id="chat-pii",
        rule="too_long",
        text="A" * 350,
    )
    assert len(blocked["text"]) <= 200


def test_L7a_summarize_logs_counts_all_event_types(tmp_path: Path) -> None:
    """summarize_logs returns exact counts across all required metrics."""
    log_file = tmp_path / "copilot.jsonl"

    log_event(log_file, "message_in", thread_id="c1", text="hi", chars=2)
    log_event(log_file, "message_out", thread_id="c1", text="hello")
    log_event(log_file, "tool_call", thread_id="c1", tool="get_order", args={}, ok=True, ms=3)
    log_event(log_file, "tool_call", thread_id="c1", tool="check_refund", args={}, ok=True, ms=2)
    log_event(log_file, "tool_call", thread_id="c1", tool="get_order", args={}, ok=False, ms=1)
    log_event(log_file, "error", level="ERROR", thread_id="c1", where="get_order", error="boom")
    log_event(log_file, "guardrail_blocked", level="WARNING", thread_id="c2", rule="jailbreak", text="x")
    log_event(log_file, "prompt_leak_blocked", level="WARNING", thread_id="c2")
    log_event(log_file, "approval", thread_id="c1", tool="issue_refund", decision="approve", reason="valid")
    log_event(log_file, "approval", thread_id="c1", tool="issue_refund", decision="reject", reason="no")
    log_event(log_file, "message_in", thread_id="c2", text="next", chars=4)
    log_event(log_file, "message_out", thread_id="c2", text="ok")

    summary = summarize_logs(log_file)
    assert summary == {
        "messages_in": 2,
        "messages_out": 2,
        "tool_calls": 3,
        "tool_errors": 1,
        "blocked": 2,
        "refunds_approved": 1,
        "refunds_rejected": 1,
        "errors": 1,
    }


def test_L7b_summarize_logs_missing_file_returns_zeros(tmp_path: Path) -> None:
    """summarize_logs returns all zeros when the log file does not exist."""
    missing = tmp_path / "does_not_exist.jsonl"
    assert summarize_logs(missing) == {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }


def test_L1b_many_writers_at_once_lose_no_lines(tmp_path: Path) -> None:
    """The website has many customers at once, so parallel log lines must all survive."""
    log_path = tmp_path / "log.jsonl"
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: log_event(log_path, "message_in", text="x" * 200, n=n), range(1000)))
    numbers = {json.loads(line)["n"] for line in log_path.read_text(encoding="utf-8").splitlines()}
    assert numbers == set(range(1000))
