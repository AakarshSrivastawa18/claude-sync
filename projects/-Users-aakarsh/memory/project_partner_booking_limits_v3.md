---
name: partner-booking-limits-v3
description: "Booking limits v3 FINAL (Sep 10 '26): per-USER per spec — Redcliffe 4 PAID orders per IST slot-day (no state filter, OS-LT-ERC-409), Healthians 1 active future booking (OS-LT-ERC-410); ids+status from OMS listing; hc PR #83 (6a5975b) open to qa; phone keying + OMS ids-by-phone endpoint ABANDONED"
metadata:
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-11T11:48:44.861Z
---

Third incarnation of partner booking limits (PR #70 → revert #71 → PR #73 → revert #74). Architecture per user: **no hc_booking columns — associations from OMS**. FINAL keying per user's authoritative spec: **"Fix these .. according to UserId not phone"** — the earlier phone-keyed design (justified by the sandbox's live per-phone cap) and its OMS `/orders/ids-by-phone` endpoint were both DISCARDED; OMS branch `feature/order-ids-by-phone` deleted, no OMS change ships.

**Spec (authoritative, from user):**
- **Redcliffe** (OS-LT-ERC-409): per user_id, max 4 (`booking.limit.redcliffe.per-day`) orders per **IST calendar day of the CHOSEN slot**; COUNT of distinct orders; **no booking-state filter** — any paid order counts incl. CANCELLED/REJECTED. "Paid" derived from OMS listing order status ∉ {INITIATED, PAYMENT_PENDING, FAILED, ABANDONED} (listing has no payment_status field).
- **Healthians** (OS-LT-ERC-410): per user_id, max 1 active (`booking.limit.healthian.active`); EXISTS on slot_state ∈ [CONFIRMED, PENDING_CONFIRMATION, RESCHEDULED, RESCHEDULE_REQUESTED] AND slot_start >= now ("placed but not collected", future only).

**Implementation** (`feature/partner-booking-limits-v3`, commit 6a5975b, **PR #83** open to qa; sibling ValidateCart every-item fix = **PR #84** ec87074): `BookingLimitService.enforceLimit(userId, partnerId, slotStart)` hooked before `createOrderInOms`; `enforceLimitForReschedule(userId, partnerId, newSlot, orderId)` (Redcliffe-only, self-excluding — Healthians lock would always block its own reschedule). `fetchPaidOrderIds` → `GET /order/api/v2/listing?userId&productType=HEALTHCHECK&limit=100`; `OmsOrderListingResponse.Row(orderId, status)`. Repo: `countByOrderIdInAndPartnerIdAndSlotStartTimeBetween(+AndOrderIdNot)`, `existsByOrderIdInAndPartnerIdAndSlotStateInAndSlotStartTimeAfter`. IST day → UTC storage window (hc_booking slot times are UTC LocalDateTime). Fail-open everywhere; ≤0 config disables. Tests 9/9, suite 847 = 5-failure baseline; JPA derived names validate only at boot.

**Early gates added Sep 11 '26 (uncommitted, branch qa, atop merged 8af55d1 restricted-tests work):**
provider-list now flags a Healthians card `isApplicable:false` + OS-LT-ERC-410 display text via new
non-throwing `BookingLimitService.isHealthianActiveLocked(userId, partnerId)` (ProviderController
stamps @AuthUserId onto ProviderListingFilterRequest.userId — field added); cart add/update calls
`enforceLimit` from `ValidateCart.enforceBookingLimits` (partnerId = request else providerDoc;
slotStart parsed from cart slotDetails.startTime, null → Redcliffe defers to order-create).
Redcliffe deliberately NOT flagged on the listing (cap is per chosen-slot IST day). Restriction
message outranks limit message on a card. 7 new tests; suite = 5-failure baseline.

**Sep 11 live test found + fixed two blockers (uncommitted with the early gates):** (1) the
"verify at QA" gotcha was REAL — OMS listing with productType=HEALTHCHECK returns 0 rows vs 22
under HEALTH_CHECK → fetchPaidOrderIds always empty → ALL limits silently dead on QA since PR #83
deployed; fixed CommonConstants.PRODUCT_TYPE_HEALTHCHECK to "HEALTH_CHECK" (details endpoint
accepts both — verified). (2) ValidateCart→BookingLimitService closed the bean cycle
PartnerGatewayRegistry→ThyroCareGateway→ThyroCareSlotPatientResolver→CartService→ValidateCart —
context wouldn't boot (Mockito tests can't catch this); fixed via explicit ctor + @Lazy.
Live E2E (local bootRun, repo .env, QA DB): flipping user's REJECTED Healthians booking
MOSHOW-1070317 (future slot) to CONFIRMED → cart attach 400 OS-LT-ERC-410 + provider-list flags
Healthians; reverted after. Healthians partnerId=6a057c12cf174dd05e07ceef /
providerId=6a058458cf174dd05e07cefe; Redcliffe partnerId=69e72f30fb3e0ac5ef07659f. Handy
non-fasting multi-partner test sku: "Urea, Serum" 6a9d279ae6e6adacf447bc20 (Healthians+ThyroCare).

**Gotchas kept from the phone era:** hc must send productType matching orders.product_type (legacy `PRODUCT_TYPE_HEALTHCHECK="HEALTHCHECK"` vs DB `HEALTH_CHECK` — check what the listing endpoint expects; the listing API takes HEALTHCHECK per its own enum, verify at QA). Check is best-effort: bypass orders with no hc_booking row are invisible; the decline→REJECTED path is the safety net. Partner-side Redcliffe sandbox still enforces per-PHONE across users — our per-user check won't prevent multi-account same-phone exhaustion. OMS on-prem-qa has orphan `PaymentStatusNotificationControllerTest` breaking compileTestJava (pre-existing, restored untouched). Related: [[redcliffe-thyrocare-callback-flow]]
