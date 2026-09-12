---
name: hc-reschedule-booking-not-found
description: "HC reschedule 404 'We couldn't find that booking' = no hc_booking row; deployed qa code does findByOrderId().orElseThrow with NO fallback/log. MOSHOW-1069804 never went through healthcheck create/confirm (child CONFIRMED+payment_mode NULL vs normal ORDER_BOOKED+CARDS)"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-09T10:51:25.976Z
---

**VERIFIED Sep 9 2026** — `POST /hc/api/v1/healthcheck/reschedule` for `MOSHOW-1069804` → **404** `"We couldn't find that booking. Please refresh and try again."` (`ApiError.BOOKING_NOT_FOUND`).

**Mechanism (deployed `origin/qa` code):** `OrderService.rescheduleOrder` does `fetchOrderDetails` (succeeds — OMS returns 200; verified both `productType=HEALTHCHECK` and `HEALTH_CHECK` work, spelling is NOT the issue) then
`hcBookingRepository.findByOrderId(orderId).orElseThrow(() -> BOOKING_NOT_FOUND)` — **no fallback, no log line**, which matches the observed logs exactly (no `fetchOrderDetails - OMS ...` error, no reconstruct warn, just `Resource not found`).

**Why no hc_booking row — PROVEN: no INSERT was ever attempted on the QA DB.**
- hc_booking auto-increment is **contiguous** across the period: id 260 = MOSHOW-1069788 (Sep 8 13:18), id 261 = MOSHOW-1069823 (Sep 9 05:21); only ids 2/10/12 missing table-wide. A failed or rolled-back insert would have burned an id → so NOT a constraint error, NOT a rollback, NOT a delete.
- **The order's cart does not exist in QA**: order says `cart_id 2701`, but QA cart 2701 is a **VACCINATION** cart for a **different user** (606eac8f57a11e40512cf31c) created Sep 9 08:00 — 12h+ AFTER the order. So it wasn't built from a QA cart.
- **QA healthcheck did receive the confirm and rejected it**: OMS audit shows payment SUCCESS 19:24:01 → `PENDING_CONFIRMATION` 19:24:01 (= OMS `markOrderPendingConfirmation`, downstream confirm non-2xx) — exactly what happens when hc_booking is missing (404 BOOKING_NOT_FOUND). Row was already absent 40s after creation.
- **CONFIRMED was then forced by hand**: two separate later writes — master → CONFIRMED + vendor_booking_id 1388758 at 19:24:09, child → CONFIRMED/CONFIRMED/1388758 at 19:24:45. healthcheck's `updateOmsOnConfirm` writes master+child in ONE call with child `status=SUCCESS` + `partnerStatus=ORDER_BOOKED`, never CONFIRMED/CONFIRMED.
- **Cluster, not a one-off**: ALL four HEALTH_CHECK orders created Sep 8 19:01–20:12 UTC (1069802, 1069804, 1069806, 1069808) have zero hc_booking rows → one actor, one ~70-min session.
- **Unprovable from logs (rolled; retention starts Sep 9 10:19):** the caller's identity. Most consistent with healthcheck run OUTSIDE the QA stack (own cart+booking DB) against QA OMS, then OMS status patched manually.

Differential against normal healthcheck-created Redcliffe orders:

| order | payment_mode | child partner_status | child status | hc_booking |
|---|---|---|---|---|
| **MOSHOW-1069804** | **NULL** | **CONFIRMED** | **CONFIRMED** | **missing** |
| MOSHOW-1069889 | CARDS | ORDER_BOOKED | SUCCESS | present |
| MOSHOW-1069903 | NET_BANKING | ORDER_BOOKED | SUCCESS | present |

healthcheck's `updateOmsOnConfirm` always stamps child `status=SUCCESS` + `partnerStatus=ORDER_BOOKED` (`PARTNER_STATUS_ORDER_BOOKED`), and the Redcliffe callback never maps to CONFIRMED — so CONFIRMED/CONFIRMED + NULL payment_mode means the OMS rows were written directly against OMS (create + `/update/status`, payment via the OMS stub), bypassing `createBooking`/`saveBooking`. **Not proven from logs** (Sep-8 19:23 UTC window had rolled; healthcheck QA retention started 10:19 next day) — would be confirmed by the Sep-8 create logs or the caller's audit.

**Gotchas:** `saveBooking` logs `rows: {}` from `int saved = 0` that is never incremented — **"rows: 0" is a cosmetic logging bug, NOT proof the save failed**. `hc_booking_audit` table exists but has 0 rows (unused). Nothing in the code deletes hc_booking rows.

**Fix already in progress locally:** the user's UNCOMMITTED working tree adds `reconstructBookingFromOms` (+ `HcBooking.reconstructed`, `OrderFetchResponse` / `OrderValidator` changes) which rebuilds the row from OMS `childOrderInfo.partnerBookingId` + request partnerId — that path would have handled MOSHOW-1069804 (partnerBookingId 1388758 present). Not on `qa`, not deployed. Related: [[hc-no-refund-on-cancel]], [[redcliffe-thyrocare-callback-flow]]
