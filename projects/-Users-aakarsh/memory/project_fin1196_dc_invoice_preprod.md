---
name: fin-1196-dc-invoice-not-updated-preprod
description: "FIN-1196: preprod DC invoice never gets an invoiceId because zrey /api/v1/juspay-process-payment returns 426 'Please Update your app.' since the Aug 14 2026 zrey deploy; consultation's HttpUtils swallows the 500"
metadata: 
  node_type: memory
  type: project
  originSessionId: 34867dc0-696b-4a09-9ec1-537db20289cc
  modified: 2026-08-24T19:07:06.880Z
---

FIN-1196 (reported Aug 16 2026 by Tirumaleswara Rao, High, assigned to Aakarsh).
"Invoice table in MongoDB not updated after successful DC payment", preprod, payment ref
`OS-PAY-1608267Yrcm7IDsxP6Nr` → order MOSHOW-1787644493 / child COSHOW-1787644495 (DC_PREPROD, ₹2,
user 6a8095f67ffa6a3c3381cd4b). Logs: preprod BareMetal Kibana (`logs-*-preprod`).

**Failure chain (VERIFIED, all from preprod logs Aug 16 11:03):**
1. Payment SUCCESS 11:03:09; Kafka confirmation consumed 11:03:11.212; Practo order placed fine (txn 710858395). Payment/OMS/Practo are NOT the problem.
2. 11:03:12.116 consultation → employeesure `POST /api/v1/billing/generate-wellness-invoice` (the call that mints the invoiceId).
3. 11:03:12.523 employeesure → **zrey** `POST /api/v1/juspay-process-payment` → **426** in 12 ms.
4. employeesure logs `Error calling payment api: {"success":0,"msg":"Please Update your app."}` + `metadata:[426]`, returns **500** `{"success":0,"msg":"Payment link generation failed"}`.
5. Consultation logs the error then **continues**: `Teleconsultation WellnessId ... InvoiceId----null`, still mints paidInvoiceId TLT812152 and the PDF (dashboard endpoint, 200), then calls `checkout/order/wellness/update` with **invoiceId=null** → the Mongo invoice row never gets its id. That IS the reported symptom.

**Why it's swallowed (code @ deployed commit 064f337b, image `backend-wellness-consultation:preprod-baremetal-064f337b-20260729-080359`):**
- `common/.../HttpUtils.performHttpCall` catches every exception from `restTemplate.exchange`, logs it, leaves responseEntity null → `return ResponseEntity.status(500).body(null)`. It never rethrows.
- `InvoiceService.generateInvoiceId` only null-checks `getBody()` and **never checks the status code** → returns null silently.
- Second, separate bug: `updateInvoiceTable` calls `httpUtils.post(url, req, map, String.class)`; the Class-based overload does `objectMapper.readValue("{\"success\":1,...}", String.class)` → IOException → HttpUtils returns 500/null. So a genuine 200 is logged as `Updated the Invoice table - <500 INTERNAL_SERVER_ERROR>`. Misleading in every trace.
- Note `HttpUtils.convertToHttpHeaders` always sets `app_version: 3.0`, `platform: backend` — but employeesure→zrey is a separate hop we don't control from here.

**Onset (VERIFIED):** `/api/v1/billing/generate-wellness-invoice` on preprod: Jul 29 = 7/7 HTTP 200; Aug 15/16/19/20 = 9/9 HTTP 500. zrey `/api/v1/juspay-process-payment`: Jul 29 = 6/6 200 (18–44 ms); Aug 15–20 = 9/9 426 (1–12 ms, i.e. rejected by middleware before handler). No calls Jul 30–Aug 14 in the retained window (employeesure retention starts Jul 16).
zrey image changed `preprod-baremetal-4086f24-20260728-075716` (last doc Aug 14 13:13:40) → `preprod-baremetal-a0dc381-20260814-131121` (first doc Aug 14 13:13:38).

**HYPOTHESIS (unproven — no zrey repo locally):** zrey commit a0dc381 added/tightened an app-version gate that now rejects the server-to-server call from employeesure. To confirm: read zrey's version-check middleware at a0dc381 and see what header it demands, plus what employeesure forwards. Do NOT state this as the RCA until the zrey code is read.

**Blast radius:** hits `backend-wellness-consultation` AND `backend-wellness-diagnostics` equally (6 "Payment link generation failed" each). Preprod only — not checked in prod.

Related: [[reference_offers_zrey_payment]], [[reference_preprod_baremetal_kibana]].
