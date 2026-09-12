---
name: diagnostics-sibling-invoice-gap
description: "Why multi-item diagnostics checkouts show \"invoice not updated\" on all but the first child order — diagnostics has no Orders row for sibling COSHOW ids; one invoice for the full amount goes on the first child only"
metadata: 
  node_type: memory
  type: project
  originSessionId: 42c9268b-f618-422f-8203-10ddbba51103
  modified: 2026-09-02T13:02:49.630Z
---

Verified Sep 2026 (prod ELK + diagnostics repo) while checking invoices for COSHOW-2003877/78/79 and COSHOW-2004414–418.

**The behavior:** For a multi-item labtest checkout, OMS creates one child order (COSHOW) per item, but diagnostics-service stores the whole booking as ONE `Orders` row keyed by the *first* child's COSHOW id (siblings exist only as its `ChildOrders`/tests). On payment success, payment-service sends the per-child list via SQS; `CartPaymentConfirmationConsumer` iterates it and calls `OrderService.updatePaymentStatusAndPlaceOrder`, which does `ordersRepository.findById(orderId).orElseThrow(ApiException INVALID_SESSION)` — sibling ids find nothing and blow up. Only the first child gets the invoice (amount = FULL checkout total, desc = all tests) and the OMS update (`paidInvoiceId`, `invoiceUrl`).

**Compounding bug:** `ApiException extends Throwable` (not Exception), and the consumer catches `Exception` first, then `catch (ApiException) { throw new RuntimeException(e); }` — the rethrow breaks the loop, so children after the first failing sibling are never even attempted, and `message.acknowledge()` is skipped.

**How to apply:** When finance reports "invoice not updated" for LABTEST COSHOW orders, first check if the order is a sibling in a multi-item checkout (same-second creation, payment child txns under one OS-PAY parent) — the invoice lives on the first child and covers the full amount (e.g. LBT988896 = ₹257 = 98+29+130). Not missing revenue, just missing linkage in OMS. Separate failure mode: coupon-tracking catch rethrows RuntimeException before `ordersRepository.save`, so diagnostics never persists paidInvoiceId → a ~15-min retry cron regenerates duplicate invoices (COSHOW-2006417 got 3). Related: [[fin1196-dc-invoice-preprod]].
