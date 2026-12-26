# Tasks: Customer agent and backend

- Plan: specs/05-customer-agent/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (A1 to A12): Write one failing test per criterion | Files: `tests/test_customer_agent.py`, `tests/test_api.py` | Done when: the new tests fail because the code does not exist yet
- [x] 2 (G1 to G7, G9, A12): Share the Phase 1 guardrails | Files: `copilot/agent.py` | Done when: all Phase 1 tests pass unchanged
- [x] 3 (A1): Customers and login check | Files: `copilot/customer_agent.py` | Done when: the A1-a test passes
- [x] 4 (A3 to A7, A9): The 8 tools, instructions and `chat_once` | Files: `copilot/customer_agent.py`, `copilot/tickets.py` | Done when: `tests/test_customer_agent.py` passes
- [x] 5 (A2, A8, A10 to A12): The backend | Files: `copilot/api.py`, `copilot/config.py` | Done when: `tests/test_api.py` passes
- [x] 6 (all): Try it with the real AI | Files: none | Done when: the 5 messages from the assignment behave as described
- [x] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green
