# Spec: Customer web chat

- Feature: 07 Customer web chat
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Customers use the assistant on a web page, on a phone or a computer. They log in, ask, see where an answer comes from, and follow their tickets. The page should feel like a good neighbourhood grocer: warm, clear and quick to understand. It knows no secrets: everything private stays in the backend.

## 2. User stories
- As a customer, I want to log in with two short facts, so that I can start quickly.
- As a customer, I want to see that the assistant is working, so that I do not send my question twice.
- As a customer, I want to see the source of an answer, so that I can trust it.
- As a customer, I want my ticket number to stand out and my team's reply to appear by itself, so that I can follow my problem.
- As a customer with a phone, I want everything to work with one thumb.

## 3. Rules
- W1: A login screen asks for the customer ID and the last 4 phone digits. A failed login shows a clear message.
- W2: The chat shows the conversation, a message box and a Send button. While the assistant works, the button is disabled and a "typing" note shows.
- W3: Under each answer, its sources are shown.
- W4: When there is a ticket, the chat shows its number and status.
- W5: "My tickets" lists the customer's tickets with status and staff reply.
- W6: "Talk to a person" hands the chat to our team.
- W7: "New chat" starts a fresh chat. "Log out" makes the browser forget the session.
- W8: The page holds no keys or secrets, sends customer data only to our backend, and works on a phone-sized screen.

## 4. Acceptance criteria
- W1-a: Given C-101 and 4567, when the customer logs in, then the chat opens with their name.
- W1-b: Given wrong digits, then "Wrong customer ID or digits." shows at the form, and the typed ID stays.
- W1-c: Given an empty field, then the page says which field is missing and asks the backend nothing.
- W2-a: Given a sent message, then it shows at once, Send is disabled and "typing" shows until the answer comes. After a longer wait the note says that it can take up to a minute.
- W2-b: Given a message with bold text, a list or HTML code in it, then bold and lists look right and HTML is shown as plain text, never run.
- W2-c: Given a backend that cannot be reached, then the page says so and offers to try again.
- W3-a: Given a help question, then the sources show under the answer. An answer without sources shows no empty source area.
- W4-a: Given an answer with a ticket, then its number and status stand out, and the same words are not repeated in the text above.
- W5-a: Given a staff reply, then it shows in "My tickets" without a page refresh within half a minute.
- W5-b: Given no tickets, then the list says so and explains when one is made.
- W6-a: Given a press on "Talk to a person", then a ticket number shows.
- W7-a: Given "New chat", then the screen is empty and the assistant does not remember the old chat.
- W7-b: Given "Log out", then the login screen shows, the session is gone from the browser, and the back button does not bring the chat back.
- W7-c: Given a page refresh, then the customer stays logged in and still sees the chat. After a backend restart, they are asked to log in again.
- W8-a: Given every file of the page, then none contains a key, a secret or a setting name of one.
- W8-b: Given the page, then it runs only its own scripts and may send data only to its own address.
- W8-c: Given a screen 360 pixels wide, then nothing is cut off and every button can be pressed with a thumb.
- W8-d: Given only the keyboard, then every action works and the focus is visible.

## 5. Edge cases
- A message over 1,000 characters: the page shows the limit before sending (the backend would block it).
- Urdu text runs from right to left; English and Roman Urdu from left to right.
- Enter sends, Shift + Enter makes a new line.
- The photo and the fonts are loaded from outside. If they are missing, the page still works. No customer data is sent there.

## 6. Not included
- Showing the answer word by word (bonus)
- A staff web page (bonus; staff use the terminal)
- Limits on messages and logins (Feature 8)

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Plain page or a framework? | Plain HTML, CSS and JavaScript, served by our own backend. One thing to start and to put online. |
| Where do staff work? | In the terminal, as before. |

## 8. Change log
- v1 (2026-12-26): first version
