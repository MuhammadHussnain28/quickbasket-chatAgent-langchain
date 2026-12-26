"""Ticket desk for customer problems. In memory for now; Feature 6 saves it in SQLite."""

from __future__ import annotations

import threading
from typing import Any

from copilot.safety import mask_pii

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

_CUSTOMER_FIELDS = ("ticket_id", "status", "summary", "order_id", "staff_reply")


class TicketDesk:
    """Keeps the tickets that customers and the assistant create."""

    def __init__(self) -> None:
        self._tickets: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()  # two customers can never get the same number

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        order_id: str | None = None,
        refund: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a ticket and return its number and status."""
        clean_summary = mask_pii((summary or "").strip())
        if reason not in REASONS:
            return {"ok": False, "error": f"Unknown reason '{reason}'."}
        if not 1 <= len(clean_summary) <= 200:
            return {"ok": False, "error": "The summary must have 1 to 200 characters."}
        with self._lock:
            ticket_id = f"T-{len(self._tickets) + 1:04d}"
            self._tickets[ticket_id] = {
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "order_id": order_id,
                "category": category,
                "priority": REASONS[reason],
                "status": "open",
                "reason": reason,
                "summary": clean_summary,
                "staff_reply": "",
                **(refund or {}),
            }
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Return every detail of one ticket, for our staff."""
        ticket = self._tickets.get(ticket_id)
        return dict(ticket) if ticket else None

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return a customer's own tickets, with only the parts they may see (T10)."""
        return [
            {field: ticket[field] for field in _CUSTOMER_FIELDS}
            for ticket in self._tickets.values()
            if ticket["customer_id"] == customer_id
        ]
