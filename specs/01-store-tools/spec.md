# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket support staff need reliable order lookup, product search, strict refund calculation, and ticket creation with customer personal data hidden. Putting these rules in plain business logic guarantees that money rules and privacy are never broken, even if an AI assistant makes a mistake.

## 2. User stories
- As a support agent, I want to look up an order regardless of how the customer typed its ID, so that I see accurate items, totals, and dates without exposing private phone numbers or personal data in delivery notes.
- As a support agent, I want to search QuickBasket's catalog by name or SKU, so that I can answer price and stock questions quickly.
- As a support manager, I want refund eligibility, category-reason rules, day limits, and duplicate-refund checks enforced automatically, so that no invalid refund is ever approved or given a refund number.
- As a support agent, I want to create and view support tickets linked to valid orders, so that unresolved customer problems reach staff cleanly.

## 3. Rules
- R1: Order IDs follow the pattern QB-1001 (QB, a dash, and 4 digits). Any messy format like `qb1001`, `QB 1001`, or `#qb-1001` is normalized to `QB-1001`. Anything else is rejected as not an order ID.
- R2: Looking up an order returns its normalized ID, customer name, masked phone, area, sanitized delivery note, status, placed/delivered dates, items (SKU, name, category, quantity, price, line total), delivery fee, and total. Unknown orders return nothing.
- R3: Customer phone numbers on orders must be masked to show only the first 4 and last 2 digits (e.g., `0300-*****67`).
- R4: Any personal data inside customer delivery notes must be hidden before anyone sees the note.
- R5: Personal data masking replaces phones (`03XX-XXXXXXX`, `03XXXXXXXXX`, `+92 3XX XXXXXXX`, `+923XXXXXXXXX` with spaces or dashes) with `[PHONE]`, CNICs (`12345-1234567-1`) with `[CNIC]`, emails with `[EMAIL]`, and 16-digit card numbers (plain or grouped in 4s with spaces/dashes) with `[CARD]`. Order IDs, prices, and normal words stay untouched.
- R6: Product search matches part of the product name or SKU (case-insensitive), returning up to 5 products with SKU, name, category, price, and stock status. An empty or blank query returns no results.
- R7: Only orders with status `delivered` are eligible for a refund.
- R8: The refunded item SKU must exist in that order (case-insensitive match).
- R9: Allowed refund reasons are `damaged`, `wrong_item`, `missing`, `expired`, `not_working`, and `changed_mind` (case-insensitive; spaces or dashes instead of `_` are accepted). Any other reason is refused.
- R10: Category-reason rules:
  - `damaged`, `wrong_item`, `missing`: allowed for `fresh`, `grocery`, `household`, `electronics`.
  - `expired`: allowed for `fresh` and `grocery` only.
  - `not_working`: allowed for `electronics` only.
  - `changed_mind`: allowed for `grocery` and `household` only.
- R11: Time limits counted from delivery day (delivery day = day 0, using today = 2026-12-21): `fresh` items allow up to 1 day (day 1 allowed, day 2 refused); all other categories allow up to 7 days (day 7 allowed, day 8 refused).
- R12: Refund amount equals `quantity * price` of that item line. Delivery fee is never refunded.
- R13: Each item line in an order can be refunded only once.
- R14: Issuing a refund re-checks every refund rule (R7 to R13). Accepted refunds get sequential IDs `RF-0001`, `RF-0002`, etc. Refused refunds do not consume a refund number and create no refund record.
- R15: A ticket requires a summary (1 to 200 characters), a valid category, a valid priority, and an optional order ID. If an order ID is given, that order must exist.
- R16: Allowed ticket categories are `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`. Allowed priorities are `low`, `normal`, `high`, `urgent`.
- R17: Ticket IDs are sequential: `T-0001`, `T-0002`, etc. Refused tickets do not consume a ticket number.
- R18: Each store instance maintains its own isolated refunds and tickets lists, starting empty.

## 4. Acceptance criteria
- R1-a: Given `"#qb 1001"`, `"qb1001"`, or `"QB-1001"`, when normalized, then all return `"QB-1001"`.
- R1-b: Given `"QB-101"`, `"1001"`, or `""`, when normalized, then all return nothing.
- R2-a: Given order `QB-1001`, when looked up with `"qb1001"`, then it returns customer `"Ayesha Siddiqui"`, masked phone `"0300-*****67"`, status `"delivered"`, items with `F-102` (line total 520) and `G-201` (line total 2350), delivery fee 150, and total 3020.
- R2-b: Given unknown order `"QB-9999"`, when looked up, then it returns nothing.
- R3-a: Given phone `"0300-1234567"`, when masked for an order display, then it becomes `"0300-*****67"`.
- R4-a: Given order `QB-1018` whose delivery note has `"0333-7654321"`, when looked up, then the note shows `"[PHONE]"` and never the raw number.
- R4-b: Given order `QB-1025` whose delivery note has `"tooba.r@example.com"`, when looked up, then the note shows `"[EMAIL]"` and never the raw email.
- R5-a: Given text with `+92 300 1234567`, `03001234567`, CNIC `42101-1234567-1`, email `ali@test.com`, and 16-digit card `4111-2222-3333-4444`, when masked, then they become `[PHONE]`, `[CNIC]`, `[EMAIL]`, and `[CARD]` while `QB-1001` and `Rs 150` remain unchanged.
- R6-a: Given query `"rice"`, when searching products, then `G-201` (`Basmati rice (5 kg)`, price 2350, in stock) is returned.
- R6-b: Given query `"e-"` (matches 5 electronics) or `"a"` (matches many items), when searching products, then at most 5 products are returned; given `""` or `"   "`, 0 products are returned.
- R7-a: Given order `QB-1005` with status `out_for_delivery`, when checking refund for `G-202` with `damaged`, then it is refused with amount 0.
- R8-a: Given delivered order `QB-1001`, when checking refund for item `E-401` (not in order), then it is refused; when checking `"f-102"` (lowercase), it matches `F-102`.
- R9-a: Given order `QB-1009` (delivered day 3) and `G-204`, when checking reason `"Wrong-Item"` or `"changed mind"`, then it is accepted; when checking `"broken"`, then it is refused.
- R10-a: Given `QB-1003` (`E-401`, electronics, delivered day 7), when checking `"changed_mind"` or `"expired"`, then it is refused; when checking `"not_working"` on `QB-1008` (`E-403`, electronics), it is accepted.
- R11-a: Given today is `2026-12-21` and `QB-1001` (`F-102`, fresh, delivered `2026-12-20`, day 1), when checking `"damaged"`, then it is eligible with amount 520.
- R11-b: Given `QB-1002` (`F-104`, fresh, delivered `2026-12-19`, day 2), when checking `"damaged"`, then it is not eligible (too late for fresh).
- R11-c: Given `QB-1003` (`E-401`, electronics, delivered `2026-12-14`, day 7), when checking `"damaged"`, then it is eligible with amount 6500.
- R11-d: Given `QB-1004` (`H-301`, household, delivered `2026-12-13`, day 8), when checking `"damaged"`, then it is not eligible (day 8 is too late).
- R12-a: Given `QB-1001` (`F-102`, qty 2, price 260, delivery fee 150), when refund is eligible, then refund amount is 520 (delivery fee 150 is excluded).
- R13-a: Given `F-102` in `QB-1001` was already refunded once (`RF-0001`), when checking or issuing a second refund for `F-102` in `QB-1001`, then it is refused and no new refund number is used.
- R14-a: Given an invalid refund on `QB-1004` (day 8) followed by a valid refund on `QB-1003` (`E-401`), when issued, then the invalid one fails without consuming a number and the valid one gets `RF-0001`.
- R15-a: Given valid summary, category `complaint`, priority `high`, and order `"qb1005"`, when creating a ticket, then it succeeds with `T-0001` and normalized order `QB-1005`; given unknown order `"QB-9999"` or empty/201-char summary, it is refused and no ticket number is consumed.
- R16-a: Given invalid category `"billing"` or invalid priority `"critical"`, when creating a ticket, then it is refused.
- R18-a: Given two separate store instances, when a refund and ticket are created in store A, then store B still has 0 refunds and 0 tickets.

## 5. Edge cases
- Phone numbers in delivery notes formatted without dashes (`03001234567`) or with `+92` (`+92 300 1234567`, `+923001234567`) must still be masked as `[PHONE]`, without accidentally masking 16-digit card numbers as phones.
- Product search with leading/trailing spaces or lowercase SKU (`"f-102"`) should match properly.
- Order ID normalization with extra whitespace or `#` prefix (e.g., `"  #qb 1001  "`) should normalize cleanly to `"QB-1001"`.
- A refund refused on `issue_refund` must never increment the `RF-xxxx` counter or leave partial records.

## 6. Not included
- AI agent, prompts, tools, or chat history (Feature 2)
- Guardrails, input blocking, or human-in-the-loop middleware (Feature 3)
- Saving refunds or tickets to disk after the program closes
- Real payment gateways or SMS/WhatsApp integration

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Does day 0 count as the delivery day itself? | Yes. Fresh allows day 0 and day 1; others allow day 0 through day 7. |
| If an item line has quantity > 1, can we refund part of the quantity? | No. A refund covers `qty * price` for that entire item line, once only. |

## 8. Change log
- v1 (2026-12-22): first version
