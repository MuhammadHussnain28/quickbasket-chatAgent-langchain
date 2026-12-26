# Spec: Tickets, handover and staff desk

- Feature: 06 Tickets, handover and staff desk
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
The assistant cannot solve everything. Dangerous products, legal threats, big refunds and "I want a person" must reach our team, and nothing may get lost, even after a restart. Small refunds are paid at once, because waiting a day for Rs 520 annoys customers. Our staff work through the tickets in the terminal.

## 2. User stories
- As a customer, I want a small refund paid at once, so that I do not wait for a person.
- As a customer, I want a ticket number when the assistant hands my problem over, so that I can ask about it later.
- As a support agent, I want urgent tickets first, so that a smoking kettle is handled before a late parcel.
- As a support agent, I want to reply, change a status, and approve or reject a refund from the terminal.
- As a manager, I want every refund rule checked again at the moment of paying, and no item ever refunded twice, even after a restart.

## 3. Rules
- X3, T1: Tickets and refunds are saved in a database file named in the settings, and are still there after a restart. An item line can be refunded only once (R13), also after a restart and also when the website and the staff terminal run at the same time.
- T2: A ticket has a number, customer ID, order ID (optional), category, priority, status, reason, summary (1 to 200 characters), a short chat summary without personal data (at most 500 characters), created and updated times, a staff reply and an internal note. A refund ticket also has the item and the amount.
- T3: Allowed status changes: open to in_progress, waiting_on_customer or resolved. in_progress to waiting_on_customer or resolved. waiting_on_customer to in_progress or resolved. resolved to closed or in_progress. closed is final.
- T4: A handover creates a ticket with a reason and a priority: not_found normal, asked_for_human normal, refund_review high, safety urgent, legal high, chat_flagged high, tool_error normal.
- T5: Asking for a person means the message contains one of the agreed phrases, like "real person", "manager" or "insaan se baat". Capitals and extra spaces do not matter.
- X4, T6, R19 to R23: Every handed-over message is triaged by the AI: category, priority, language, order ID, one-line summary, needs a human. Then fixed rules correct it: safety words make it urgent, legal words make it at least high, both need a human; an order ID the AI missed is taken from the message; the summary has at most 120 characters. The higher priority of T4 and triage is kept.
- T7: A customer has at most one open ticket per order, or per reason when there is no order. A second handover about the same thing adds a note and gives the same number.
- X2, T8: A refund request checks every refund rule on the customer's own order. Not eligible: refused, nothing is created. Rs 1,000 or less: paid at once. Over Rs 1,000: nothing is paid and a refund ticket is created.
- T9: When there is a ticket, the reply ends with its number, its status, and that our team replies within 24 hours.
- T10: Customers see only their own tickets, with number, status, summary, order and staff reply. Never internal notes.
- T11: Staff can list open tickets (urgent first, then oldest), open one, reply (status becomes waiting_on_customer), change a status, and approve or reject a refund ticket. Approving checks every refund rule again.
- T12: The log has the events ticket_created, ticket_updated, escalated, refund_paid and refund_ticket.
- T13: Customers can never approve a refund or change a status.

## 4. Acceptance criteria
- X3-a: Given a refund of F-102 in QB-1001, when the store is opened again with the same file, then the refund is there and a second one is refused.
- X3-b: Given the website and the staff terminal with the same file, when one pays a refund, then the other refuses the same item without a restart.
- X3-c: Given no database file, then the store works as in Phase 1.
- T1-a: Given a ticket, when the desk is opened again with the same file, then the ticket is there and the next number is T-0002.
- T2-a: Given a new ticket, then it has every field of T2. A chat summary with a phone number shows "[PHONE]" and has at most 500 characters.
- T2-b: Given a summary of 0 or 201 characters, or an unknown reason, category or order-less refund, then no ticket is made and no number is used. 200 characters is fine.
- T3-a: Given every pair of statuses, then exactly the changes of T3 are allowed.
- T4-a: Given each reason, then the ticket gets its priority from T4. A higher priority from triage wins, a lower one does not.
- T5-a: Given "Mujhe INSAAN  se baat karni hai", then it is asking for a person. "Where is my order?" is not.
- T5-b: Given "The kettle gave a shock, I will call my lawyer, get me a manager", then the reason is safety. Without the shock it is legal.
- R21-a: Given "I was shocked by the price", then it is not a safety message (whole words only).
- R20-a: Given a triage without an order ID and the message "order qb 1017 nahi aaya", then the order ID is QB-1017.
- R22-a: Given a triage with priority low and the word "police", then it is high and needs a human. An urgent one stays urgent.
- R23-a: Given an AI summary of 300 characters, then the result has at most 120.
- T6-a: Given a handover, then the triage result is on the ticket. Given a triage that breaks, then the ticket still exists with the defaults of its reason.
- T6-b: Given a message with a phone number, then the triage AI sees "[PHONE]".
- T7-a: Given two "I want a real person" messages, then both get the same number, and there is one ticket with a note. After it is closed, a new number is given.
- T7-b: Given an open ticket about QB-1003 with priority normal, when a safety message about QB-1003 comes, then the same ticket becomes urgent.
- T8-a: Given C-101 and the milk (Rs 520), then it is paid at once as RF-0001 and there is no ticket.
- T8-b: Given exactly Rs 1,000 (C-109, G-206), then it is paid. Given Rs 1,020 (C-102, G-203), then it becomes a ticket.
- T8-c: Given a refund that breaks a rule, then nothing is paid and no ticket is made.
- T9-a: Given a chat answer with a ticket, then the reply ends with the number, status and "Our team replies within 24 hours."
- T9-b: Given a dangerous product, then the customer is told first to stop using it and unplug it, and the reply shows the urgent ticket, even when a refund ticket is also made.
- A5-f: Given a paid refund, then the AI is told to say only that it takes 3 to 5 working days.
- T11-a: Given tickets with different priorities, then the list shows urgent first, then the oldest, and no resolved or closed ones.
- T11-b: Given the kettle ticket (Rs 6,500), when staff approve it, then it is paid, resolved, and the customer sees a reply.
- T11-c: Given an approval on day 8, then nothing is paid, the reason is shown and the ticket stays open.
- T11-d: Given a rejection with a reason, then nothing is paid, the ticket is resolved and the customer sees the reason. A rejection without a reason is refused.
- T11-e: Given a ticket that is not a refund, or is already resolved, then it cannot be approved or rejected.
- T11-f: Given each staff command, then it does its job, and a wrong ticket number gives a short message, not a crash.
- T12-a: Given a handover, a small refund and a big refund, then the five events are in the log with their details.
- T13-a: Given the assistant's tools and the backend's addresses, then none can approve a refund or change a status.
- A11-d: Given a broken help center, then the customer gets a tool_error ticket.

## 5. Edge cases
- A blocked message (a jailbreak that also says "manager") makes no handover ticket. Three of them make the chat_flagged ticket (G4).
- A message about another customer's order never puts that order on the ticket.
- The AI is not used to triage chat_flagged and tool_error tickets: the first text is an attack, and in the second case the AI may be the broken part.
- A message with a safety word and a refund wish makes a safety ticket and can also lead to a refund or a refund ticket.
- An automatic refund is logged as an approval with the decision "auto", so the log summary counts it.

## 6. Not included
- The web page with "My tickets" and "Talk to a person" (Feature 7)
- A limit of 2 refund requests per chat (Feature 8)
- A staff web page and reply-time targets (bonus)
- Real payments, SMS or email

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| T7 allows one open ticket per order. What if a customer asks for big refunds of two different items in one order? | Each item gets its own refund ticket. With one ticket, the second refund would be lost. |
| A ticket about an order is open, and then a refund of that order needs approval. | The refund is added to the open ticket. |
| Do the staff copilot's own tickets (Phase 1) appear in this list? | No. They are saved too, in their own table. This desk is for customer tickets. |

## 8. Change log
- v1 (2026-12-26): first version. Replaces the rule of Feature 5 that every refund becomes a ticket.
- v2 (2026-12-26): T9-b and A5-f added after the live test. The AI did not warn about a smoking kettle, and it invented how a refund is paid.
