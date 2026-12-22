# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md

## 1. Approach
Build structured JSON Lines logging (`log_event`, `summarize_logs`) in `copilot/logs.py`, wrap the 5 `Store` methods as LangChain tools inside `build_agent` in `copilot/agent.py`, attach custom logging and tool-error middleware using LangChain 1.x `create_agent` + LangGraph `InMemorySaver`, and build the terminal `chat` and `logs` interface in `copilot/cli.py`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/logs.py` | new | Recursive PII masking in logs, JSONL writer (`log_event`), and counter (`summarize_logs`) |
| `copilot/agent.py` | new | `TOOL_NAMES`, 5 store tools, system prompt from `data/policies.md`, logging + tool-error middleware, `build_agent` |
| `copilot/cli.py` | new | Terminal `chat` loop (streams tool steps, prints final reply, `new`, `exit`) and `logs` / `logs --last N` commands |
| `tests/test_logs.py` | new | Unit tests for L1 to L7 logging format, masking, truncation, and summary counts |
| `tests/test_agent.py` | new | Unit tests for R24 to R28, L5 (5 tools, policy prompt, thread memory, broken tool resilience, agent event logs) |

## 3. Data
```json
{"time": "2026-12-21T14:05:09", "level": "INFO", "event": "tool_call", "thread_id": "chat-1", "tool": "get_order", "args": {"order_id": "qb1001"}, "ok": true, "ms": 2}
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `log_event(path, event, level="INFO", **fields)` | log file path, event, level, extra fields | writes 1 JSONL line and returns masked dict | L1 to L6 |
| `summarize_logs(path)` | log file path | dict with 8 summary integer counters | L7 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | model, `Store`, optional checkpointer, log path | compiled LangChain agent with 5 tools, memory, and middleware | R24 to R29, L5 |
| `cli.py` (`chat`, `logs`) | CLI args (`chat`, `logs`, `--last 20`) | interactive terminal chat or printed summary/log lines | R27, L8 |

## 5. Screens
Terminal CLI (`uv run python -m copilot.cli chat` and `uv run python -m copilot.cli logs [--last 20]`). While the agent runs, tool steps print as `...using <tool_name>`, followed by the final reply after the run completes.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_L1a_log_event_writes_valid_jsonl_with_required_fields` | L1-a | `tests/test_logs.py` |
| `test_L4a_log_event_masks_pii_recursively_and_truncates` | L4-a | `tests/test_logs.py` |
| `test_L7a_summarize_logs_counts_all_event_types` | L7-a | `tests/test_logs.py` |
| `test_L7b_summarize_logs_missing_file_returns_zeros` | L7-b | `tests/test_logs.py` |
| `test_R24a_agent_exposes_exact_five_tool_names` | R24-a | `tests/test_agent.py` |
| `test_R24b_all_five_tools_execute_store_methods` | R24-b | `tests/test_agent.py` |
| `test_R25a_system_prompt_includes_policies_and_today` | R25-a | `tests/test_agent.py` |
| `test_R26a_memory_persists_per_thread_and_isolates_threads` | R26-a | `tests/test_agent.py` |
| `test_R28a_broken_tool_does_not_crash_and_logs_error` | R28-a | `tests/test_agent.py` |
| `test_L5a_agent_run_logs_message_in_tool_call_and_message_out` | L5-a | `tests/test_agent.py` |

## 7. Risks
- **Tool error halting the graph:** Uncaught exceptions inside tools abort LangGraph runs. Mitigation: wrap tool execution in middleware catching exceptions, logging `tool_call` (`ok: false`) + `error`, and returning a safe error `ToolMessage` to the model.
- **Unmasked PII in tool args or nested dicts:** Logging raw `args` or nested structures could expose phone numbers/CNICs. Mitigation: apply `mask_pii` recursively across dicts, lists, and strings inside `log_event`.
- **Middleware order:** Logging `message_in` / `message_out` hooks must align with Feature 3 guardrails later. We document middleware sequence explicitly in `copilot/agent.py` (`logging -> tool error handling`).
