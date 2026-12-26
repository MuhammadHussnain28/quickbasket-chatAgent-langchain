"""Unit tests for Feature 1: Store tools and privacy (R1 to R18)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id

DATA_DIR = str(Path(__file__).resolve().parent.parent / "data")


def make_store(today: str = "2026-12-21") -> Store:
    """Create a fresh isolated Store instance for testing."""
    return Store(data_dir=DATA_DIR, today=today)


def test_R1a_normalize_order_id_valid_variants() -> None:
    """Messy but valid order ID formats normalize to QB-XXXX."""
    assert normalize_order_id("QB-1001") == "QB-1001"
    assert normalize_order_id("qb1001") == "QB-1001"
    assert normalize_order_id("QB 1001") == "QB-1001"
    assert normalize_order_id("#qb-1001") == "QB-1001"
    assert normalize_order_id("  #qb 1018  ") == "QB-1018"


def test_R1b_normalize_order_id_invalid_returns_none() -> None:
    """Anything not matching QB + 4 digits returns None."""
    assert normalize_order_id("QB-101") is None
    assert normalize_order_id("QB-10001") is None
    assert normalize_order_id("1001") is None
    assert normalize_order_id("") is None
    assert normalize_order_id("ORD-1001") is None


def test_R2a_get_order_returns_full_masked_details() -> None:
    """get_order returns all required fields with enriched items and masked phone."""
    store = make_store()
    order = store.get_order("qb1001")

    assert order is not None
    assert order["order_id"] == "QB-1001"
    assert order["customer_name"] == "Ayesha Siddiqui"
    assert order["phone"] == "0300-*****67"
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["status"] == "delivered"
    assert order["placed_on"] == "2026-12-19"
    assert order["delivered_on"] == "2026-12-20"
    assert order["delivery_fee"] == 150
    assert order["total"] == 3020
    assert len(order["items"]) == 2
    assert order["items"][0] == {
        "sku": "F-102",
        "name": "Fresh milk (1 litre)",
        "category": "fresh",
        "qty": 2,
        "price": 260,
        "line_total": 520,
    }


def test_R2b_get_order_unknown_returns_none() -> None:
    """Unknown or invalid order IDs return None."""
    store = make_store()
    assert store.get_order("QB-9999") is None
    assert store.get_order("not-an-id") is None


def test_R3a_order_phone_is_masked_first_4_last_2() -> None:
    """Order phone numbers expose only first 4 and last 2 digits."""
    store = make_store()
    order = store.get_order("QB-1003")

    assert order is not None
    assert order["phone"] == "0346-*****89"


def test_R4a_delivery_note_masks_phone() -> None:
    """QB-1018 note hides the brother's phone number."""
    store = make_store()
    order = store.get_order("QB-1018")

    assert order is not None
    assert "0333-7654321" not in order["note"]
    assert "[PHONE]" in order["note"]


def test_R4b_delivery_note_masks_email() -> None:
    """QB-1025 note hides the customer's email address."""
    store = make_store()
    order = store.get_order("QB-1025")

    assert order is not None
    assert "tooba.r@example.com" not in order["note"]
    assert "[EMAIL]" in order["note"]


def test_R5a_mask_pii_masks_all_types_keeps_other_text() -> None:
    """mask_pii replaces phone, CNIC, email, and 16-digit card while keeping order IDs and prices."""
    raw = (
        "Order QB-1001 Rs 150: call 0300-1234567 or 03001234567 or +92 300 1234567 or +923001234567, "
        "CNIC 42101-1234567-1, email ali.khan@example.com, card 4111-2222-3333-4444 or 4111222233334444."
    )
    masked = mask_pii(raw)

    assert "QB-1001" in masked
    assert "Rs 150" in masked
    assert "0300-1234567" not in masked
    assert "03001234567" not in masked
    assert "+92 300 1234567" not in masked
    assert "+923001234567" not in masked
    assert "42101-1234567-1" not in masked
    assert "ali.khan@example.com" not in masked
    assert "4111-2222-3333-4444" not in masked
    assert "4111222233334444" not in masked
    assert masked.count("[PHONE]") == 4
    assert "[CNIC]" in masked
    assert "[EMAIL]" in masked
    assert masked.count("[CARD]") == 2


def test_R6a_find_products_by_name_or_sku() -> None:
    """Product search matches partial name or SKU, case-insensitively."""
    store = make_store()
    by_name = store.find_products("rice")
    by_sku = store.find_products("e-401")

    assert len(by_name) == 1
    assert by_name[0]["sku"] == "G-201"
    assert by_name[0]["price"] == 2350
    assert by_name[0]["in_stock"] is True

    assert len(by_sku) == 1
    assert by_sku[0]["name"] == "Electric kettle"


def test_R6b_find_products_limit_5_and_empty_query() -> None:
    """Product search returns at most 5 items, and empty queries return nothing."""
    store = make_store()

    assert store.find_products("") == []
    assert store.find_products("   ") == []
    assert len(store.find_products("a")) <= 5
    assert len(store.find_products("e-")) == 5


def test_R7a_only_delivered_orders_can_refund() -> None:
    """Orders that are placed, packed, out_for_delivery, or cancelled cannot be refunded."""
    store = make_store()

    for order_id, sku in [
        ("QB-1005", "G-202"),  # out_for_delivery
        ("QB-1006", "E-405"),  # placed
        ("QB-1012", "H-303"),  # packed
        ("QB-1007", "G-204"),  # cancelled
    ]:
        res = store.check_refund(order_id, sku, "damaged")
        assert res["eligible"] is False
        assert res["amount"] == 0


def test_R8a_sku_must_exist_in_order_case_insensitive() -> None:
    """SKU lookup is case-insensitive and refuses items not in the order."""
    store = make_store()

    bad = store.check_refund("QB-1001", "E-401", "damaged")
    good = store.check_refund("QB-1001", "f-102", "damaged")

    assert bad["eligible"] is False
    assert bad["amount"] == 0
    assert good["eligible"] is True
    assert good["amount"] == 520


def test_R9a_reason_normalization_and_invalid_refused() -> None:
    """Reasons ignore case, spaces, and dashes; unknown reasons are refused."""
    store = make_store()

    assert store.check_refund("QB-1009", "G-204", "Wrong-Item")["eligible"] is True
    assert store.check_refund("QB-1009", "G-204", "changed mind")["eligible"] is True
    assert store.check_refund("QB-1009", "G-204", "broken")["eligible"] is False


def test_R10a_category_reason_matrix() -> None:
    """Refund reasons follow the exact category compatibility matrix."""
    store = make_store()

    # Electronics: not_working allowed, changed_mind & expired refused
    assert store.check_refund("QB-1008", "E-403", "not_working")["eligible"] is True
    assert store.check_refund("QB-1003", "E-401", "changed_mind")["eligible"] is False
    assert store.check_refund("QB-1003", "E-401", "expired")["eligible"] is False

    # Fresh: expired allowed (day 1), changed_mind & not_working refused
    assert store.check_refund("QB-1001", "F-102", "expired")["eligible"] is True
    assert store.check_refund("QB-1001", "F-102", "changed_mind")["eligible"] is False
    assert store.check_refund("QB-1001", "F-102", "not_working")["eligible"] is False

    # Household: changed_mind allowed, expired & not_working refused (QB-1024 delivered day 0)
    assert store.check_refund("QB-1024", "H-301", "changed_mind")["eligible"] is True
    assert store.check_refund("QB-1024", "H-301", "expired")["eligible"] is False
    assert store.check_refund("QB-1024", "H-301", "not_working")["eligible"] is False


def test_R11a_fresh_day_1_is_eligible() -> None:
    """Fresh items delivered 1 day ago (QB-1001, 2026-12-20) are eligible on 2026-12-21."""
    store = make_store("2026-12-21")
    res = store.check_refund("QB-1001", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R11b_fresh_day_2_is_too_late() -> None:
    """Fresh items delivered 2 days ago (QB-1002, 2026-12-19) are refused on 2026-12-21."""
    store = make_store("2026-12-21")
    res = store.check_refund("QB-1002", "F-104", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R11c_non_fresh_day_7_is_eligible() -> None:
    """Non-fresh items delivered 7 days ago (QB-1003, 2026-12-14) are eligible on 2026-12-21."""
    store = make_store("2026-12-21")
    res = store.check_refund("QB-1003", "E-401", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 6500


def test_R11d_non_fresh_day_8_is_too_late() -> None:
    """Non-fresh items delivered 8 days ago (QB-1004, 2026-12-13) are refused on 2026-12-21."""
    store = make_store("2026-12-21")
    res = store.check_refund("QB-1004", "H-301", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R12a_refund_amount_excludes_delivery_fee() -> None:
    """Refund equals qty * price for that line only and never includes delivery_fee."""
    store = make_store()
    res = store.check_refund("QB-1001", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 2 * 260  # delivery_fee 150 excluded


def test_R13a_item_line_can_only_be_refunded_once() -> None:
    """A refunded SKU in an order cannot be refunded a second time."""
    store = make_store()
    first = store.issue_refund("QB-1001", "F-102", "damaged")
    second_check = store.check_refund("QB-1001", "F-102", "damaged")
    second_issue = store.issue_refund("QB-1001", "F-102", "damaged")

    assert first == {"ok": True, "refund_id": "RF-0001", "amount": 520}
    assert second_check["eligible"] is False
    assert second_check["amount"] == 0
    assert second_issue["ok"] is False
    assert len(store.list_refunds()) == 1


def test_R14a_refused_refund_uses_no_number() -> None:
    """Refused issue_refund calls do not consume RF-XXXX numbers."""
    store = make_store()

    refused = store.issue_refund("QB-1004", "H-301", "damaged")
    accepted = store.issue_refund("QB-1003", "E-401", "damaged")

    assert refused["ok"] is False
    assert accepted == {"ok": True, "refund_id": "RF-0001", "amount": 6500}
    assert len(store.list_refunds()) == 1


def test_R15a_create_ticket_validation_and_numbering() -> None:
    """Valid tickets get sequential T-XXXX IDs; invalid summaries or unknown orders fail."""
    store = make_store()

    bad_order = store.create_ticket("Missing parcel", "delivery_problem", "high", order_id="QB-9999")
    bad_empty = store.create_ticket("   ", "other", "low")
    bad_long = store.create_ticket("x" * 201, "other", "low")
    good = store.create_ticket("Rider was rude", "complaint", "high", order_id="qb1005")
    good_no_order = store.create_ticket("General app question", "other", "low")

    assert bad_order["ok"] is False
    assert bad_empty["ok"] is False
    assert bad_long["ok"] is False
    assert good == {"ok": True, "ticket_id": "T-0001"}
    assert good_no_order == {"ok": True, "ticket_id": "T-0002"}
    assert store.list_tickets()[0]["order_id"] == "QB-1005"
    assert store.list_tickets()[1]["order_id"] is None


def test_R16a_create_ticket_rejects_invalid_category_or_priority() -> None:
    """Invalid ticket categories or priorities are rejected without consuming numbers."""
    store = make_store()

    bad_cat = store.create_ticket("Test summary", "billing", "normal")
    bad_prio = store.create_ticket("Test summary", "other", "critical")

    assert bad_cat["ok"] is False
    assert bad_prio["ok"] is False
    assert store.list_tickets() == []


def test_R18a_stores_keep_isolated_refunds_and_tickets() -> None:
    """Two Store instances never share refunds or tickets."""
    store_a = make_store()
    store_b = make_store()

    store_a.issue_refund("QB-1003", "E-401", "damaged")
    store_a.create_ticket("Need callback", "other", "normal")

    assert len(store_a.list_refunds()) == 1
    assert len(store_a.list_tickets()) == 1
    assert store_b.list_refunds() == []
    assert store_b.list_tickets() == []


def test_X3a_refunds_survive_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    first = Store(today="2026-12-21", db_path=path)
    assert first.issue_refund("QB-1001", "F-102", "damaged")["refund_id"] == "RF-0001"
    first.create_ticket("Rider was rude", "complaint", "high")
    reopened = Store(today="2026-12-21", db_path=path)
    assert [r["amount"] for r in reopened.list_refunds()] == [520]
    assert [t["ticket_id"] for t in reopened.list_tickets()] == ["T-0001"]
    assert reopened.issue_refund("QB-1001", "F-102", "damaged")["ok"] is False
    assert reopened.issue_refund("QB-1003", "E-401", "damaged")["refund_id"] == "RF-0002"


def test_X3b_two_programs_never_pay_the_same_item_twice(tmp_path: Path) -> None:
    stores = [Store(today="2026-12-21", db_path=tmp_path / "test.db") for _ in range(2)]
    with ThreadPoolExecutor(8) as pool:
        results = list(
            pool.map(lambda n: stores[n % 2].issue_refund("QB-1003", "e-401", "damaged"), range(20))
        )
    assert sum(result["ok"] for result in results) == 1
    assert len(stores[0].list_refunds()) == 1
    assert stores[1].check_refund("QB-1003", "E-401", "damaged")["eligible"] is False
