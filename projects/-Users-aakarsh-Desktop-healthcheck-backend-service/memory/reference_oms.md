---
name: Onsurity OMS service
description: OMS QA host and the correct status-update path (application-qa.properties had a typo until May 2026).
type: reference
originSessionId: 31fa56b1-c69a-4c9d-ad52-41f76d656281
---
OMS service (Order Management System) for the healthcheck flow:

- **QA host:** `https://orders.qa.onsurity.org`
- **Status update path:** `/order/api/v2/update/status` (POST, JSON body matching `OrderUpdateRequest`)
- **Get-order path:** `/order/api/v3/order/{orderId}/details`

Spring property keys: `order.service.base-url`, `order.service.update-path`, `order.service.get-path`.

Gotcha: as of 2026-05-02, `application-qa.properties` had `update-path` as `/order/api/v2/status/update` (segments swapped) — this caused 404s end-to-end and was fixed. If OMS calls 404 again with that swapped path in logs, check whether the QA file was regressed or whether OMS itself moved the endpoint.

`OrderService.updateOrderStatus` throws `AbstractBadRequestException(ApiError.OMS_ERROR, ...)` on failure → HTTP 400 with `statusCode: OS-LT-OMS-400`. Note: this fails the entire `/healthcheck/confirm` call even though the partner has already booked — the user has not yet decided whether OMS failure should be best-effort instead.
