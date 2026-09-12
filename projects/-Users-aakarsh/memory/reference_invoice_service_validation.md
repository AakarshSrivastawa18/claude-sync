---
name: invoice-service-validation
description: "invoice.qa /api/v1/invoices/generate required fields + the OMS gaps that trip each (payment.mode/providerTxnId, customer.email/address/state, lineItem-sum-must-equal-chargeExclGst)"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 1c7489c8-8480-4781-8f89-eafa311edd34
  modified: 2026-09-09T16:13:00.603Z
---

`POST https://invoice.qa.onsurity.org/api/v1/invoices/generate` returns HTTP 400
`VALIDATION_ERROR` with a per-field `errors[]`. OMS swallows it as a WARN
("continuing with status update without invoice"), so failures are invisible — always read
the OMS log line `responseHttpStatus: 400 ... errors:[...]` rather than guessing.

Rules hit so far (Sep 2026) and their OMS cause:
- `payment.mode`, `payment.providerTxnId` — OMS never persisted paymentMode/pgReferenceId at
  payment-confirm and never mapped providerTxnId. FIXED on `fix/invoice-payment-fields`
  (confirmed live: MOSHOW-1069845 now sends mode=NET_BANKING, providerTxnId=EPG_ORM4JNND9X).
- `customer.email` — from identity profile `userEmail.email`; OMS sends "" when the profile has
  no email (many QA test users, e.g. 68ee28f4d2eac539017257f4). Blocks invoicing entirely.
- `customer.address`, `customer.state` — orders created without an address block (wallet top-ups,
  synthetic/replayed orders).
- `lineItemTotalMatchingChargeExclGst` ("sum of line item amounts must match charge excluding
  gst") — **appeared between Sep 8 15:29 and Sep 9 06:11** (an identical mismatch passed 200 on
  Sep 8, order MOSHOW-1069742: chargeExclGst 1000 vs lineItems 900). OMS builds lineItems from
  `child.totalAmount` (POST-discount) but `chargeExclGst` from `orders.base_amount` (PRE-discount),
  and `discountAmount` from `orders.discount_amount` — which DC create leaves 0 while the real
  discount sits only in `metadata.billSummary.totalDiscount`. So every discounted order now fails.

**WALLET top-ups (verified live Sep 9 '26, MOSHOW-1070084, ₹30000→₹29000, CONFIRMED, no invoice):** replaying the exact payload OMS builds (incl. `paymentId`/`paymentDate`, which OMS DOES send — `payment.paymentId=order.paymentTxnId`, `paymentDate=paymentDateStr`) returns 400 with exactly three errors:
`customer.email` / `customer.state` / `customer.address` — all "required".
Cause: `orders.address` is **NULL** for wallet top-ups (they carry only `billing_address_id`, which OMS never resolves into an address block), so `buildNewInvoiceRequest` leaves customerAddress+customerState null; `orders.email` is NULL and OMS sources email from the identity profile, sending "" when absent. **The lineItem-sum rule did NOT fire** — the deployed `invoiceChargeExclGst` helper now derives chargeExclGst from Σ lineItems (29000), so that earlier gap is FIXED on `on-prem-qa`. Also note `generationType` must be `"PAID"` ("AUTO" → `generationType: invalid value`). Invoice failure is swallowed as a WARN, so the order stays CONFIRMED with invoice_id/invoice_url/paid_invoice_id NULL. Fix direction for wallet: resolve `billing_address_id` → address/state, and fall back to a company/default address + email for wallet top-ups.

Fix direction: make the amount block internally consistent (chargeExclGst − discount + gst ==
invoiceAmount == Σ lineItems) by persisting the real discount to `orders.discount_amount`, or by
sending chargeExclGst as the post-discount sum. Related: [[hc-no-refund-on-cancel]]
