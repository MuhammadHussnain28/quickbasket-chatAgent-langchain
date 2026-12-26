# Plan: Tickets, handover and staff desk

- Spec: specs/06-tickets/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
SQLite, which comes with Python, saves everything in one file. A small `Database` class handles the connection, locking and transactions, and both `Store` (refunds) and `TicketDesk` (tickets) use it. The database itself refuses a second refund of the same item (`UNIQUE`), so even two programs at the same moment cannot pay twice. Handover rules are plain Python and run before the AI answers. The AI only triages.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/database.py` | new | Opens a SQLite file; safe transactions |
| `copilot/triage.py` | new | `TicketTriage`, safety and legal words, `triage_message` |
| `copilot/tickets.py` | rewritten | `TicketDesk` in SQLite, `detect_handover`, `hand_over`, approve and reject |
| `copilot/store.py` | changed | Optional `db_path`; refunds and Phase 1 tickets in SQLite; `AUTO_REFUND_LIMIT` |
| `copilot/customer_agent.py` | changed | `request_refund` pays small refunds; tickets go through `hand_over` |
| `copilot/api.py` | changed | Handover before the AI answers; the T9 ending |
| `copilot/cli.py` | changed | `staff ...` and `triage` commands; the staff copilot saves too |
| `copilot/config.py` | changed | `get_db_path()` |

## 3. Data
Table `refunds`: id, order_id, sku, reason, amount, `UNIQUE(order_id, sku)`.
Table `tickets`: id, customer_id, order_id, category, priority, status, reason, summary, chat_summary, created_at, updated_at, staff_reply, internal_note, sku, amount, refund_reason.
Table `staff_tickets`: the Phase 1 tickets.
The visible number is made from the id: 1 becomes `T-0001` or `RF-0001`.

## 4. Functions
Names from TECH-REQUIREMENTS-PHASE-2 section 4 and TECH-REQUIREMENTS section 4 (triage). Extra helpers:

| Function | What it does | Rules |
|---|---|---|
| `hand_over(desk, model, log, ...)` | Creates the ticket first, then triages it, then logs | T4, T6, T12 |
| `desk.apply_triage(ticket_id, triage)` | Saves the triage result; priority only goes up | T6 |
| `chat_summary(messages)` | The last messages, masked, at most 500 characters | T2 |
| `run_message(...)` | Like `chat_once`, and also tells if a tool broke | A11 |

Order of one chat message: check the token, check for a handover (skip blocked messages), create the ticket, run the assistant, make a tool_error ticket if a tool broke, add the T9 ending.

## 5. Screens
Terminal, for staff: `staff tickets`, `staff ticket T-0001`, `staff reply T-0001 "text"`, `staff status T-0001 resolved`, `staff approve T-0001`, `staff reject T-0001 "reason"`. Also `triage "message"` to try the triage alone.

## 6. Test plan
Every criterion has a test named after it. Triage: `tests/test_triage.py`. Desk, handover rules, approve and reject, staff commands: `tests/test_tickets.py`. Saved refunds: `tests/test_store.py`. Refund requests in a chat: `tests/test_customer_agent.py`. The whole flow with the T9 ending: `tests/test_api.py`.

One Feature 5 test changes, because its rule changed: the milk (Rs 520) is now paid at once instead of becoming a ticket.

## 7. Risks
- **Paying twice** is the worst mistake. The database refuses it, not only our code.
- **A ticket could get lost when the AI fails.** The ticket is saved before the AI triages it.
- **"Manager" also appears in "My manager approved it".** The client wants this phrase, so that message makes a ticket too.
- **Triage costs one more AI call per new ticket.** It runs only for new tickets.
