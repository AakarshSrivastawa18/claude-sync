---
name: dc-reschedule-payload-and-apollo-split-brain
description: "DC /api/v1/order/reschedule 400 'New slot details are required' = payload must use newSlotDetails{slotId,slotStartDateTime,slotEndDateTime}, NOT flat date/time/endTime; plus Apollo cancelV1 leaks its own Hibernate error as HTTP 200 status:fail and cancels anyway → split-brain"
metadata: 
  node_type: memory
  type: reference
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-09T11:20:10.891Z
---

**`POST /dc/api/v1/order/reschedule` contract** (`OrderController:88` → `BookingRescheduleService`, repo **doctor-consultation-service**, NOT backend-wellness-consultation):
```json
{"orderId":"MOSHOW-…","newSlotDetails":{"slotId":"…","slotStartDateTime":"…","slotEndDateTime":"…"},"reason":"…"}
```
`RescheduleBookingRequest` has `@JsonIgnoreProperties(ignoreUnknown=true)`, so flat `date`/`time`/`endTime` are **silently dropped** → `newSlotDetails == null` → 400 `"New slot details are required for rescheduling"`. `userId` is `@JsonIgnore` (taken from the token). Signature in logs: 400 in 15–25ms right after `rescheduleBooking - OMS orderStatus: …` with **no** `routing reschedule to providerType` line.
Guards that were NOT the cause: `RESCHEDULE_ALLOWED_STATUSES` = {CONFIRMED, AWAITING, RESCHEDULED} (+NO_SHOW) so CONFIRMED is fine; `RESCHEDULE_TERMINAL_STATUSES` = {COMPLETED, CANCELLED, REFUNDED, FAILED, DELIVERED, REJECTED}; `MAX_RESCHEDULE_ATTEMPTS = 2`; `RESCHEDULE_WINDOW_MINUTES = 30`.

**`validateRescheduleEligibility` — the real gate (BookingRescheduleService), LIVE-CONFIRMED Sep 9 '26:**
- **ONLINE / INHOUSE_ONLINE**: allowed for CONFIRMED/AWAITING/RESCHEDULED **only within 30 min of `orderData.updatedAt`** (`RESCHEDULE_WINDOW_MINUTES=30`), else `"Reschedule window (30 min after confirmation) has expired"`. NO_SHOW allowed only if `booking.remarks` contains the DOCTOR or AMBIGUOUS no-show token.
- **IN_CLINIC / OFFLINE**: **only NO_SHOW with a DOCTOR or CLINIC no-show remark is reschedulable.** Everything else, including CONFIRMED, is rejected with `"Order status CONFIRMED does not allow rescheduling for In-Person mode"` (400). So **members cannot reschedule a confirmed in-clinic booking at all — by design, not a bug.**
Verified live on MOSHOW-1069966 (IN_CLINIC, CONFIRMED) with a correct payload + real slot `1153-2026-09-10-666390` → exactly that 400.
Real slots come from `POST /dc/api/v1/slots {skuId, providerId, serviceMode, date}` → `{morning,afternoon,evening}[]` each `{slotId, slotStartTime, slotEndTime, available}`, 15-min granularity, times in **Z/UTC** (07:30Z = 13:00 IST — a "13:00" ask means 07:30Z).

**Apollo cancel bug (verified Sep 9 '26, MOSHOW-1069966 / providerBookingId 5998):** `POST https://uatapp.apollohl.in/clinics-corporate-api-v3/api/consultation/appointment/cancelV1` returned **HTTP 200** with body `{"status":"fail","message":"could not execute statement; nested exception is org.hibernate.exception.GenericJDBCException: could not execute statement","responseCode":500}` — Apollo leaking its own internal DB error. Our side logged `APOLLO.cancel - bookingId=5998 success=false` → 500 `ONSINTE-500 … Cancellation failed at provider`. **Every retry after that returned `Slot already cancelled`**, i.e. Apollo DID cancel while reporting failure → order left **CONFIRMED in OMS + local booking while cancelled at Apollo** (split-brain). Our own hygiene issue: we surface Apollo's raw Hibernate string to the client, which makes it look like OUR DB failed (it misled me at first).

**Apollo slot granularity is 15 min** (e.g. `1153-2026-09-10-666389`, 07:15→07:30Z) — a 13:00→15:00 two-hour window is not a real slot; take slotId/times from the slots API. Related: [[dc-order-create-wallet-allocation-mismatch]], [[hc-reschedule-booking-not-found]]
