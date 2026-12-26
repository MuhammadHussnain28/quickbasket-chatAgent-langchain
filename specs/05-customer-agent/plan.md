# Plan: Customer agent and backend

- Spec: specs/05-customer-agent/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
`copilot/customer_agent.py` builds a second agent with `create_agent`. The tools read the customer ID from LangChain's runtime context, which only our backend fills in, so the AI cannot choose it. `copilot/api.py` is a FastAPI app: it checks the token, finds the customer, runs one message and returns JSON. The Phase 1 safety middleware moves into one shared function, so both agents use the same code.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/customer_agent.py` | new | Customers, login check, 8 tools, instructions, `chat_once` |
| `copilot/api.py` | new | The backend: sessions and 5 addresses |
| `copilot/tickets.py` | new | A small in-memory ticket desk. Feature 6 replaces the inside, not the names |
| `copilot/agent.py` | changed | Shares its security rules and guardrails; adds the customer ID to logs. No Phase 1 name or behaviour changes |
| `copilot/config.py` | changed | Adds `get_frontend_origin()` |
| `tests/test_customer_agent.py`, `tests/test_api.py` | new | The tests below |

## 3. Data
- Session: `{"<random token>": "C-101"}`, in the memory of one app.
- Chat memory: thread ID `"C-101:chat-1"`. The customer ID comes first and never contains ":", so two customers can never share a thread.
- Chat answer: `{"chat_id": "chat-1", "reply": "...", "sources": ["Refund policy › Who can get a refund"], "ticket": {"ticket_id": "T-0001", "status": "open"}}`

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_customers(path)` | file | `{customer_id: customer}` | A1 |
| `check_login(customers, customer_id, last4)` | | True or False | A1 |
| `CustomerContext` | `customer_id` | dataclass read by the tools | A3 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer, log_path)` | | the agent | A4 to A7, A12 |
| `chat_once(agent, customer_id, chat_id, message)` | | `{"reply", "sources", "ticket"}` | A6, A9 |
| `create_app(model, store, desk, search, customers, log_path, frontend_origin)` | anything left out is made from the settings | FastAPI app | A2, A8 to A12 |
| `TicketDesk.create / get / for_customer` | | as in TECH-REQUIREMENTS-PHASE-2 section 4 | A8, A9 |
| `base_guardrails(flag_chat, log_path)` | what to do after 3 blocks | the shared middleware list | G1 to G7, G9 |

Middleware order (same as Phase 1): log, input and leak check, hide personal data, limit of 8 AI calls.

## 5. Screens
No web page yet. FastAPI's test page `http://localhost:8000/docs` can try every address:

| Address | Token | Answer |
|---|---|---|
| `GET /api/health` | no | `{"status": "ok"}` |
| `POST /api/login` | no | token, customer ID, name |
| `POST /api/logout` | yes | `{"ok": true}` |
| `POST /api/chat` | yes | reply, sources, ticket |
| `GET /api/tickets` | yes | the customer's tickets |

## 6. Test plan
Each acceptance criterion has a test named after it, for example `test_A7a_other_customers_order_looks_unknown`. A1-a, A3 to A7, A9, A11-a, A11-c, G3 and G7 are in `tests/test_customer_agent.py`. A1-b, A2, A8, A10, A11-b and A12 are in `tests/test_api.py`, with FastAPI's `TestClient`.

## 7. Risks
- **The AI could be talked into asking for another customer's data.** The tools ignore what the AI wants and use the session's customer ID.
- **Moving the Phase 1 guardrails could break them.** All Phase 1 tests must pass unchanged.
- **Groq's free limits are small.** The live check uses only a few messages.
- **Sessions and chats are lost on a restart.** Accepted for this project: customers log in again.
