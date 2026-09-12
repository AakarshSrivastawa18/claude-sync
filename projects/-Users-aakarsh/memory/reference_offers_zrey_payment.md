---
name: reference-offers-zrey-payment
description: "How offer-service integrates with the Zrey payment gateway, including the /api/v1/payment endpoint"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 801bd26b-1dd1-4a47-a9dd-c8a345ce291c
---

offer-service pulls payment/transaction status from the **Zrey payment gateway** (not the internal payment-service).

- `PaymentQueryService.getPaymentDetails()` calls `GET {zrey-service-base-url}{get-transaction-details}{referenceId}`.
- Resolves to prod `https://zrey.onsurity.com/api/v1/payment?thash={referenceId}`; QA uses `https://zrey.qa.onsurity.org/internal/api/v1/payment?thash={referenceId}`.
- Call chain: `processPaymentStatus()` → `getPaymentDetails()` → Zrey GET.
- Config keys: `zrey-service-base-url`, `get-transaction-details` (in offers application-*.properties).

So `/api/v1/payment` **is** used by offer-service in code — it's a Zrey call. In prod ELK it is dormant: **0 hits over 60 days** (checked 2026-07-02, retention back to 2026-05-03) for `zrey`/`api/v1/payment`/`thash`/`processPaymentStatus started`/`getPaymentDetails`. The live offer payment flow instead runs through the inbound `/callback/payment?thash=` receiver (`PaymentController`, ~1816 hits/60d) plus outbound `client-payment-status` (~232 hits/60d).

Diagnostics + dc-consultation-service integrate with payments via `/payments/internal/v1/client-payment-status` (outbound) + their own `/callback/payment` (inbound) — NOT via the Zrey /api/v1/payment or the payment-service mandate/juspay/retry/cpanel endpoints.
