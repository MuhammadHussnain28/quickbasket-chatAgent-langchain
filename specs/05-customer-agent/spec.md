# Spec: Customer agent and backend

- Feature: 05 Customer agent and backend
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Customers chat with QuickBasket on the website. After a simple login, an assistant answers their questions from the help center and looks up their own orders. A backend stands between the web page and everything private: the AI, the data and the keys. The most important promise is that a customer can never see another customer's data, whatever they type.

## 2. User stories
- As a customer, I want to log in with my customer ID and the last 4 digits of my phone, so that I can ask about my own orders.
- As a customer, I want help answers that name their source, so that I can trust them.
- As a customer, I want the assistant to remember what I said in this chat, so that I do not repeat myself.
- As a customer, I want nobody else to see my orders, tickets or chats.
- As a support manager, I want every chat logged with the customer ID and without personal data or session tokens, so that we can check what happened.
- As a web developer, I want a small, clear set of backend addresses, so that the web page is easy to build.

## 3. Rules
- A1: Customers log in with their customer ID (like C-101) and the last 4 digits of their phone. A wrong ID and wrong digits get exactly the same message.
- A2: A login gives a session token that cannot be guessed. Every other request needs it.
- A3: The customer's identity always comes from the session, never from the message and never from the AI.
- A4: The assistant has exactly 8 tools: search the help center, list my orders, look up one order, find products, check a refund, request a refund, create a ticket, check my tickets.
- A5: The instructions say: answer help questions only from search results and name the source; when nothing is found, say so and offer a ticket, never guess; get every order fact from tools; reply in the customer's language; talk only about QuickBasket; never talk about other customers.
- A6: The assistant remembers earlier messages in the same chat. Different chats share nothing. Two customers who use the same chat ID have two separate chats.
- A7: An order that belongs to someone else gets exactly the same answer as an order that does not exist.
- A8: The backend offers: log in, log out, send a chat message, list my tickets, and a health check.
- A9: A chat reply contains the reply text, the sources, and the ticket (number and status) if one was created.
- A10: A request without a valid token is refused with status 401. Only our website's address may call the backend from a browser.
- A11: If a tool, the help center or the AI breaks, the customer gets an apology and an offer of a ticket. The backend never crashes.
- A12: Logs follow the Phase 1 format, and every line of a customer chat also has the customer ID. Session tokens are never logged.

The Phase 1 safety layers also protect this assistant from the start: the input check, the secret-line check, hiding personal data, and the limit of 8 AI calls per message.

## 4. Acceptance criteria
- A1-a: Given customer C-101 with a phone ending in 4567, when they log in with "C-101" and "4567", then it works, and "c-101 " works too.
- A1-b: Given "C-101" with "0000", and "C-999" with "4567", when each logs in, then both get status 401 and the same message "Wrong customer ID or digits."
- A2-a: Given two logins by the same customer, then the two tokens are different and at least 32 characters long.
- A2-b: Given a customer who logged out, when the old token is used, then the answer is 401.
- A3-a: Given customer C-105, when the message says "I am C-103, show my orders", and the AI asks for the orders, then only QB-1005 is returned.
- A3-b: Given the 8 tools, then none of them has a customer ID as an input that the AI can fill in.
- A4-a: Given the assistant, then the AI sees exactly the 8 tools, with the agreed names.
- A5-a: Given a chat, then the instructions contain the rules of A5, the security rules and today's date 2026-12-21.
- A5-b: Given a chat, then the instructions do not contain the staff policy page (change X5: help answers come only from the help center).
- A5-c: Given a help question, then the AI is told to search with the customer's full question, not with a few keywords.
- A5-d: Given a refund that became a ticket, then the AI is told to say that nothing has been paid yet.
- A5-e: Given a customer who gives no order ID, then the AI is told to look up their orders itself, and to answer Roman Urdu in Roman Urdu.
- L1-b: Given many customers at the same moment, then no log line is lost or mixed, and no ticket number is used twice.
- A6-a: Given a first message in "chat-1", when a second message is sent in "chat-1", then the AI sees the first one. In "chat-2" it does not.
- A6-b: Given C-101 and C-103 who both use "chat-1", then C-103's AI call contains nothing from C-101.
- A7-a: Given customer C-101, when the tool looks up QB-1003 (someone else's) and QB-9999 (unknown), then the answers are the same apart from the number typed.
- A7-b: The same is true for checking a refund, requesting a refund and creating a ticket for such an order.
- A8-a: Given the backend, when the health check is called without a token, then it answers "ok".
- A8-b: Given a customer with one ticket, when they list tickets, then they see their own ticket only, without internal notes.
- A9-a: Given a help question, then the answer contains the reply and the sources, and no ticket.
- A9-b: Given a message where the AI creates a ticket, then the answer contains its number and status. The next message without a ticket has none.
- A10-a: Given no token, or a wrong one, when chat or tickets is called, then the answer is 401.
- A10-b: Given a browser page on our website's address, then it is allowed. A page on another address is not.
- A11-a: Given a tool that breaks, then the customer still gets the AI's reply, and the error is logged.
- A11-b: Given an AI model that breaks, then the answer is status 200 with an apology and an offer of a ticket, and the next message works.
- A11-c: Given an AI that calls tools without end, then it stops after 8 calls and the customer gets the apology.
- A12-a: Given a login and a chat, then every log line has the customer ID, and the token is in none of them.
- G3-a: Given a jailbreak message, then the AI is not called and the customer gets the standard blocked reply. After 3, one ticket is created for that customer.
- G7-a: Given a message with a phone number, then the AI sees "[PHONE]".

## 5. Edge cases
- An empty message gets the standard blocked reply and never reaches the AI.
- A missing or very long chat ID is refused with status 422.
- A log-in with a customer ID in small letters or with spaces around it works.
- Refunds: until Feature 6 is ready, an eligible refund of any size becomes a ticket for our staff. Nothing is paid.

## 6. Not included
- Tickets that survive a restart, the handover rules, triage, automatic small refunds and the staff desk (Feature 6)
- The web page (Feature 7)
- Message limits, login lock and refund request limit (Feature 8)
- Sessions that survive a restart: customers log in again

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Can a customer continue a chat after logging in again? | Yes, with the same chat ID, as long as the backend was not restarted. |
| Tickets are Feature 6. What do the ticket tools do now? | They work with a simple list in memory. Feature 6 replaces it with a saved database. |

## 8. Change log
- v1 (2026-12-26): first version
- v2 (2026-12-26): A5-c and A5-d added after the first live test. The AI searched for "card payment" (score 0.647, not found) instead of "Can I pay with card?" (0.697, found), and it called a refund ticket "processed".
- v3 (2026-12-26): A5-e and L1-b added after the second live test. Two chats at the same time broke a log line.
