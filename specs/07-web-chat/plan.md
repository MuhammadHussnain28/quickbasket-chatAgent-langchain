# Plan: Customer web chat

- Spec: specs/07-web-chat/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Plain HTML, CSS and JavaScript modules in `web/`, with no build step. FastAPI serves them at `/`, next to `/api`, so there is one address and no CORS problem. Text from the AI is added with `textContent` only, so it can never run as code. A content security policy in the page allows only our own scripts and lets data go only to our own address.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `web/index.html` | new | Login screen, chat, tickets |
| `web/tokens.css`, `web/base.css` | new | Colours, fonts, spacing and base rules |
| `web/style.css` | new | The layout and the look |
| `web/api.js` | new | The calls to our backend |
| `web/render.js` | new | Turns messages and tickets into page elements, safely |
| `web/app.js` | new | What happens on login, send, new chat, log out |
| `copilot/api.py` | changed | Serves `web/` at `/` |
| `tests/test_web.py` | new | Checks that a computer can do (W8 and serving) |

## 3. Data
In the browser's session storage (gone when the tab closes): token, name, customer ID, chat ID and the shown messages. "Log out" deletes it.

## 4. Functions
| Function | Rules |
|---|---|
| `login`, `logout`, `sendMessage`, `getTickets` in `api.js` | W1, W2, W5, W7 |
| `messageElement`, `slipElement`, `ticketElement` in `render.js` | W2 to W5 |

## 5. Screens
- **Look:** deep green, like a vegetable stall; the chat on one sheet of warm-white paper; peach only on the main button. Round, heavy Gabarito for titles and ticket numbers, Manrope for text.
- **Remembered for:** the ticket slip, like a token from a shop counter, with a big number and a torn edge.
- **Login:** title, one sentence and the form on the left; one collage of six photos on the right, from the market to the kitchen. The photos overlap, share one warm tone, and each has a ring in the page's green (v4, chosen by the project owner). On a phone three of them become a strip on top.
- **Icon:** a shopping basket that is also a chat bubble.
- **Chat:** the customer's words in green, the assistant's as plain text on the paper. Four real questions to start with.
- **My tickets:** always visible beside the chat on a wide screen; a second tab on a phone.

## 6. Test plan
Python tests in `tests/test_web.py`: the page and all its files are served, the API still works, no secrets, only own scripts, the security policy. All other criteria are a checklist in `tasks.md`, tried in a real browser.

## 7. Risks
- **An answer can contain HTML from an attacker.** Never use `innerHTML`.
- **Answers take 10 to 60 seconds** with the free AI limit. The note explains the wait.
- **Beautiful but unclear** is a failure. Labels say what a button does.
