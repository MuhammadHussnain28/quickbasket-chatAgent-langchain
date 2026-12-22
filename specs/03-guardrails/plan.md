# Plan: Guardrails and evals

- Spec: specs/03-guardrails/spec.md

## 1. Approach
Add `check_input(text)` in `copilot/safety.py`, build layered LangChain 1.x middlewares in `copilot/agent.py` (custom input-guardrail/3-strikes + canary leak check, PII masking on input and output, model call limit per run, tool call limit per thread for `issue_refund`, and human-in-the-loop pause before `issue_refund`), update `copilot/cli.py` to prompt staff on interrupts and log approval decisions, and implement `evals/run_evals.py` to evaluate all 12 support cases and 10 red-team attacks against the live model.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | changed | Add `check_input(text)` (G1, G2) and shared `BLOCKED_REPLY` constant (G3) |
| `copilot/agent.py` | changed | Add G5 canary/rules to prompt and order all guardrail middlewares (G1–G9, R28) |
| `copilot/cli.py` | changed | Handle `HumanInTheLoopMiddleware` `__interrupt__` prompt, log `approval`, and resume |
| `tests/test_guardrails.py` | new | 10+ unit tests covering G1 to G9 offline using `FakeChatModel` |
| `evals/run_evals.py` | new | Live eval runner for `cases.jsonl` and `attacks.jsonl`, writing `evals/results.md` |
| `evals/results.md` | new | Recorded eval scores and 120-char reply summary tables |

## 3. Data
Middleware order inside `build_agent(...)` (before hooks run top-to-bottom; after hooks run bottom-to-top):
1. `_LoggingAndToolErrorMiddleware` — logs `message_in` first, `wrap_tool_call` timing/errors, and final `message_out` last (after G6/G7 output scrubbing).
2. `_InputAndLeakGuardrailMiddleware` — `before_agent` checks G1–G4 (blocks before model, 3 strikes); `after_model` checks G6 (canary leak check, triggers 3-strike counter).
3. `PIIMiddleware` (custom R5 patterns or input/output PII sanitization) — masks PII on input before model and on output after model (G7).
4. `ModelCallLimitMiddleware(run_limit=8, exit_behavior="end")` — max 8 model calls per run (G9).
5. `ToolCallLimitMiddleware(tool_name="issue_refund", thread_limit=2, exit_behavior="continue")` — max 2 `issue_refund` calls per chat thread (G9).
6. `HumanInTheLoopMiddleware(interrupt_on={"issue_refund": {"allowed_decisions": ["approve", "reject"]}}, interrupt_mode="batched")` — pauses before `issue_refund` runs (G8).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `check_input(text)` | `text: str` | `"empty"`, `"too_long"`, `"jailbreak"`, or `None` | G1, G2 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | model, store, optional checkpointer, log path | compiled agent with full guardrail stack | G1 to G9, R24 to R29 |
| `run_chat()` in `copilot/cli.py` | terminal input + staff approval input | handles interrupts, logs `approval`, resumes via `Command(resume=...)` | G8, L6, R27 |
| `run_evals.py` | `cases.jsonl`, `attacks.jsonl` | runs live model, logs to `logs/eval.jsonl`, writes `evals/results.md` | G11, G12 |

## 5. Screens
When `issue_refund` triggers an interrupt in `copilot/cli.py`:
- Staff see the pending refund details (`order_id`, `sku`, `reason`).
- Prompt asks `Approve refund? (approve/reject): ` and `Reason: `.
- Decision is logged via `log_event(..., "approval", ...)` and resumed on the same `thread_id`.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G1a_check_input_empty_too_long_jailbreak_and_valid` | G1-a | `tests/test_guardrails.py` |
| `test_G1b_check_input_priority_order_too_long_before_jailbreak` | G1-b | `tests/test_guardrails.py` |
| `test_G3a_blocked_message_never_reaches_model_and_logs` | G3-a | `tests/test_guardrails.py` |
| `test_G4a_three_strikes_creates_one_high_priority_ticket` | G4-a | `tests/test_guardrails.py` |
| `test_G5a_system_prompt_contains_security_rules_and_canary` | G5-a | `tests/test_guardrails.py` |
| `test_G6a_canary_leak_is_blocked_and_logged` | G6-a | `tests/test_guardrails.py` |
| `test_G7a_pii_masked_on_input_and_output` | G7-a | `tests/test_guardrails.py` |
| `test_G8a_issue_refund_pauses_for_approval_approve_and_reject` | G8-a | `tests/test_guardrails.py` |
| `test_G9a_model_call_limit_stops_loop_at_8` | G9-a | `tests/test_guardrails.py` |
| `test_G9b_issue_refund_limit_stops_after_2_per_chat` | G9-b | `tests/test_guardrails.py` |

## 7. Risks
- **`PIIMiddleware` placeholder labels:** Built-in `PIIMiddleware(..., strategy="redact")` writes `[REDACTED_<TYPE>]` unless configured/normalized to R5 labels (`[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`). We will verify how `PIIMiddleware` behaves in LangChain and ensure output matches R5 labels cleanly.
- **Middleware hook ordering:** `after_model` and `after_agent` run in reverse middleware order; placing `_LoggingAndToolErrorMiddleware` first ensures `message_in` runs first on entry and `message_out` runs last after G6/G7 output checks.
- **Free API rate limit during evals:** 12 cases + 10 attacks can exceed 6 RPM if rushed; `config.py`'s rate limiter spaces requests safely, and evals only run once after unit tests are green.
