# Tasks: Guardrails and evals for customers

- Plan: specs/08-guardrails-evals/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (all): Write failing tests | Files: `tests/test_guardrails_phase2.py` | Done when: the new tests fail
- [ ] 2 (G15, G16): The limits | Files: `copilot/limits.py`, `copilot/api.py`, `copilot/config.py` | Done when: the G15 and G16 tests pass
- [ ] 3 (G17, G18): Refund limit and hidden keys | Files: `copilot/customer_agent.py`, `copilot/safety.py`, `copilot/logs.py`, `copilot/agent.py` | Done when: the G17 and G18 tests pass
- [ ] 4 (E1 to E3): The eval runner | Files: `evals/run_phase2.py` | Done when: its test passes
- [ ] 5 (E1 to E3): Run it with the real AI and read every reply | Files: `evals/results_phase2.md` | Done when: E1 at least 17, E2 at least 9, E3 10
- [ ] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green
