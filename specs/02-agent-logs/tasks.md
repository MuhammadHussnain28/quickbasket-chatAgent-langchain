# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (L1 to L7, R24 to R28): Write failing unit tests in `tests/test_logs.py` and `tests/test_agent.py` | Files: `tests/test_logs.py`, `tests/test_agent.py` | Done when: `uv run pytest` collects the new tests and fails because `copilot/logs.py` and `copilot/agent.py` do not exist yet
- [x] 2 (L1 to L7): Implement `log_event` and `summarize_logs` in `copilot/logs.py` | Files: `copilot/logs.py` | Done when: all tests in `tests/test_logs.py` pass
- [x] 3 (R24 to R29, L5): Implement `TOOL_NAMES`, the 5 store tools, system prompt, middleware, and `build_agent` in `copilot/agent.py` | Files: `copilot/agent.py` | Done when: all tests in `tests/test_agent.py` and `tests/test_logs.py` pass
- [x] 4 (R27, L8): Implement terminal `chat` and `logs` commands in `copilot/cli.py` | Files: `copilot/cli.py` | Done when: interactive chat and `logs --last 20` work cleanly
- [x] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green
