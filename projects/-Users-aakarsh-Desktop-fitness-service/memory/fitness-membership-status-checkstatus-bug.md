---
name: fitness-membership-status-checkstatus-bug
description: "fitness-service GET /membership/status (Fitpass /checkstatus) 500s — omits mandatory onsurity_order_number and can't deserialize Fitpass's array-form error message"
metadata: 
  node_type: memory
  type: project
  originSessionId: cfbb6e18-ff31-4d71-ab7f-941e9d5fb0dd
---

`GET /api/v1/fitness/membership/status?subscriptionId=X` → Fitpass `/checkstatus` returns HTTP 500 (OSPR_0000). Two distinct bugs:

1. **Missing mandatory field.** `FitpassAdapter.buildStatusRequest` sends only `onsurity_unique_identifier`; Fitpass `/checkstatus` also requires `onsurity_order_number` → responds `code 412 "The field 'onsurity_order_number' is mandatory."` The controller endpoint only accepts `subscriptionId`, so there's no way to pass the order number.
2. **Deserialization crash (the actual 500).** On error Fitpass returns `message` as a JSON array (e.g. `["The field ... is mandatory."]`), but `FitpassQueryStatusResponse.message` is a plain `String` → Jackson 3 (tools.jackson) throws MismatchedInput → wrapped as ProviderException → 500.

**Why:** `FitpassEnrollmentResponse.message` already handles this with `@JsonDeserialize(using = StringOrArrayDeserializer.class)`; the status DTO didn't reuse it. See [[jackson3-spring-boot4]].

**How to apply:** fix = add `@JsonDeserialize(using = StringOrArrayDeserializer.class)` to `FitpassQueryStatusResponse.message` (kills the 500), and pass `onsurity_order_number` through `buildStatusRequest` (requires adding an orderNumber param to the `/membership/status` endpoint). Related env gotchas: [[fitness-local-redis-idempotency-500]].

Confirmed working 2026-07-01 when all QA deps healthy: the Fitpass purchase→activation E2E is green — active-check (200), cart add (cartId), order/create (OMS orderId e.g. MOSHOW-1067181), order/confirm → Fitpass /activate-membership returns status ACTIVE "Membership activated successfully". QA deps (catalog.qa, orders.qa, otpl-db-redis) flap independently; check all before an E2E run.