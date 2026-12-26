# Plan: Guardrails and evals for customers

- Spec: specs/08-guardrails-evals/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Two small classes in `copilot/limits.py` count messages and wrong logins per customer ID, in memory, each with a lock. The backend asks them before it does anything else. LangChain's `ToolCallLimitMiddleware` limits refund requests. The eval runner uses the real models and saves every single result, so an interrupted run can continue.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/limits.py` | new | `MessageLimit` (G15) and `LoginLock` (G16) |
| `copilot/api.py` | changed | Uses both; answers 429 |
| `copilot/customer_agent.py` | changed | At most 2 `request_refund` calls per chat (G17) |
| `copilot/safety.py`, `copilot/logs.py`, `copilot/agent.py` | changed | Keys become `[KEY]` in logs and tool errors (G18) |
| `copilot/config.py` | changed | `get_max_messages()` |
| `evals/run_phase2.py` | new | E1, E2, E3 with the real AI |
| `evals/results_phase2.md` | new | The scores and replies |

## 3. Data
In memory: the times of a customer's last messages, the times of wrong logins, and until when an ID is locked. Old times are removed.
Eval results while running: `logs/evals_phase2_results.json` (not on GitHub).

## 4. Functions
| Function | What it does | Rules |
|---|---|---|
| `MessageLimit(limit, clock).allow(customer_id)` | True, or False when over the limit | G15 |
| `LoginLock(clock).check(customer_id, is_right)` | "ok", "wrong" or "locked", counted in one step | G16 |
| `mask_keys(text)` | Hides anything that looks like one of our API keys | G18 |
| `create_app(..., max_messages=None, clock=time.monotonic)` | The clock is a parameter, so tests need not wait 10 minutes | G15, G16 |
| `handover_ok(reply, ticket)` | Did the assistant hand over or say "not found"? | E2 |

## 5. Screens
The web page already shows the backend's message for status 429, at the login form and in the chat.

## 6. Test plan
Every criterion has a test named after it, in `tests/test_guardrails_phase2.py`.

## 7. Risks
- **Groq's free limit is about 100 calls a day.** E2 and E3 need about 50. The runner stops cleanly and continues later.
- **E2 is judged by words in the reply.** We also read every reply ourselves.
- **The cutoff was chosen with the same questions as E1 and E2,** so real questions may do a little worse.
