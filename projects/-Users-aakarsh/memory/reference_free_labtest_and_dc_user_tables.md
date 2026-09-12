---
name: free-labtest-and-dc-user-tables
description: "Free labtest is marked by diagnostics orders.amount=0 and \"credited back\" by flipping amount 0→1; DC user table is one row per (user_id, on_behalf_of) member"
metadata: 
  node_type: memory
  type: reference
  originSessionId: d033462c-f8ff-40d4-9ed3-e3598f0015aa
  modified: 2026-09-09T12:23:17.778Z
---

Verified Sep 9 2026 against `~/LabTest/backend-wellness-diagnostics` (HEAD 98eb1ac9) and
`~/Desktop/backend-wellness-consultation` (HEAD 5a51c2e0).

**Free labtest = `orders.amount = 0`** in the diagnostics DB. There is no `is_free` column —
zero amount IS the marker. Only one repo method reads it:
`OrdersRepository.findAllByUserIdAndAmount(userId, BigDecimal.ZERO)` (OrdersRepository.java:27),
with exactly two callers:
- `HomePageService.checkForPastOrders` (HomePageService.java:285) — counts used free tests by
  parsing `orders.session_map` JSON (entity field `orderData`) into TransactionData and matching
  skuIds against the plan's `wellnessOfferings` sku list; eligible if `usedFreeTests < totalAllowedFreeTests`.
- `OrderService.creditFreeTestForUser` (OrderService.java:2293).

**Crediting a free test back = setting `amount` from 0 to 1** (`BigDecimal.ONE`,
OrderService.java:2318). That's the whole mechanic: amount=1 no longer matches the amount=0
query, so the order stops counting against the user's free-test quota. Guard: it only flips
orders where ALL child rows are in {CREATED, CANCELLED, ORDER_PLACE_FAILED, CANCEL_SUCCESS,
FAILED}. Triggers: `PATCH /internal/user/{userId}/credit-free-test` (OrderController.java:120),
cancellation callbacks (CallbackService.java:498/637), cancel + reschedule (OrderService.java:1489/2075).
Child status column is `child_orders.child_order_status`, FK `master_order_id`.

**Schema-name caution:** the `orders` entity declares no schema (prod datasource is `${MYSQL_HOST}`).
The only hardcoded schema in the repo is `prod_diagnostics_services` (OnsurityMember.java:9) — verify
which of that vs `prod_diagnostics` is live before running queries.

**DC `user` table** (UserEntity.java:14) is **one row per member**, not per account:
`user_id` = primary account holder, `on_behalf_of` = the member the row is for (self or dependent),
plus `beneficiary_id`, `member_name`, `member_phone_number`, `relation`,
`no_of_consultations_left` / `total_no_of_consultation` / `no_of_personal_consultation`,
`have_group_policy`, `is_wellness_dependant`, `joining_date`, `is_active`.
So "all users and their members" = `GROUP BY user_id` over this table.
Two creation paths in UserService: beneficiary/self (line ~60, real counts from
`consultationService.countConsultations`) and wellness dependant (line ~140, always 0/0/0 with
`is_wellness_dependant = true`).

Related: [[project_dc_consultation_count_logic]], [[project_dc_consultation_negative_race]],
[[project_diagnostics_sibling_invoice_gap]].
