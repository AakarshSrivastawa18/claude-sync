---
name: hc-no-refund-on-cancel
description: "LIVE-VERIFIED (Sep 7 2026, QA) — cancelling a paid health-check order does NOT initiate any refund; order goes CANCELLED while payment stays PAID; refunds only via explicit OMS /order/refund/api/v1/initiate (Ops)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c7489c8-8480-4781-8f89-eafa311edd34
  modified: 2026-09-07T09:12:10.973Z
---

Live QA test (Sep 7 2026): order MOSHOW-1069497 (TSH sku 69e73171fb3e0ac5ef0765d5, ThyroCare
partner 6a684d5ff8dc33ae1f5829e1 / provider 6a685142f8dc33ae1f582b30, HOME_COLLECTION) — paid ₹999
via OMS `POST /order/api/v2/payment/confirm` stub, ThyroCare booked (VL28F87C, CONFIRMED), then
cancelled via `/hc/api/v1/healthcheck/cancel`. Result: OMS orderStatus=CANCELLED, child
COSHOW-1069498 CANCELLED, **paymentStatus stayed PAID, amountPaid 999 — zero refund activity in
OMS logs**. Refunds exist only behind explicit `POST /order/refund/api/v1/initiate`
(RefundController → RefundService) + gateway callback; nothing calls it on CANCELLED.

HC QA E2E recipe (worked end-to-end):
1. add-to-cart → cart/update (provider+partner+addressId+slotDetails) → `/hc/api/v1/healthcheck/create {cartId, billingAddressId}` → orderId + OS-PAY txn
2. Pay: `POST https://orders.qa.onsurity.org/order/api/v2/payment/confirm {userId, orderId, paymentsTxnId, paymentStatus:SUCCESS}` → OMS auto-calls hc `/api/v1/healthcheck/confirm` → partner book
3. Cancel: `POST /hc/api/v1/healthcheck/cancel` — **userId required in body** (@NotBlank fires before @AuthUserId injection); ThyroCare rejects cancel for ~2 min after booking ("still syncing") and hc returns early WITHOUT OMS update on partner-cancel rejection (OrderService.cancelOrder:309)

Layer 2 (Sep 7 live test): even the MANUAL refund path is broken on QA for HC — OMS
`/order/refund/api/v1/initiate?productId=HEALTH_CHECK` → payments `/payments/internal/api/v1/initiate-refund`
→ AccessManagementInterceptor: client HEALTHCHECK_QA (internal id 90) has NO INITIATE_REFUND access
grant (redis key PAYMENTS_ACCESS_CONTROL_90_INITIATE_REFUND null, then "Exception occurred while
validating client access") → ACCESS_DENIED → OS_PAY_4102 → OMS_REF_5001. productId must be exactly
`HEALTH_CHECK` (startsWith match in AppUtil.mapProductIdToClientId); `HEALTHCHECK` silently falls
back to PERSONAL_PURCHASE. Fixes needed: (1) payments access-control grant for client 90 +
cache clear, (2) wire a trigger (OMS auto-initiate on paid→CANCELLED, or hc-service calls initiate
post-cancel). Dental documents this as intentional: cancel = status only, refund flow (PRD §10.2)
"lives elsewhere" — but for HC that elsewhere doesn't exist yet.

Gotchas: ThyroCare sandbox slots only for pincode 201204 (380006 empty, 245304 "no clusters");
Redcliffe sandbox rejects booking "Package not valid" (vendorSkuId Test123); Orange Health confirm
also 400s on QA. OMS details API: `GET /order/api/v2/details/{id}?userId=..&productType=HEALTH_CHECK`.
Minor bug seen: Zoho Desk update on cancel WARNs "ticket_id (booking id) is required".
Leftover QA data: MOSHOW-1069493 paid but stuck HOLD (Redcliffe book failed after payment).
Related: [[fitpass-order-stuck-created]]
