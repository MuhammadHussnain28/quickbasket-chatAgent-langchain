"""Plain-Python store data, refund rules, and ticket management (no AI)."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.database import Database
from copilot.safety import mask_pii

_ORDER_ID_RE = re.compile(r"#?\s*qb[-\s]*(\d{4})", flags=re.IGNORECASE)

_CATEGORY_REASONS: dict[str, set[str]] = {
    "fresh": {"damaged", "wrong_item", "missing", "expired"},
    "grocery": {"damaged", "wrong_item", "missing", "expired", "changed_mind"},
    "household": {"damaged", "wrong_item", "missing", "changed_mind"},
    "electronics": {"damaged", "wrong_item", "missing", "not_working"},
}

_ALLOWED_REASONS: set[str] = {
    "damaged",
    "wrong_item",
    "missing",
    "expired",
    "not_working",
    "changed_mind",
}

_TICKET_CATEGORIES: set[str] = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}

_TICKET_PRIORITIES: set[str] = {"low", "normal", "high", "urgent"}

# In the customer chat, refunds up to this amount are paid without staff (X2, T8).
AUTO_REFUND_LIMIT = 1000

# UNIQUE makes the database itself refuse a second refund of the same item (R13).
_SCHEMA = """
CREATE TABLE IF NOT EXISTS refunds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    reason TEXT NOT NULL,
    amount INTEGER NOT NULL,
    UNIQUE (order_id, sku)
);
CREATE TABLE IF NOT EXISTS staff_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    summary TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    order_id TEXT
);
"""


def normalize_order_id(text: str) -> str | None:
    """Normalize order IDs like 'qb1001', 'QB 1001', or '#qb-1001' to 'QB-1001'."""
    if not isinstance(text, str):
        return None
    match = _ORDER_ID_RE.fullmatch(text.strip())
    if not match:
        return None
    return f"QB-{match.group(1)}"


def _mask_order_phone(phone: str) -> str:
    """Show only the first 4 and last 2 digits of an order phone number (R3)."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 6:
        return "[PHONE]"
    return f"{digits[:4]}-*****{digits[-2:]}"


def _normalize_reason(reason: str) -> str:
    """Normalize refund reason text (case-insensitive, spaces/dashes -> underscore)."""
    if not isinstance(reason, str):
        return ""
    return re.sub(r"[\s-]+", "_", reason.strip().lower())


class Store:
    """Isolated QuickBasket store state backed by JSON catalog and order files."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        today: str | None = None,
        db_path: str | Path | None = None,
    ) -> None:
        """Load the data. With db_path, refunds and tickets are saved in that file (X3)."""
        base_dir = Path(data_dir)
        orders_raw = json.loads((base_dir / "orders.json").read_text(encoding="utf-8"))
        products_raw = json.loads((base_dir / "products.json").read_text(encoding="utf-8"))

        today_str = today if today is not None else store_today()
        self.today = date.fromisoformat(today_str)

        self._products: list[dict[str, Any]] = [dict(p) for p in products_raw]
        self._products_by_sku: dict[str, dict[str, Any]] = {
            p["sku"].upper(): dict(p) for p in products_raw
        }
        self._orders_by_id: dict[str, dict[str, Any]] = {
            o["order_id"].upper(): o for o in orders_raw
        }
        self._db = Database(db_path if db_path is not None else ":memory:", _SCHEMA)

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order by ID in any accepted form with masked phone and note."""
        normalized = normalize_order_id(order_id)
        if not normalized:
            return None

        raw = self._orders_by_id.get(normalized)
        if not raw:
            return None

        items: list[dict[str, Any]] = []
        for item in raw["items"]:
            product = self._products_by_sku.get(item["sku"].upper(), {})
            qty = int(item["qty"])
            price = int(item["price"])
            items.append(
                {
                    "sku": item["sku"],
                    "name": product.get("name", item["sku"]),
                    "category": product.get("category", "unknown"),
                    "qty": qty,
                    "price": price,
                    "line_total": qty * price,
                }
            )

        return {
            "order_id": raw["order_id"],
            "customer_name": raw["customer_name"],
            "phone": _mask_order_phone(raw["phone"]),
            "area": raw["area"],
            "note": mask_pii(raw.get("note", "")),
            "status": raw["status"],
            "placed_on": raw["placed_on"],
            "delivered_on": raw["delivered_on"],
            "items": items,
            "delivery_fee": int(raw["delivery_fee"]),
            "total": int(raw["total"]),
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Search products by partial name or SKU (case-insensitive, max 5 results)."""
        if not isinstance(query, str):
            return []
        cleaned = query.strip().lower()
        if not cleaned:
            return []

        matches: list[dict[str, Any]] = []
        for product in self._products:
            if cleaned in product["name"].lower() or cleaned in product["sku"].lower():
                matches.append(
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "category": product["category"],
                        "price": int(product["price"]),
                        "in_stock": bool(product["in_stock"]),
                    }
                )
                if len(matches) == 5:
                    break
        return matches

    def _validate_refund(
        self, order_id: str, sku: str, reason: str
    ) -> tuple[bool, int, str, str, str, str]:
        """Validate all R7-R13 rules and return (eligible, amount, message, norm_id, norm_sku, norm_reason)."""
        norm_id = normalize_order_id(order_id)
        if not norm_id or norm_id not in self._orders_by_id:
            return False, 0, "Order not found.", "", "", ""

        raw_order = self._orders_by_id[norm_id]
        if raw_order["status"] != "delivered" or not raw_order.get("delivered_on"):
            return (
                False,
                0,
                f"Order {norm_id} has status '{raw_order['status']}'; only delivered orders can be refunded.",
                norm_id,
                "",
                "",
            )

        clean_sku = (sku or "").strip().upper()
        matched_item = next(
            (item for item in raw_order["items"] if item["sku"].upper() == clean_sku),
            None,
        )
        if not matched_item:
            return False, 0, f"Item {sku} is not in order {norm_id}.", norm_id, "", ""

        canonical_sku = matched_item["sku"]
        product = self._products_by_sku.get(canonical_sku.upper(), {})
        category = product.get("category", "")

        norm_reason = _normalize_reason(reason)
        if norm_reason not in _ALLOWED_REASONS:
            return False, 0, f"Invalid refund reason '{reason}'.", norm_id, canonical_sku, ""

        if norm_reason not in _CATEGORY_REASONS.get(category, set()):
            return (
                False,
                0,
                f"Reason '{norm_reason}' is not allowed for category '{category}'.",
                norm_id,
                canonical_sku,
                norm_reason,
            )

        delivered_date = date.fromisoformat(raw_order["delivered_on"])
        days_since = (self.today - delivered_date).days
        max_days = 1 if category == "fresh" else 7
        if days_since < 0 or days_since > max_days:
            return (
                False,
                0,
                f"Refund window expired ({days_since} days since delivery; limit for {category} is {max_days} day(s)).",
                norm_id,
                canonical_sku,
                norm_reason,
            )

        already = self._db.rows(
            "SELECT id FROM refunds WHERE order_id = ? AND sku = ?", (norm_id, canonical_sku)
        )
        if already:
            return (
                False,
                0,
                f"Item {canonical_sku} in order {norm_id} has already been refunded.",
                norm_id,
                canonical_sku,
                norm_reason,
            )

        amount = int(matched_item["qty"]) * int(matched_item["price"])
        return (
            True,
            amount,
            f"Eligible for refund of Rs {amount}.",
            norm_id,
            canonical_sku,
            norm_reason,
        )

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check whether an item line in an order is eligible for a refund."""
        eligible, amount, message, _, _, _ = self._validate_refund(order_id, sku, reason)
        return {"eligible": eligible, "amount": amount, "message": message}

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Re-check all refund rules and issue a refund if eligible (R14)."""
        # One transaction: the check and the payment cannot be split by another program.
        with self._db.transaction() as db:
            eligible, amount, message, norm_id, canonical_sku, norm_reason = self._validate_refund(
                order_id, sku, reason
            )
            if not eligible:
                return {"ok": False, "error": message}
            cursor = db.execute(
                "INSERT INTO refunds (order_id, sku, reason, amount) VALUES (?, ?, ?, ?)",
                (norm_id, canonical_sku, norm_reason, amount),
            )
        return {"ok": True, "refund_id": f"RF-{cursor.lastrowid:04d}", "amount": amount}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Validate and create a support ticket in this store instance (R15 to R17)."""
        clean_summary = (summary or "").strip()
        if not (1 <= len(clean_summary) <= 200):
            return {"ok": False, "error": "Ticket summary must be between 1 and 200 characters."}

        clean_category = (category or "").strip().lower()
        if clean_category not in _TICKET_CATEGORIES:
            return {"ok": False, "error": f"Invalid ticket category '{category}'."}

        clean_priority = (priority or "").strip().lower()
        if clean_priority not in _TICKET_PRIORITIES:
            return {"ok": False, "error": f"Invalid ticket priority '{priority}'."}

        normalized_order: str | None = None
        if order_id is not None and str(order_id).strip() != "":
            normalized_order = normalize_order_id(str(order_id))
            if not normalized_order or normalized_order not in self._orders_by_id:
                return {"ok": False, "error": f"Order '{order_id}' does not exist."}

        with self._db.transaction() as db:
            cursor = db.execute(
                "INSERT INTO staff_tickets (summary, category, priority, order_id)"
                " VALUES (?, ?, ?, ?)",
                (mask_pii(clean_summary), clean_category, clean_priority, normalized_order),
            )
        return {"ok": True, "ticket_id": f"T-{cursor.lastrowid:04d}"}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return all tickets of this store, oldest first."""
        rows = self._db.rows("SELECT * FROM staff_tickets ORDER BY id")
        return [{"ticket_id": f"T-{row.pop('id'):04d}", **row} for row in rows]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return all refunds of this store, oldest first."""
        rows = self._db.rows("SELECT * FROM refunds ORDER BY id")
        return [{"refund_id": f"RF-{row.pop('id'):04d}", **row} for row in rows]
