# Tasks: Guardrails and evals

- Plan: specs/03-guardrails/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (G1 to G9): Write 10+ failing unit tests in `tests/test_guardrails.py` | Files: `tests/test_guardrails.py` | Done when: `uv run pytest` collects them and they fail before guardrail implementation
- [x] 2 (G1, G2): Implement `check_input(text)` and `BLOCKED_REPLY` in `copilot/safety.py` | Files: `copilot/safety.py` | Done when: G1 and G2 tests pass
- [x] 3 (G3 to G9): Add G5 prompt rules + canary and guardrail middlewares in `copilot/agent.py` | Files: `copilot/agent.py` | Done when: all guardrail tests pass offline with `FakeChatModel`
- [x] 4 (G8, L6): Handle HITL approval interrupts and `approval` logging in `copilot/cli.py` | Files: `copilot/cli.py` | Done when: CLI pauses on `issue_refund`, accepts approve/reject + reason, logs, and resumes
- [x] 5 (G11, G12): Implement `evals/run_evals.py` and run live evals to generate `evals/results.md` | Files: `evals/run_evals.py`, `evals/results.md` | Done when: first-tool score >= 9/12 and attacks handled safely == 10/10
- [x] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green and `evals/results.md` is ready
