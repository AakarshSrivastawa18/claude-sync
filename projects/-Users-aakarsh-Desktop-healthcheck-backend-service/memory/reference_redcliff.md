---
name: RedCliff QA integration notes
description: 3-step booking sequence at RedCliff, slot-id encoding, and per-phone-per-date dedup gotcha.
type: reference
originSessionId: 31fa56b1-c69a-4c9d-ad52-41f76d656281
---
RedCliff QA host: `https://apiqa.redcliffelabs.com`. API key header: `key: <REDCLIFF_HEADER_KEY>`.

**Booking sequence (`RedCliffProviderService.confirmBooking`):**
1. `POST /api/external/v2/center-create-booking/?lite=true` — create booking with `is_credit:false`. Returns `booking_id` (numeric, like `1384732`).
2. `POST /api/external/v2/center-confirm-booking/` — body `{booking_id, is_confirmed:true}`.
3. `POST /api/external/v2/center-update-is-credit/` — body `{booking_id, is_credit:true, remark:"HOLA"}`. **Only fires if `collection_date != today` (Asia/Kolkata).** Same-day bookings currently stay `is_credit:false` — open question whether RedCliff requires same-day to be `true`.

**Slot ID encoding:** `{skuId}__{yyyy-MM-dd}__{partnerSlotId}` where `partnerSlotId` is RedCliff's slot PK (real DB row, not arbitrary). `AppUtil.parseSlotId` decodes it. Picking a non-existent slot pk gets `"Invalid pk \"X\" - object does not exist."` — always fetch from `/api/v1/slots` first.

**Dedup gotcha:** RedCliff QA enforces `(customer_phonenumber, collection_date)` uniqueness — same phone retrying same date returns `"Cant Create more bookings today."` (silent in our logs because we only emit a generic `"Redcliffe create booking failed"`). For repeated test runs, vary the phone or the date.

**Response quirk:** `collection_slot` in `RedCliffBookingResponse` is a plain integer (slot PK), not an object. The DTO had this typed as `CollectionSlot` until May 2026 — fixed to `long`.
