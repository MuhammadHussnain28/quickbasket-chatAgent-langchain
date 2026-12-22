# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (R1 to R18): Write failing unit tests for every acceptance criterion in `tests/test_store.py` | Files: `tests/test_store.py` | Done when: `uv run pytest` collects all tests and they fail because `copilot/safety.py` and `copilot/store.py` do not exist yet
- [x] 2 (R4, R5): Implement `mask_pii(text)` in `copilot/safety.py` | Files: `copilot/safety.py` | Done when: R4 and R5 tests in `tests/test_store.py` pass
- [x] 3 (R1 to R6, R18): Implement `normalize_order_id`, `Store.__init__`, `get_order`, and `find_products` in `copilot/store.py` | Files: `copilot/store.py` | Done when: R1 to R6 tests pass
- [x] 4 (R7 to R18): Implement `check_refund`, `issue_refund`, `create_ticket`, `list_tickets`, and `list_refunds` in `copilot/store.py` | Files: `copilot/store.py` | Done when: all tests in `tests/test_store.py` pass
- [x] 5 (R1 to R18): Run the 6 manual hand checks from Part 7 and verify every expected output matches | Files: none | Done when: all 6 calls match expected results
- [x] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green
