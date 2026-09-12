---
name: Dental-E2E-Flow
description: Run the full dental (MyDentalPlan) flow against the local dental-service — cart → order → payment → auto-book at MDP → MDP webhooks (appointment / treatment plan / prescription) → cancellation gates. Use when the user wants an end-to-end dental test, wants to exercise or debug a specific MDP callback, or wants to reproduce a bug anywhere along that chain.
---

# Dental E2E Flow

Runs the dental journey against the **local** dental-service, which is wired to QA
cart/catalog/identity, QA Elasticsearch, **local OMS on 8081** (QA DBs via VPN), local Redis + Mongo,
and **MDP UAT** — so orders land in QA databases and appointments land in MDP's UAT system.

Last full pass **2026-08-14**: cart 1294 → `MOSHOW-1068390` (₹500) → MDP appt **48116** → all
appointment webhooks → treatment plan (claim + `child/add`) → doctor's A2 **48117** → 4 prescription
documents → cancel refused by Gate 3 → `patient_shown` FULFILLED → clinic cancel. See
"Full webhook catalogue" for the per-callback expectations.

## Endpoints
- **dental-service (local):** `http://localhost:8080` — branch `feat/treatment-plan-children` (off `qa`)
- **OMS (local):** `http://localhost:8081` — branch `on-prem-qa`, **JDK 17**
- **Cart (QA):** `https://cart.qa.onsurity.org` · **Payments (QA):** `https://payments.qa.onsurity.org`
- **MDP UAT:** `https://mdp2dev.mydentalplan.in` (appointmentAPI/mdpapi) · `https://api-dev.mydentalpractice.in` (tpaapi)

## Test fixtures
| Var | Value |
|---|---|
| `JWT` | `eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJPbmxpbmUgSldUIEJ1aWxkZXIiLCJpYXQiOjE3NzkzNDAyNjQsImV4cCI6MTgxMDg3NjI2NCwiYXVkIjoid3d3LmV4YW1wbGUuY29tIiwic3ViIjoianJvY2tldEBleGFtcGxlLmNvbSIsImlkIjoiNjY4N2UyODY3NGVjYmIwMDFkNTFhOTQ3In0.yxoRD84D_Z09uO5SpDgNfZGNAPRaP8oQkD3hWP9oDYs` |
| `USER_ID` | `6687e28674ecbb001d51a947` |
| `MEMBER_ID` (Self) | `b4537825-d9e9-4cf7-b3d3-024ce3e26c1c` |
| `MEMBER_ID` (Daughter — seeta) | `011a3f56-003c-46d6-8010-d9e29c4b7ab3` |
| `SKU_ID` (Root Canal Treatment — procedure) | `6a466d6df6aecdda1ecb9d72` (actual 4000 / discounted 3000) |
| `CONSULT_SKU` (Consultation fee) | `6a72e302aa9e53c86cb27ca6` (actual 700 / discounted 500) |
| `PROVIDER_ID` (ES doc — "MDP, Bengaluru") | `6a54e421762a3bf2a77ccb29` |
| `VENDOR_PROVIDER_ID` (MDP clinicid) | `3514` · `VENDOR_DOCTOR_ID` (MDP providerid) `3355` |
| MDP member (mobile `9988770147`) | memberid `58236`, patientid `78086`, membercode `TPATPA00058236` |
| MDP API key | `X-Api-Key: TPA_DEMO~DEMO`, company `TPA_DEMO`, plan `TPA-Dental-Plan` |
| `ADDRESS_ID` (real, verified) | `0b034e8b-b65f-492a-ac79-44a01ecb1bbb` — 4B Emerald Heights, Near Tech Park MG Road, Thiruvananthapuram, Kerala 695544, HOME, lat 8.5241/lng 76.9366 |
| QA MySQL | `read_write_only_user` / `lZdHyuNcb` @ `otpl-db-mysql.otpl.internal:3306`, db `qa_backend_wellness_orders_services` |
| QA ES | `http://192.168.1.119:9200` (`elastic`/`changeme`) |
| MDP test treatment ids | `treatmentid 20053`, `tplanid TRMEDMED000561480297` (accepted by webhooks; **rejected** by `update_authorised_procedure` — other patient's data) |

## Architecture — booking is AUTO-TRIGGERED by OMS after payment

```
Client → dental /orders/create → cart(QA) → OMS(local) → payments(QA)   ⇒ orderId + paymentsTxnId
Client → OMS  /payment/confirm  (simulates the PG webhook)               ⇒ payment SUCCESS
OMS    → dental /orders/confirm (items filtered to the CONSULTATION SKU) ⇒ MDP new_appointment
       → dental posts OMS update/status: master CONFIRMED, child CONFIRMED/CONSULTATION_BOOKED,
         partner_booking_id = appointmentid
MDP    → dental /api/v1/callbacks/mdp   (appointment / treatment / prescription webhooks)
```

- Money model: checkout charges **consultation only** (`totals.payable`); the procedure line carries
  the quote at **₹0 collected**. Procedure money is collected later via OMS
  `payment/initiate-child` on the SAME order.
- Booking success stamps master **CONFIRMED** (not PENDING_CONFIRMATION) — OMS treats CONFIRMED as
  terminal-success, so the invoice generates and the cart clears at booking time.
- Requires OMS env `DENTAL_SERVICE_BASE_URL=http://localhost:8080`. Without it OMS logs
  *"Downstream service API URL is not configured, skipping API call"* and **no booking happens**.
- `/orders/book` still exists as a manual fallback (see "Manual book").

## Prerequisites

1. **VPN active** (QA MySQL/ES/cart/catalog are private).
2. **Local OMS on 8081** — JDK 17 (JDK 25 breaks its Gradle 8.7):
   ```bash
   cd ~/Desktop/backend-wellness-oms && JAVA_HOME=$(/usr/libexec/java_home -v 17) \
     DENTAL_SERVICE_BASE_URL=http://localhost:8080 ./gradlew bootRun > /tmp/oms-e2e.log 2>&1 &
   ```
3. **Local dental on 8080** — needs Redis (idempotency) **and Mongo** (callback dumps):
   ```bash
   cd ~/Desktop/dental-service && ELASTICSEARCH_URIS=http://192.168.1.119:9200 \
     ELASTICSEARCH_USERNAME=elastic ELASTICSEARCH_PASSWORD=changeme AUTH_ENABLED=true \
     ORDER_SERVICE_BASE_URL=http://localhost:8081 \
     SPRING_DATA_MONGODB_URI=mongodb://localhost:27017 MONGODB_DATABASE=dental_local \
     ./gradlew bootRun > /tmp/dental-e2e.log 2>&1 &
   ```
   ⚠️ **Mongo is mandatory** since WE-1932: `MdpCallbackDumpRepository` → `CallbackDumpService` →
   `CallbackController` are unconditional beans, so with no Mongo URI the context **fails to start**
   (`NoSuchBeanDefinitionException`), despite the yml comment claiming an empty URI skips Mongo.
   `brew services start mongodb-community` or point at any reachable Mongo.
4. Readiness check — do NOT trust `/actuator/health` on either service (503 is normal: ES/Redis/Mongo
   indicators are degraded locally while the service works fine). Poll a real endpoint:
   ```bash
   curl -s -o /dev/null -w "%{http_code}" "http://localhost:8081/order/api/v2/details/MOSHOW-1068390?userId=$USER_ID"
   ```
5. One-time QA rows (already present; listed for rebuilds): OMS `oms.config_props` →
   `('dental.payment.saltkey','p2qiwnj7d064p8o%n')` (refresh: `POST /config/api/v2/refresh`);
   payments `client_info` → `DENTAL_QA` with the same salt; payments `access_control` →
   `(client_info_id,'INITIATE_PAYMENT',b'1')` (missing → `OS_PAY_4102 access denied`).

## Step 1 — Eligible members / slots (optional sanity checks)

```bash
curl -sS "http://localhost:8080/api/v1/members?skuId=$SKU_ID" -H "Authorization: Bearer $JWT"
curl -sS -X POST 'http://localhost:8080/api/v1/slots' -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $JWT" -d "{\"partnerId\":\"MDP\",\"clinicId\":\"$VENDOR_PROVIDER_ID\",\"date\":\"<YYYY-MM-DD>\"}"
```
⚠️ MDP lists slots it will refuse at booking ("Clinic is closed") — **16:45 and 17:30 IST are
known-good** for clinic 3514.

## Step 2 — Cart (add, then attach the full address)

```bash
curl -sS -X POST 'http://localhost:8080/api/v1/cart/add-to-cart' -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $JWT" -d "{
    \"mode\":\"IN_CLINIC\",\"providerId\":\"$PROVIDER_ID\",\"partnerId\":\"MDP\",\"phoneNumber\":\"9988770147\",
    \"slotDetails\":{\"slotId\":\"16:45\",\"startTime\":\"<UTC_START>\",\"endTime\":\"<UTC_END>\"},
    \"cartItems\":[{\"skuId\":\"$SKU_ID\",\"memberIds\":[\"$MEMBER_ID\"]}]}"
```
`CONFLICT` (item already in cart) is fine — reuse the cart; get `cartId` from
`GET /api/v1/cart/booking-summary`. Do NOT pass `addressId` (dental forwards a partial `address{id}`
and QA cart 400s).

**Attach the address via cart-service — and send BOTH lines:**

```bash
curl -sS -X PUT 'https://cart.qa.onsurity.org/cart/api/v2/items' -H 'Content-Type: application/json' -d "{
  \"userId\":\"$USER_ID\",\"productId\":\"DENTAL\",\"productType\":\"DENTAL\",\"mode\":\"IN_CLINIC\",
  \"providerId\":\"$PROVIDER_ID\",\"phoneNumber\":\"9988770147\",
  \"slotDetails\":{\"slotId\":\"16:45\",\"startTime\":\"<UTC_START>\",\"endTime\":\"<UTC_END>\"},
  \"address\":{\"id\":\"0b034e8b-b65f-492a-ac79-44a01ecb1bbb\",\"flatNo\":\"4B, Emerald Heights\",\"line1\":\"Near Tech Park, MG Road\",\"city\":\"Thiruvananthapuram\",\"state\":\"Kerala\",\"country\":\"India\",\"pinCode\":\"695544\",\"type\":\"HOME\",\"latitude\":8.5241,\"longitude\":76.9366,\"landmark\":\"Opposite Central Library\"},
  \"userInfo\":{\"userId\":\"$USER_ID\",\"phoneNumber\":\"9988770147\"},
  \"cartItems\":[
    {\"skuId\":\"$SKU_ID\",\"memberId\":\"$MEMBER_ID\",\"actualPrice\":4000.0,\"discountedPrice\":3000.0},
    {\"skuId\":\"$CONSULT_SKU\",\"memberId\":\"$MEMBER_ID\",\"actualPrice\":700.0,\"discountedPrice\":500.0}]}"
```

🔴 **The `PUT /cart/api/v2/items` call REPLACES the item list** — omitting the consultation SKU
silently deletes it (reproduced 2026-08-14, `MOSHOW-1068388`). Consequences: the order is created for
**₹3000 instead of ₹500** (member charged for the procedure) and OMS's consultation-SKU filter finds
nothing, so the **downstream event never fires and no appointment is booked**. Always verify before
creating the order:
```bash
curl -sS "https://cart.qa.onsurity.org/cart/api/v2/summary?userId=$USER_ID&productType=DENTAL"   # expect 2 items
```

## Step 3 — Create order + pay (payment triggers the booking)

```bash
curl -sS -X POST 'http://localhost:8080/api/v1/orders/create' -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $JWT" -d "{\"cartId\":\"<CART_ID>\"}"      # ⇒ data.orderId MOSHOW-…

# paymentsTxnLink is usually null — read the txn from the DB (more reliable than grepping logs):
mysql -h otpl-db-mysql.otpl.internal -u read_write_only_user -plZdHyuNcb qa_backend_wellness_orders_services \
  -N -e "SELECT payment_txn_id FROM orders WHERE master_order_id='<MOSHOW_ID>';"

curl -sS -X POST 'http://localhost:8081/order/api/v2/payment/confirm' -H 'Content-Type: application/json' \
  -d "{\"orderId\":\"<MOSHOW_ID>\",\"paymentsTxnId\":\"<OS_PAY_ID>\",\"paymentStatus\":\"SUCCESS\"}"
sleep 15   # async: Kafka → listener → dental → MDP
```
Expected: `orders.total_amount = 500`, two children (procedure ₹3000 `CREATED`, consultation ₹500),
then after payment `status=CONFIRMED`, `vendor_booking_id=<apptId>`, consultation child
`CONFIRMED / CONSULTATION_BOOKED / partner_booking_id=<apptId>`.

Idempotency: dental create key `dental-create-{userId}-{cartId}`; confirm key `order:confirm:{orderId}`
(Redis, 24h, replays the cached result, in-flight duplicate → 409).

## Step 4 — Full webhook catalogue (`POST /api/v1/callbacks/mdp`, public, no JWT)

All bodies take `"appointmentid": <A1>`. Per MDP doc v1.2 Appendix C.

```bash
CB=http://localhost:8080/api/v1/callbacks/mdp
fire() { curl -sS -X POST $CB -H 'Content-Type: application/json' -d "{\"event\":\"$1\",\"type\":\"$2\",\"appointmentid\":$A1}"; }
```

| event/type | Effect (verified) |
|---|---|
| `appointment/new` | echo of our own booking → logged, no state change |
| `appointment/confirmed` | master CONFIRMED, child CONFIRMED |
| `appointment/cancelled` | selective cancel — consultation + unpaid lines CANCELLED, paid lines omitted/untouched; **no gates run** (a clinic may cancel mid-treatment) |
| `appointment/rescheduled` · `clinic_update` · `rescheduled_clinic_update` · `confirmed_clinic_update` | master + child RESCHEDULED |
| `appointment/patient_shown` | master **FULFILLED**, child SUCCESS / `PATIENT_SHOWN`, `metadata.patientShownAt` |
| `appointment/patient_noshow` | recognised, deliberate no-op (TODO) |
| `treatment/sent_for_auth` | latch `metadata.treatmentPlanReceivedAt` (write-once) **+ plan→children sync** |
| `treatment/new_procedure_added` | same latch + sync (incremental) |
| other `treatment/*` (`authorized`, `procedure_completed`, `procedure_cancelled`, `procedure_pay_self`, `completed`, `cancelled`, `new`) | **not handled** — 200 and ignored (nothing stamps the downstream partner statuses) |
| `prescription/new_prescription_uploaded` | appends the document (see below) |
| `invoice/new_invoice_uploaded` | **not handled** — unknown event, 200 and ignored |
| unknown event/type | logged, **200** so MDP does not retry |
| missing `appointmentid` | `VALIDATION_ERROR` |
| unknown `appointmentid` | `SERVICE_UNAVAILABLE` / 503 (by-partner-booking finds nothing) — MDP will retry |

**Treatment plan → children** (`TreatmentPlanChildSync`), full payload:
```bash
curl -sS -X POST $CB -H 'Content-Type: application/json' -d "{\"event\":\"treatment\",\"type\":\"sent_for_auth\",
  \"appointmentid\":$A1,\"treatmentid\":20053,
  \"t_detail\":{\"tplanid\":\"TRMEDMED000561480297\",\"patientid\":78086,\"status\":\"Started\",
    \"proclist\":[{\"t_proc_id\":36917,\"procedurecode\":\"G3210\",
      \"altshortdescription\":\"Root Canal-Anterior (excluding final restoration)\",
      \"procedurefee\":4320.0,\"ucr\":4800.0,\"inspays\":0.0,\"copay\":4320.0,\"status\":\"Started\",
      \"tooth\":\"64\",\"quadrant\":\"2\"}]},\"procedureid\":36917}"
```
- **claim** — the first unclaimed tentative pick (`CREATED`, no `partner_booking_id`) →
  `AWAITING_APPROVAL / TREATMENT_SENT_FOR_AUTH`, child metadata gains
  `tplanid / treatmentId / treatmentProcedureId / procedureCode / procedureName / quotedFee`
- **add** — a procedure with no pick left → NEW child via OMS `child/add`
  (`base_amount=ucr`, `total_amount=procedurefee`, no `partner_booking_id`)
- **drop** — on `sent_for_auth` ONLY, unclaimed picks → `CANCEL_REQUESTED`
- **idempotent** by `metadata.treatmentProcedureId`: a replay logs
  *"procedure N already tracked … skipping"* and writes nothing

**Prescriptions** (multi-document, `PrescriptionRecorder`):
```bash
curl -sS -X POST $CB -H 'Content-Type: application/json' -d "{\"event\":\"prescription\",
  \"type\":\"new_prescription_uploaded\",\"appointmentid\":$A1,\"treatmentid\":20053,
  \"prescription_url\":\"http://localhost/mdp2/uploads/treatmentImages/rx_1.jpg\"}"
```
MDP sends **one webhook per file**, so each is appended:
- child (matched on `partner_booking_id == appointmentid`, i.e. that member's line):
  `metadata.prescriptions = [{url, treatmentId, uploadedAt}, …]`, deduped by url;
  `report_url` = newest url
- order metadata: `prescriptionStatus=UPLOADED`, `prescriptionCount` (across ALL children),
  `lastPrescriptionAt`
- unmatched appointment → order `metadata.unmatchedPrescriptions` (never dropped)
- replay of a known url → **zero writes** (child `updated_at` unchanged)

## Step 5 — Doctor's follow-up appointment (A2)

```bash
A2=$(curl -sS -X POST 'https://mdp2dev.mydentalplan.in/mdpapi/appointmentAPI' -H 'X-Api-Key: TPA_DEMO~DEMO' \
  -H 'Content-Type: application/json' -d '{"action":"new_appointment","providerid":3355,"clinicid":3514,
  "memberid":"58236","patientid":"78086","cell":"9988770147","appointment_start":"<dd/MM/yyyy> 17:30",
  "duration":30,"notes":"treatment visit","company_code":"TPA_DEMO","plan_code":"TPA-Dental-Plan"}' \
  --max-time 30 | python3 -c "import json,sys; print(json.load(sys.stdin)['appointmentid'])")
```
🔴 **Known gap:** `appointment/new` for A2 returns **503** because the `child/add` row carries no
`partner_booking_id` and nothing links it. Until the linking handler is built, stamp it manually
(this is exactly what that handler must do):
```bash
curl -sS -X POST 'http://localhost:8081/order/api/v2/update/status' -H 'Content-Type: application/json' \
  -d "{\"userId\":\"$USER_ID\",\"orderId\":\"<MOSHOW_ID>\",\"status\":\"CONFIRMED\",
   \"items\":[{\"childOrderId\":\"<A2_CHILD>\",\"status\":\"AWAITING_APPROVAL\",
     \"partnerStatus\":\"TREATMENT_SENT_FOR_AUTH\",\"partnerBookingId\":\"$A2\"}]}"
```

## Step 6 — Reschedule / cancel (member-initiated)

```bash
curl -sS -X POST 'http://localhost:8080/api/v1/orders/reschedule' -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $JWT" -d "{\"orderId\":\"<MOSHOW_ID>\",
    \"slotDetails\":{\"id\":\"17:30\",\"slotStartDateTime\":\"<dd/MM/yyyy> 17:30\",\"slotEndDateTime\":\"<dd/MM/yyyy> 18:00\"}}"

curl -sS -X POST 'http://localhost:8080/api/v1/orders/cancel' -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $JWT" -d "{\"orderId\":\"<MOSHOW_ID>\",\"reason\":\"E2E\"}"
```
Reschedule calls MDP `updateappointment` (same appointment id, `status:"Open"`), sets master/child
RESCHEDULED and merges `metadata.slotDetails`; idempotency key is slot-scoped
(`order:reschedule:{orderId}:{slotStart}`), so a different slot is allowed and a repeat of the same
slot replays from Redis.

**Cancellation gates** (`OrderCancellationValidator`, PRD-backed) — cancel is refused once the
doctor's plan exists:
1. master status whitelist (`CREATED / PENDING_CONFIRMATION / CONFIRMED / RESCHEDULED`)
2. **partner_status blocklist** → `CANCEL_WINDOW_CLOSED: "treatment has started: childOrderId=…, partnerStatus=TREATMENT_SENT_FOR_AUTH"`
3. child status whitelist (`AWAITING_APPROVAL` / `SUCCESS` are excluded)
4. `metadata.treatmentPlanReceivedAt` latch → `"the doctor's treatment plan was received at …"`

⚠️ Gate 2 needs the OMS details response to expose child `partnerStatus`. That field was missing and
was added in `ChildOrderInfoDto` + the `childOrderInfo` builder in `OrderServiceV2` — **verify it is
present in your OMS build**, otherwise Gate 2 silently reads null and only the latch fires:
```bash
curl -sS "http://localhost:8081/order/api/v2/details/<MOSHOW_ID>?userId=$USER_ID&productType=DENTAL" | python3 -m json.tool | grep partnerStatus
```

## Step 7 — Procedure payment (child-level, same order)

```bash
curl -sS -X POST 'http://localhost:8081/order/api/v2/payment/initiate-child' -H 'Content-Type: application/json' \
  -d "{\"orderId\":\"<MOSHOW_ID>\",\"userId\":\"$USER_ID\",\"childOrderIds\":[\"<PROC_CHILD>\"]}"
```
With `payment.initiation.stub.enabled=true` the stub auto-confirms locally; on SUCCESS OMS resolves
the paid children from `metadata.childPayments.{txnId}`, enriches treatmentId/treatmentProcedureId
from child metadata, and dental calls MDP `update_authorised_procedure`.
⚠️ MDP rejects the shared test ids (`treatmentid 20053 / treatmentprocedureid 38191`) with
*"Procedure is already authorized"* — the wire call is correct; it is a data-level limit of UAT, and a
definitive rejection marks the child/master FAILED.

## Step 8 — Verify final state

```bash
mysql -h otpl-db-mysql.otpl.internal -u read_write_only_user -plZdHyuNcb qa_backend_wellness_orders_services -e \
 "SELECT o.master_order_id,o.status,o.payment_status,o.total_amount,o.vendor_booking_id,
         c.child_order_id,c.sku_id,c.total_amount,c.status,c.partner_status,c.partner_booking_id,c.report_url
  FROM orders o JOIN child_orders c ON c.master_order_id=o.id WHERE o.master_order_id='<MOSHOW_ID>' ORDER BY c.id;"

# order metadata latches / prescription roll-up
mysql -h otpl-db-mysql.otpl.internal -u read_write_only_user -plZdHyuNcb qa_backend_wellness_orders_services \
 -N -e "SELECT metadata FROM orders WHERE master_order_id='<MOSHOW_ID>';" | python3 -m json.tool
```

⚠️ When printing child metadata, select columns separately — `CONCAT(...,'\t',...)` in `mysql -N`
emits a literal `\t` and breaks tab-splitting in the parser.

## Step 9 — Cleanup (cancel EVERY appointment the run created, A1 and A2)

```bash
for A in $A1 $A2; do curl -sS -X POST 'https://mdp2dev.mydentalplan.in/my_pms2/mdpapi/appointmentAPI' \
  -H 'X-Api-Key: TPA_DEMO~DEMO' -H 'Content-Type: application/json' \
  -d "{\"action\":\"cancel_appointment\",\"providerid\":3355,\"appointmentid\":$A,\"notes\":\"E2E cleanup\",
   \"company_code\":\"TPA_DEMO\",\"plan_code\":\"TPA-Dental-Plan\"}" --max-time 25; done
```

## Manual book (fallback when the auto-trigger is not wanted)

```bash
curl -sS -X POST 'http://localhost:8080/api/v1/orders/book' -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $JWT" -d "{
    \"userId\":\"$USER_ID\",\"orderId\":\"<MOSHOW_ID>\",\"providerId\":\"$PROVIDER_ID\",
    \"vendorProviderId\":\"$VENDOR_PROVIDER_ID\",\"vendorDoctorId\":\"$VENDOR_DOCTOR_ID\",
    \"partnerId\":\"MDP\",\"phoneNumber\":\"9988770147\",\"countryCode\":\"+91\",\"email\":\"test@onsurity.com\",
    \"items\":[{\"childOrderId\":\"<CONSULT_CHILD>\",\"skuId\":\"$CONSULT_SKU\",\"memberId\":\"$MEMBER_ID\"}],
    \"slotDetails\":{\"id\":\"17:30\",\"slotStartDateTime\":\"<dd/MM/yyyy> 17:30\",\"slotEndDateTime\":\"<dd/MM/yyyy> 18:00\"}}"
```
`vendorProviderId`/`vendorDoctorId` MUST be passed — catalog pricing does not return them (ask 3b);
dental's enrichment merges null-safely so the passed values survive.

## Known issues / pitfalls

1. 🔴 **Cart PUT wipes the consultation SKU** → ₹3000 charged and NO booking. Always send both lines
   and verify the cart summary (Step 2).
2. 🔴 **Mongo required** to start dental (WE-1932 unconditional beans).
3. 🔴 **A2 `appointment/new` → 503** until `partner_booking_id` is linked (Step 5) — MDP retries forever.
4. 🔴 **Shared QA Kafka cross-talk:** a local OMS in the same consumer group consumes OTHER people's
   payment events and makes YOUR local dental book appointments for orders you never created
   (observed 2026-08-12: local OMS booked appt 48113 for `MOSHOW-1068308`). If an appointment appears
   out of nowhere, check `master_order_id` before assuming your run created it.
5. **"Duplicate appointment exists!"** → an earlier attempt landed, OR MDP is dedupe-matching a
   **cancelled** appointment on the same slot (suspected, not confirmed). Recover/verify via
   `tpa_appointments_list` (query `appointment_status:"Confirmed"` AND `""` — the "Open" filter misses
   auto-confirmed ones) before retrying; never blind-retry. Move the slot to sidestep it.
6. **UPSTREAM_TIMEOUT on book usually means the booking LANDED** (MDP takes >3s vs the 3s read
   timeout) — check `tpa_appointments_list`, then sync OMS with `update/status`.
7. **`OMS_PAY_ERC_4008` salt not configured** → `config_props` needs `dental.payment.saltkey`
   (`POST /config/api/v2/refresh`; verify `GET /config/api/v2/prop?key=dental.payment.saltkey`).
8. **`OS_PAY_4102 access denied`** after a valid checksum → missing payments `access_control` row.
   Differential: bad checksum → `4023` unknown client, `4024` known client.
9. **`billing_address_id is required`** → cart has no address (Step 2).
10. **"Clinic is closed"** → MDP got a null clinicid/providerid; pass vendor ids explicitly.
11. **"Member not found or inactive"** → MDP `memberid` must be numeric (`58236`), not `TPATPA…`.
12. **OMS validation errors return `data` as an ARRAY of strings** — don't assume an object.
13. **JDK split:** OMS 17 only, dental 25. Env vars don't reach IntelliJ-launched processes — use CLI
    `bootRun` with inline env.
14. **`/actuator/health` 503 is normal locally** on both services — probe a real endpoint instead.
15. **Callbacks that overwrite partner_status:** `appointment/confirmed` and friends replace
    `CONSULTATION_BOOKED` with the raw type (`CONFIRMED`, `CONFIRMED_CLINIC_UPDATE`), which the §1
    status scheme says should stay `CONSULTATION_BOOKED`. Known, unfixed — don't treat it as a new bug.
16. **`stampMetadata` resets the master to CONFIRMED** — a treatment latch write on a RESCHEDULED
    order silently un-reschedules the headline. Known, unfixed.

## Default behavior when invoked

Run the whole chain in order, chaining captured values (cartId → orderId → paymentsTxnId → childOrderIds
→ A1 → A2), and print a final summary table (cartId, orderId, amount, MDP appointment ids + status, per
child: status / partner_status / partner_booking_id / prescriptions count, order metadata latches).
Before starting: check VPN, both services (real endpoint, not /health), and the cart item count.
Always finish with Step 9 cleanup for every appointment created.

Sub-commands:
- `status <MOSHOW_ID>` → Step 8 only
- `cancel <appointmentid>` → Step 9 only
- `callbacks <MOSHOW_ID>` → resolve its `vendor_booking_id`, then fire the full webhook catalogue
  (Step 4) one by one, printing the DB state after each
- `prescriptions <MOSHOW_ID>` → fire several prescription documents plus a replay, then print the
  per-child lists and the order roll-up
