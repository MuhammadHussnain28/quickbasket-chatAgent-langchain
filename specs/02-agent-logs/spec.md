# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket support staff need an interactive terminal chat assistant that looks up real store data using fixed tools, remembers context within a chat, handles tool errors gracefully, and records every event in a privacy-safe log with easy summaries.

## 2. User stories
- As a support staff member, I want an AI assistant that uses real store tools and store policies, so that customers receive accurate answers without invented order facts.
- As a support staff member, I want each chat session to remember earlier messages while staying separate from other chats, so that I can answer follow-up questions and switch customers cleanly.
- As a support manager, I want every message, tool call, and error written to a structured log without leaking personal data or API keys, so that I can audit chats and view summaries from the terminal.

## 3. Rules
- R24: The copilot exposes exactly 5 tools: `get_order`, `find_products`, `check_refund`, `issue_refund`, and `create_ticket`, with exact input parameter names.
- R25: The system instructions include the store policies text, today's date, and behavior rules: always use tools for order/product/refund facts and never invent them; always check refund eligibility before promising a refund; reply in the customer's language (English, Urdu, or Roman Urdu); talk only about QuickBasket; create a ticket when a problem cannot be solved directly.
- R26: Each chat remembers earlier messages under its own chat ID. Different chat IDs share no memory. Staff can start a fresh chat at any time.
- R27: Staff interact via a terminal chat command that shows which tools are running while working, displays the final reply only after the run finishes (not word-by-word), starts a new chat on `new`, and exits on `exit`.
- R28: If any tool raises an error, the copilot does not crash; it logs the error, apologizes, offers to create a ticket, and lets the chat continue.
- R29: The AI model is configured outside the agent and passed in; no API key appears anywhere in code.
- L1: All events go into one JSON Lines log file, one JSON object per line.
- L2: Every log line contains `time` (ISO format), `level` (`INFO`, `WARNING`, or `ERROR`), `event`, and `thread_id` when inside a chat.
- L3: Supported events are `message_in` (INFO), `message_out` (INFO), `tool_call` (INFO), `approval` (INFO), `guardrail_blocked` (WARNING), `prompt_leak_blocked` (WARNING), `chat_flagged` (WARNING), and `error` (ERROR).
- L4: Personal data is masked in every log field (including nested dicts and lists), API keys are never logged, and message text is cut to at most 500 characters (`guardrail_blocked` text to at most 200 characters).
- L5: Every `tool_call` log line records `tool`, `args` (masked), `ok` (`true` or `false`), and `ms` (milliseconds).
- L6: Staff approval decisions (`approval`) record `tool`, `decision` (`approve`, `reject`, or `auto`), and `reason`.
- L7: A log summary counts: `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, and `errors`. A missing log file returns all zeros.
- L8: Staff can print the log summary and the last N log lines in an easy-to-read format from the terminal.

## 4. Acceptance criteria
- R24-a: Given the built agent, when inspecting its tool names, then they are `["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]`.
- R24-b: Given a scripted model calling `get_order("qb1001")`, `find_products("rice")`, `check_refund("QB-1001", "F-102", "damaged")`, `issue_refund("QB-1003", "E-401", "damaged")`, or `create_ticket("Rider rude", "complaint", "high", "QB-1005")`, when invoked, then each store method runs with the exact arguments and returns its store result.
- R25-a: Given the built agent, when a user sends a message, then the system message received by the model contains the store policies text (such as `Rs 150` delivery fee) and today's date (`2026-12-21`).
- R26-a: Given thread `"chat-1"`, when message 1 mentions `"QB-1001"` and message 2 asks `"And what was in it?"`, then the model receives message 1's history on turn 2; given thread `"chat-2"`, it does not receive `"chat-1"`'s messages.
- R28-a: Given a tool that raises an unexpected error, when the agent runs that tool, then the chat finishes gracefully without raising an unhandled exception, and logs both `tool_call` (`ok: false`) and `error` (`level: ERROR`).
- L1-a: Given multiple logged events, when reading the log file, then each line parses as a valid JSON object containing `time`, `level`, and `event`.
- L4-a: Given a `message_in` or `tool_call` containing phone `0300-1234567`, CNIC `42101-1234567-1`, email `ali@example.com`, or a 600-character message, when logged, then PII is replaced with `[PHONE]`, `[CNIC]`, `[EMAIL]` even inside nested dicts/lists and text is truncated to 500 characters.
- L5-a: Given a tool execution during an agent run, when the run finishes, then the log contains `message_in`, `tool_call` (with `tool`, `args`, `ok`, `ms`, and `thread_id`), and `message_out`.
- L7-a: Given a log file with 2 `message_in`, 2 `message_out`, 3 `tool_call` (1 with `ok: false`), 1 `guardrail_blocked`, 1 `prompt_leak_blocked`, 1 `approval` (`approve`), 1 `approval` (`reject`), and 1 `ERROR` line, when summarized, then counts are `messages_in=2`, `messages_out=2`, `tool_calls=3`, `tool_errors=1`, `blocked=2`, `refunds_approved=1`, `refunds_rejected=1`, `errors=1`.
- L7-b: Given a missing log file path, when summarized, then all 8 counters equal `0`.

## 5. Edge cases
- Calling `log_event` when the parent directory (`logs/`) does not exist yet must create the directory automatically.
- Blank lines or trailing newlines in the `.jsonl` log file must not break `summarize_logs`.
- Two agents built with two separate `Store` instances and checkpointers must not share chat histories or store state.
- Passing `order_id=""` or `None` to `create_ticket` tool must create a ticket with `order_id=None`.

## 6. Not included
- Input jailbreak blocking, 3-strikes flagging, prompt leak canary checks, PII middleware, human approval pause on `issue_refund`, and call limits (Feature 3)
- Ticket triage structured output command (Bonus)
- Persisting chat memory or store records after program exit

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Should the terminal chat stream tokens word-by-word? | No. Show tool steps while working, and display the final reply only after the run ends (needed for Feature 3 output safety checks). |
| What happens when `logs --last 20` runs if fewer than 20 lines exist? | Print all available lines cleanly; if no log exists yet, show a friendly message. |

## 8. Change log
- v1 (2026-12-22): first version
