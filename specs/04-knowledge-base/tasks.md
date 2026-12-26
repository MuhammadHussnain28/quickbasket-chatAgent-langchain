# Tasks: Help center knowledge base

- Plan: specs/04-knowledge-base/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (K1 to K8): Write `FakePinecone` and one failing test per criterion | Files: `tests/fakes.py`, `tests/test_knowledge.py` | Done when: the new tests fail because `copilot/knowledge.py` does not exist yet
- [ ] 2 (K1, K2): Load and cut the pages | Files: `copilot/knowledge.py` | Done when: the K1 and K2 tests pass
- [ ] 3 (K3 to K5): Build the index | Files: `copilot/knowledge.py`, `copilot/config.py` | Done when: the K3 and K5 tests pass
- [ ] 4 (K6 to K8): Search with the cutoff | Files: `copilot/knowledge.py` | Done when: the K6, K7 and K8 tests pass
- [ ] 5 (K5, K6): Add the `rebuild-index` and `search` commands | Files: `copilot/cli.py` | Done when: both command tests pass
- [ ] 6 (K5 to K7): Try it with real Gemini and Pinecone, and choose the cutoff | Files: `specs/04-knowledge-base/plan.md`, `.env.example` | Done when: two rebuilds give the same numbers and the searches from the assignment behave as described
- [ ] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green
