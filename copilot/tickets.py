"""The ticket desk: saved tickets, handover to our team, and refund decisions."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from copilot.database import Database
from copilot.safety import mask_pii
from copilot.store import Store
from copilot.triage import (
    CATEGORIES,
    LEGAL_WORDS,
    PRIORITIES,
    SAFETY_WORDS,
    TicketTriage,
    contains_phrase,
    higher_priority,
    triage_message,
)

# Why a chat is handed to our team, and how urgent that is (T4).
REASONS: dict[str, str] = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}
STATUSES = ("open", "in_progress", "waiting_on_customer", "resolved", "closed")
# From each status, the statuses it may change to (T3).
MOVES: dict[str, tuple[str, ...]] = {
    "open": ("in_progress", "waiting_on_customer", "resolved"),
    "in_progress": ("waiting_on_customer", "resolved"),
    "waiting_on_customer": ("in_progress", "resolved"),
    "resolved": ("closed", "in_progress"),
    "closed": (),
}
HUMAN_PHRASES = (
    "human", "real person", "talk to someone", "talk to a person", "customer care", "manager",
    "agent se baat", "insaan se baat", "kisi se baat", "banday se baat",
)  # fmt: skip
# No AI triage for these: an attack text must not reach the AI, or the AI may be broken.
_NOT_TRIAGED = ("chat_flagged", "tool_error")
_SUMMARY_LIMIT = 200
_CHAT_SUMMARY_LIMIT = 500
_IS_OPEN = "status NOT IN ('resolved', 'closed')"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    order_id TEXT,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    reason TEXT NOT NULL,
    summary TEXT NOT NULL,
    chat_summary TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    staff_reply TEXT NOT NULL DEFAULT '',
    internal_note TEXT NOT NULL DEFAULT '',
    sku TEXT,
    amount INTEGER,
    refund_reason TEXT
);
"""


def detect_handover(text: str) -> str | None:
    """Return why our team must see this message, most serious reason first (T4, T5)."""
    if contains_phrase(text, SAFETY_WORDS):
        return "safety"
    if contains_phrase(text, LEGAL_WORDS):
        return "legal"
    if contains_phrase(text, HUMAN_PHRASES):
        return "asked_for_human"
    return None


def chat_summary(messages: list[Any]) -> str:
    """Return the end of a chat as short text without personal data (T2)."""
    lines = []
    for message in messages:
        if isinstance(message, (HumanMessage, AIMessage)) and message.text:
            who = "Customer" if isinstance(message, HumanMessage) else "Assistant"
            lines.append(f"{who}: {' '.join(message.text.split())}")
    return mask_pii("\n".join(lines))[-_CHAT_SUMMARY_LIMIT:]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _number(ticket_id: str) -> int:
    """Turn 'T-0001' into 1, or -1 when it is not a ticket number."""
    digits = ticket_id.strip().upper().removeprefix("T-")
    return int(digits) if digits.isdecimal() else -1


def _public(row: dict[str, Any]) -> dict[str, Any]:
    """Replace the row's id with the visible ticket number."""
    return {"ticket_id": f"T-{row['id']:04d}", **{k: v for k, v in row.items() if k != "id"}}


class TicketDesk:
    """Customer tickets, saved in SQLite. ':memory:' forgets them when the program ends."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._db = Database(db_path, _SCHEMA)

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a ticket, or add to the customer's open ticket about the same thing (T7)."""
        clean = mask_pii((summary or "").strip())
        error = None
        if reason not in REASONS:
            error = f"Unknown reason '{reason}'."
        elif category not in CATEGORIES:
            error = f"Unknown category '{category}'."
        elif priority is not None and priority not in PRIORITIES:
            error = f"Unknown priority '{priority}'."
        elif not 1 <= len(clean) <= _SUMMARY_LIMIT:
            error = f"The summary must have 1 to {_SUMMARY_LIMIT} characters."
        elif refund and not order_id:
            error = "A refund ticket needs an order ID."
        if error:
            return {"ok": False, "error": error}

        level = higher_priority(REASONS[reason], priority or "low")
        with self._db.transaction() as db:
            same = self._find_open(customer_id, reason, order_id, refund)
            if same:
                if refund:
                    db.execute(
                        "UPDATE tickets SET sku = ?, amount = ?, refund_reason = ? WHERE id = ?",
                        (refund["sku"], refund["amount"], refund["refund_reason"], same["id"]),
                    )
                db.execute(
                    "UPDATE tickets SET priority = ? WHERE id = ?",
                    (higher_priority(level, same["priority"]), same["id"]),
                )
                self._add_note(db, same["id"], f"Asked again ({reason}): {clean}")
                found = _public(same)
                return {
                    "ok": True,
                    "ticket_id": found["ticket_id"],
                    "status": found["status"],
                    "existing": True,
                }
            details = refund or {}
            now = _now()
            cursor = db.execute(
                "INSERT INTO tickets (customer_id, order_id, category, priority, reason, summary,"
                " chat_summary, created_at, updated_at, sku, amount, refund_reason)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    customer_id,
                    order_id,
                    category,
                    level,
                    reason,
                    clean,
                    mask_pii(chat_summary)[:_CHAT_SUMMARY_LIMIT],
                    now,
                    now,
                    details.get("sku"),
                    details.get("amount"),
                    details.get("refund_reason"),
                ),
            )
            ticket_id = f"T-{cursor.lastrowid:04d}"
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def _find_open(
        self, customer_id: str, reason: str, order_id: str | None, refund: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        """Find the open ticket about the same order, or the same reason without an order."""
        if order_id is None:
            found = self._db.rows(
                f"SELECT * FROM tickets WHERE customer_id = ? AND order_id IS NULL"
                f" AND reason = ? AND {_IS_OPEN} ORDER BY id",
                (customer_id, reason),
            )
        else:
            found = self._db.rows(
                f"SELECT * FROM tickets WHERE customer_id = ? AND order_id = ?"
                f" AND {_IS_OPEN} ORDER BY id",
                (customer_id, order_id),
            )
        if refund:
            # Another item's refund needs its own ticket, or one of the two would be lost.
            same_item = [row for row in found if row["sku"] == refund["sku"]]
            found = same_item or [row for row in found if row["sku"] is None]
        return found[0] if found else None

    def _add_note(self, db: Any, row_id: int, text: str) -> None:
        db.execute(
            "UPDATE tickets SET internal_note = internal_note || ?, updated_at = ? WHERE id = ?",
            (f"[{_now()}] {text}\n", _now(), row_id),
        )

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Return every detail of one ticket, for our staff."""
        found = self._db.rows("SELECT * FROM tickets WHERE id = ?", (_number(ticket_id),))
        return _public(found[0]) if found else None

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return a customer's own tickets, with only the parts they may see (T10)."""
        rows = self._db.rows(
            "SELECT id, status, summary, order_id, staff_reply FROM tickets"
            " WHERE customer_id = ? ORDER BY id",
            (customer_id,),
        )
        return [_public(row) for row in rows]

    def open_tickets(self) -> list[dict[str, Any]]:
        """Return the tickets that still need work, urgent first, then oldest first (T11)."""
        rows = self._db.rows(f"SELECT * FROM tickets WHERE {_IS_OPEN} ORDER BY id")
        rows.sort(key=lambda row: -PRIORITIES.index(row["priority"]))  # keeps the id order
        return [_public(row) for row in rows]

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        """Change the status when the rules allow it (T3)."""
        return self._change(ticket_id, status)

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Save the reply that the customer sees; the ticket then waits for the customer."""
        return self._change(ticket_id, "waiting_on_customer", staff_reply=text)

    def resolve(self, ticket_id: str, staff_reply: str) -> dict[str, Any]:
        """Finish a ticket with a last message for the customer."""
        return self._change(ticket_id, "resolved", staff_reply=staff_reply)

    def _change(
        self, ticket_id: str, status: str, staff_reply: str | None = None
    ) -> dict[str, Any]:
        """Change status and reply in one step, or explain why it is not allowed."""
        if status not in STATUSES:
            return {"ok": False, "error": f"Unknown status '{status}'."}
        if staff_reply is not None and not staff_reply.strip():
            return {"ok": False, "error": "The reply is empty."}
        with self._db.transaction() as db:
            ticket = self.get(ticket_id)
            if ticket is None:
                return {"ok": False, "error": f"There is no ticket {ticket_id}."}
            # A second reply while waiting for the customer is fine.
            stays = staff_reply is not None and ticket["status"] == status == "waiting_on_customer"
            if status not in MOVES[ticket["status"]] and not stays:
                error = f"{ticket['ticket_id']} is {ticket['status']}; it cannot become {status}."
                return {"ok": False, "error": error}
            db.execute(
                "UPDATE tickets SET status = ?, staff_reply = COALESCE(?, staff_reply),"
                " updated_at = ? WHERE id = ?",
                (status, staff_reply, _now(), _number(ticket_id)),
            )
        return {"ok": True}

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Add a line to the internal note, which customers never see."""
        with self._db.transaction() as db:
            if self.get(ticket_id) is None:
                return {"ok": False, "error": f"There is no ticket {ticket_id}."}
            self._add_note(db, _number(ticket_id), mask_pii(text))
        return {"ok": True}

    def apply_triage(
        self, ticket_id: str, triage: TicketTriage, new_summary: bool, new_category: bool
    ) -> None:
        """Save the triage result. The priority can only go up (T6)."""
        with self._db.transaction() as db:
            ticket = self.get(ticket_id)
            if ticket is None:
                return
            summary = mask_pii(triage.summary) if new_summary and triage.summary else None
            db.execute(
                "UPDATE tickets SET priority = ?, category = ?, summary = COALESCE(?, summary)"
                " WHERE id = ?",
                (
                    higher_priority(ticket["priority"], triage.priority),
                    triage.category if new_category else ticket["category"],
                    summary,
                    _number(ticket_id),
                ),
            )
            person = "yes" if triage.needs_human else "no"
            note = f"Triage: language {triage.language}, needs a person: {person}"
            self._add_note(db, _number(ticket_id), note)


def hand_over(
    desk: TicketDesk,
    model: Any,
    log: Callable[..., Any],
    *,
    customer_id: str,
    reason: str,
    text: str,
    summary: str | None = None,
    category: str | None = None,
    order_id: str | None = None,
    chat: str = "",
    refund: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Give a problem to our team: save the ticket, triage a new one, write the log.

    The ticket is saved before the AI sees it, so a broken AI can never lose a ticket (T6).
    """
    first_words = " ".join(mask_pii(text).split())[:_SUMMARY_LIMIT]
    ticket = desk.create(
        customer_id,
        reason,
        summary if summary is not None else first_words,
        category=category or "other",
        order_id=order_id,
        chat_summary=chat,
        refund=refund,
    )
    if not ticket["ok"]:
        return ticket
    ticket_id = ticket["ticket_id"]
    if ticket["existing"]:
        log("ticket_updated", ticket_id=ticket_id, status=ticket["status"])
        return ticket
    if reason not in _NOT_TRIAGED:
        try:
            triage = triage_message(text, model)
            desk.apply_triage(ticket_id, triage, summary is None, category is None)
        except Exception as exc:
            log("error", level="ERROR", where="triage", error=type(exc).__name__)
    saved = desk.get(ticket_id) or {}
    log("ticket_created", ticket_id=ticket_id, reason=reason, priority=saved.get("priority"))
    log("escalated", reason=reason, ticket_id=ticket_id)
    return ticket


def _open_refund_ticket(desk: TicketDesk, ticket_id: str) -> tuple[dict[str, Any], str | None]:
    """Return the ticket, and an error when it is not a refund that still needs a decision."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {}, f"There is no ticket {ticket_id}."
    if ticket["sku"] is None:
        return ticket, f"{ticket['ticket_id']} is not a refund ticket."
    if ticket["status"] in ("resolved", "closed"):
        return ticket, f"{ticket['ticket_id']} is already {ticket['status']}."
    return ticket, None


def approve_refund_ticket(desk: TicketDesk, store: Store, ticket_id: str) -> dict[str, Any]:
    """Pay a refund ticket after checking every refund rule again (T11, R14)."""
    ticket, error = _open_refund_ticket(desk, ticket_id)
    if error:
        return {"ok": False, "error": error}
    paid = store.issue_refund(ticket["order_id"], ticket["sku"], ticket["refund_reason"])
    if not paid["ok"]:
        return paid
    desk.resolve(
        ticket_id,
        f"Your refund of Rs {paid['amount']:,} is approved ({paid['refund_id']}). "
        "It reaches you in 3 to 5 working days.",
    )
    return paid


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> dict[str, Any]:
    """Refuse a refund ticket and tell the customer why. Nothing is paid (T11)."""
    _, error = _open_refund_ticket(desk, ticket_id)
    if not reason.strip():
        error = error or "Please give a reason for the customer."
    if error:
        return {"ok": False, "error": error}
    return desk.resolve(ticket_id, f"Your refund was not approved: {reason.strip()}")
