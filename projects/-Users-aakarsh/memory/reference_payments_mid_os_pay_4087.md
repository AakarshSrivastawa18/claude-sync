---
name: reference_payments_mid_os_pay_4087
description: "OS_PAY_4087 \"Mid not found for PG nd client\" = missing client_pg_details row; lookup key shape, QA client_info ids, and the cache-miss log wording that misleads"
metadata: 
  node_type: memory
  type: reference
  originSessionId: ba2eaac8-2187-474b-b6e7-8cc8c193f537
  modified: 2026-08-27T11:36:21.311Z
---

`OS_PAY_4087 "Mid not found for PG nd client"` comes from the **payments** service at
`POST /payments/api/v3/make-payment` — never from OMS/DC/HC. Diagnosed 2026-08-27 on QA.

**Lookup:** `ClientPgDetailsDao` resolves the MID by
`(client_info_id, payment_gateway, client_flow_type, mid_selection_code)`, cache key
`PAYMENTS_CLIENT_PG_DETAILS_<clientInfoId>_<PG>_<FLOW>_<CODE>_<CODE>`. 4087 = no matching
`client_pg_details` row. `initiate-payment` does NOT validate the MID — it mints the txn and
the failure only surfaces later at make-payment.

**Two traps that produced wrong conclusions:**
1. `CachingService` logs `"Returning value: null found in redis for key: …"` on a plain cache
   **MISS**, not a cached null. Do not conclude "stale cache" from it — check redis directly.
2. Absence of a redis cache key proves nothing about the DB; the cache is populated on demand,
   so a client nobody has paid against simply has no key. Only the DB query is evidence.

**`mid_selection_code` is `enum('OTPL','ASIPL')`** — an entity-level code shared by all clients,
NOT client-specific. OMS sending a constant `OTPL` (from `checkout.payment.sub.client.id` via
`CartClientEnum`) is correct by design.

**QA `client_info` ids:** 15=CHECKOUT, 19=EMP_SURE_MANDATES_QA, 25=FITNESS_QA(CHILD),
89=DOCTORS_QA, 90=HEALTHCHECK_QA, 91=VACCINATION_QA, 92=SELECT_QA(CHILD), 94=DENTAL_QA.
All QA PAY_IN clients share `mid=onsurity` on sandbox Juspay.

**Fix pattern:** copy a working row, e.g.
`INSERT INTO client_pg_details (client_info_id, mid, mid_secret_key, payment_gateway,
pg_base_url, additional_info_1, client_flow_type, is_active, mid_selection_code)
SELECT <newId>, mid, … FROM client_pg_details WHERE id = 50;`
No cache clearing needed when the key never existed. Column is `additional_info_1`.

Related: [[project_co2201_payment_notification_rca]], [[reference_offers_zrey_payment]]
