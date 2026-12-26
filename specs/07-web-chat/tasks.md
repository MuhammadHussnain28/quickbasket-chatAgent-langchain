# Tasks: Customer web chat

- Plan: specs/07-web-chat/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (W8): Write failing tests | Files: `tests/test_web.py` | Done when: they fail because the page does not exist
- [x] 2 (W8): Serve the page | Files: `copilot/api.py` | Done when: the serving tests pass
- [x] 3 (W1 to W7): Build the page | Files: `web/` | Done when: `tests/test_web.py` passes
- [x] 4 (all): Tick the browser checklist below | Files: none | Done when: every line is ticked
- [x] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green

## Browser checklist
- [x] W1-a login opens the chat with the name
- [x] W1-b wrong digits show the message, the ID stays
- [x] W1-c an empty field is named
- [x] W2-a Send is disabled and "typing" shows while waiting
- [x] W2-b bold and lists look right, HTML is plain text
- [x] W2-c no backend: message and "Try again"
- [x] W3-a sources under the answer
- [x] W4-a the ticket slip shows number and status
- [x] W5-a a staff reply appears by itself
- [x] W5-b the empty list explains itself
- [x] W6-a "Talk to a person" gives a ticket
- [x] W7-a "New chat" forgets the old one
- [x] W7-b "Log out" clears the browser
- [x] W7-c refresh keeps the chat; a backend restart asks to log in
- [x] W8-c phone width 360: nothing cut off
- [x] W8-d keyboard only, visible focus
