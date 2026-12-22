# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md

## 1. Approach
Implement all privacy masking (`mask_pii`) in `copilot/safety.py` and all store data loading, order lookup, product search, refund validation, and ticketing (`normalize_order_id`, `Store`) in plain Python inside `copilot/store.py`. Keep zero AI calls and zero global mutable state so every `Store` instance starts isolated and deterministic.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | new | `mask_pii(text)` to mask phone, CNIC, email, and 16-digit card numbers |
| `copilot/store.py` | new | `normalize_order_id(text)` and `Store` class (R1 to R18) |
| `tests/test_store.py` | new | Unit tests covering every acceptance criterion R1-a through R18-a |

## 3. Data
```python
# Internal per-Store instance state (starts empty, isolated per Store):
self._refunds = [
    {"refund_id": "RF-0001", "order_id": "QB-1003", "sku": "E-401", "reason": "damaged", "amount": 6500}
]
self._tickets = [
    {"ticket_id": "T-0001", "summary": "Rider was rude", "category": "complaint", "priority": "high", "order_id": "QB-1005"}
]
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `mask_pii(text)` | `text: str` | masked string with `[CARD]`, `[CNIC]`, `[EMAIL]`, `[PHONE]` | R4, R5 |
| `normalize_order_id(text)` | `text: str` | `"QB-1001"` or `None` | R1 |
| `Store(data_dir="data", today=None)` | folder path and optional date string | `Store` instance with isolated tickets and refunds | R18 |
| `store.get_order(order_id)` | order ID string | order dict with masked phone & note, enriched items, or `None` | R1 to R4 |
| `store.find_products(query)` | search text | list of up to 5 product dicts | R6 |
| `store.check_refund(order_id, sku, reason)` | order ID, SKU, reason | `{"eligible": bool, "amount": int, "message": str}` | R7 to R13 |
| `store.issue_refund(order_id, sku, reason)` | order ID, SKU, reason | `{"ok": True, "refund_id": "RF-0001", "amount": int}` or `{"ok": False, "error": str}` | R14 |
| `store.create_ticket(summary, category, priority, order_id=None)` | summary, category, priority, optional order ID | `{"ok": True, "ticket_id": "T-0001"}` or `{"ok": False, "error": str}` | R15 to R17 |
| `store.list_tickets()` | none | list of ticket dicts | R18 |
| `store.list_refunds()` | none | list of refund dicts | R18 |

## 5. Screens
None in Feature 1 (plain Python modules checked via `pytest` and short Python verification calls).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R1a_normalize_order_id_valid_variants` | R1-a | `tests/test_store.py` |
| `test_R1b_normalize_order_id_invalid_returns_none` | R1-b | `tests/test_store.py` |
| `test_R2a_get_order_returns_full_masked_details` | R2-a | `tests/test_store.py` |
| `test_R2b_get_order_unknown_returns_none` | R2-b | `tests/test_store.py` |
| `test_R3a_order_phone_is_masked_first_4_last_2` | R3-a | `tests/test_store.py` |
| `test_R4a_delivery_note_masks_phone` | R4-a | `tests/test_store.py` |
| `test_R4b_delivery_note_masks_email` | R4-b | `tests/test_store.py` |
| `test_R5a_mask_pii_masks_all_types_keeps_other_text` | R5-a | `tests/test_store.py` |
| `test_R6a_find_products_by_name_or_sku` | R6-a | `tests/test_store.py` |
| `test_R6b_find_products_limit_5_and_empty_query` | R6-b | `tests/test_store.py` |
| `test_R7a_only_delivered_orders_can_refund` | R7-a | `tests/test_store.py` |
| `test_R8a_sku_must_exist_in_order_case_insensitive` | R8-a | `tests/test_store.py` |
| `test_R9a_reason_normalization_and_invalid_refused` | R9-a | `tests/test_store.py` |
| `test_R10a_category_reason_matrix` | R10-a | `tests/test_store.py` |
| `test_R11a_fresh_day_1_is_eligible` | R11-a | `tests/test_store.py` |
| `test_R11b_fresh_day_2_is_too_late` | R11-b | `tests/test_store.py` |
| `test_R11c_non_fresh_day_7_is_eligible` | R11-c | `tests/test_store.py` |
| `test_R11d_non_fresh_day_8_is_too_late` | R11-d | `tests/test_store.py` |
| `test_R12a_refund_amount_excludes_delivery_fee` | R12-a | `tests/test_store.py` |
| `test_R13a_item_line_can_only_be_refunded_once` | R13-a | `tests/test_store.py` |
| `test_R14a_refused_refund_uses_no_number` | R14-a | `tests/test_store.py` |
| `test_R15a_create_ticket_validation_and_numbering` | R15-a | `tests/test_store.py` |
| `test_R16a_create_ticket_rejects_invalid_category_or_priority` | R16-a | `tests/test_store.py` |
| `test_R18a_stores_keep_isolated_refunds_and_tickets` | R18-a | `tests/test_store.py` |

## 7. Risks
- **Regex overlap in `mask_pii`:** A 16-digit card number (`0300123456789012` or `4111-2222-3333-4444`) could partially match phone or CNIC rules if phone runs first. Mitigation: match `[CARD]`, `[CNIC]`, and `[EMAIL]` before `[PHONE]`, and use word/digit boundary assertions.
- **Date boundary off-by-one:** Day 0 is the delivery date itself, so `(today - delivered_on).days` must be `<= 1` for `fresh` and `<= 7` for other categories. Mitigation: explicit tests on Day 1, Day 2, Day 7, and Day 8.
