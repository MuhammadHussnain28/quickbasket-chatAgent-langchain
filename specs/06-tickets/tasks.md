# Tasks: Tickets, handover and staff desk

- Plan: specs/06-tickets/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (all): Write failing tests for every criterion | Files: `tests/test_triage.py`, `tests/test_tickets.py`, `tests/test_store.py`, `tests/test_customer_agent.py`, `tests/test_api.py` | Done when: the new tests fail
- [ ] 2 (X3): Save refunds and Phase 1 tickets | Files: `copilot/database.py`, `copilot/store.py` | Done when: the X3 tests and all Phase 1 tests pass
- [ ] 3 (R19 to R23): Triage | Files: `copilot/triage.py` | Done when: `tests/test_triage.py` passes
- [ ] 4 (T1 to T7, T11): The ticket desk and handover | Files: `copilot/tickets.py` | Done when: the desk tests pass
- [ ] 5 (T8, T9, T12, A11): Connect the assistant and the backend | Files: `copilot/customer_agent.py`, `copilot/api.py` | Done when: the chat and backend tests pass
- [ ] 6 (T11): The staff commands | Files: `copilot/cli.py`, `copilot/config.py` | Done when: the command tests pass
- [ ] 7 (all): Try it with the real AI | Files: none | Done when: the steps from the assignment behave as described
- [ ] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green
