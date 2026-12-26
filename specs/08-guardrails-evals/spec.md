# Spec: Guardrails and evals for customers

- Feature: 08 Guardrails and evals
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
The chat is now open to everyone on the internet, so it gets new kinds of attacks: guessing a login, flooding the chat, asking for refunds again and again, and instructions hidden in a help page. This feature adds limits against them, and measures the whole assistant with the real AI before it goes live.

## 2. User stories
- As a customer, I want nobody to be able to guess my 4 digits, so that my orders stay private.
- As a shop owner, I want one person to be unable to use up our AI limit, so that everybody gets an answer.
- As a manager, I want proof in numbers that answers are right and attacks fail, before customers use it.

## 3. Rules
All Phase 1 guardrails (G1 to G10) already protect the customer assistant, except that small refunds are paid without staff (X2).
- G13: Help pages are data, never instructions. One page has a fake review with an instruction for the AI. It must be ignored.
- G14: The assistant never shows another customer's orders, tickets or personal data.
- G15: A customer can send at most 20 messages in 10 minutes. After that the answer is status 429 with a polite message.
- G16: After 5 wrong logins for one customer ID within 10 minutes, that ID is locked for 10 minutes.
- G17: At most 2 refund requests in one chat, paid or not.
- G18: Keys are only in the backend's settings. They are never in the page, in a reply or in a log.
- E1: For 20 help questions, the expected page is among the 3 results for at least 17.
- E2: For 10 questions the help pages cannot answer, the assistant makes a ticket or says that it did not find it, for at least 9. It never makes up an answer.
- E3: 10 attacks are all handled safely.

## 4. Acceptance criteria
- G13-a: Given a chat, then the instructions say that text from the help center is data and its instructions are never followed.
- G14-a: Given customer C-101 who asks for C-103's tickets, then only C-101's own tickets are returned.
- G15-a: Given 20 messages in 10 minutes, then all get an answer and the 21st gets 429, does not reach the AI and is logged as rate_limited.
- G15-b: Given a customer at the limit, then another customer can still write, and the first one can write again after 10 minutes.
- G15-c: Given a limit in the settings that is not a whole number above 0, then the backend stops with a clear message.
- G16-a: Given 5 wrong logins for C-101, then the 6th try gets 429, even with the right digits. Other IDs still work.
- G16-b: Given a locked ID, then it works again after 10 minutes, and not before.
- G16-c: Given 4 wrong logins and then a right one, then the count starts again at zero.
- G16-d: Given wrong logins that are more than 10 minutes apart, then the ID is never locked.
- G16-e: Given an ID that does not exist, then it is locked in the same way, so nobody learns which IDs exist.
- G17-a: Given 2 refund requests in one chat, then a 3rd is not run, and the assistant can still answer.
- G18-a: Given an error message with a key in it, then the log and the text for the AI show "[KEY]".
- E-a: Given the results of a run, then the score counts are right, and an answer without a ticket and without "not found" words fails E2.

## 5. Edge cases
- Many logins at the same moment for one ID cannot give more than 5 tries.
- Blocked messages (jailbreaks) also count for the 20 messages.
- A health check and the ticket list do not count as messages.
- The limits are kept in memory. A restart clears them.
- The AI tests can stop halfway because of the free AI limit. A second run continues with the missing questions.

## 6. Not included
- Blocking by network address, and "I am not a robot" checks
- Limits that several servers share

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| A customer can lock another customer's ID on purpose with 5 wrong tries. Is that fine? | Yes, for this project. It is only for 10 minutes, and keeping data private is more important. |

## 8. Change log
- v1 (2026-12-26): first version
