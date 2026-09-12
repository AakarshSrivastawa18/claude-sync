---
name: oms-invoice-generation
description: "OMS: ALWAYS generate invoices via /order/api/v2/invoice/generate-wellness (WellnessInvoiceService two-step). The auto-CONFIRMED path (NewInvoiceService → /invoices/generate) is broken and must not be relied on."
metadata: 
  node_type: memory
  type: reference
  originSessionId: 9561e692-1b09-4239-a3b8-1966d99149d7
  modified: 2026-09-08T19:16:38.156Z
---

**Canonical invoice API (use this, always, for every product):**
`POST https://orders.qa.onsurity.org/order/api/v2/invoice/generate-wellness`
→ OMS `WellnessInvoiceServiceV2.generateWellnessInvoice(InvoiceRequestDto)` → two-step:
1. `POST /api/v1/billing/generate-wellness-invoice` → returns invoiceId
2. `POST /api/v1/dashboard/billing/generate-wellness-invoice` (with invoiceId) → returns download_link (PDF in `invoices-manual/` bucket)

Body uses **snake_case** field names (validated on OMS side, @JsonProperty):
`product, order_id, name, amount, invoice_amount, ct_amount (=MRP), discount_amount,
charge_excl_gst, phone_number, email_id, address, state, payment_mode, payment_id,
signed, gst, gstBreakup, invoice_date (dd/MM/yyyy), item, txn_type ("paid"), render_type ("native")`.
camelCase (orderId/emailId/txnType) FAILS with "txn_type is required" etc.

invoiceId is product-namespaced: DOCTOR → `TLT…`, HEALTH_CHECK → `LBT…`.
Verified live Sep 8 2026: HC order MOSHOW-1069802 → invoiceId LBT1788930596, real 58KB PDF at
healthsure-uploads-preprod.s3/.../invoices-manual/...LBT1788930596.pdf. DC ref order MOSHOW-1069742
was generated the same way (TLT20260979, TESTREF-invoicefix-002).

**Why NOT the auto path:** on CONFIRMED, `OrderServiceV2.updateOrderStatusV2` (~line 5081) calls
`NewInvoiceService` → `POST /api/v1/invoices/generate` — a DIFFERENT downstream. That fails 400
VALIDATION_ERROR (NewInvoiceRequestDto missing customer.state, payment, amount, renewal, signed,
generationType), swallowed as a WARN so the order still confirms with NO invoice. Also
`NewInvoiceApiResponse.Meta` lacks @JsonIgnoreProperties(ignoreUnknown=true) → can't parse the
400 body → logs "returned null response", hiding the real cause. So invoices only exist when the
wellness endpoint is called manually. Fix (if asked): route auto-flow through WellnessInvoiceService,
or bring NewInvoiceService payload up to contract + add @JsonIgnoreProperties.
