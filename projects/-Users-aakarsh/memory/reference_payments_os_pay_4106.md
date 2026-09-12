---
name: reference_payments_os_pay_4106
description: "OS_PAY_4106 \"No payment modes are active for the client\" = zero/inactive client_payment_mode_config rows; distinct from 4087 (missing MID)"
metadata: 
  node_type: memory
  type: reference
  originSessionId: df916ec2-40a6-4218-948e-92d46159e1ab
  modified: 2026-08-28T11:58:29.366Z
---

`OS_PAY_4106 "No payment modes are active for the client"` comes from the **payments** service at
`GET /payments/api/v1/payment-option/{onsurityTxnId}`. Diagnosed 2026-08-28 on QA.

**Table:** `qa_payments_services.client_payment_mode_config`, keyed by `client_info_id` with
`payment_mode` (RECOMMENDED / ONE_TIME / AUTO_PAY) x `platform` (WEB / ANDROID / IOS) x
`payment_gateway` + `is_active`. 4106 = no **active** row for that client. Zero rows and
all-rows-inactive produce the same code.

**4106 vs 4087 — different tables, different onboarding steps:**
- `4087` = missing `client_pg_details` row (no MID). Surfaces later, at `make-payment`.
- `4106` = missing `client_payment_mode_config` rows. Surfaces earlier, at `payment-option`.
A client can have a valid MID and still throw 4106 — they are populated independently, and
onboarding a new client frequently does one and forgets the other.

**Triage sequence that isolates it fast (no logs needed):**
1. Call `payment-option` with a **bogus** txn id → expect `4091 "transaction id doesn't exist!"`.
   Getting 4106 instead of 4091 proves the txn exists and the failure is *after* txn lookup.
2. Call the same endpoint with a txn from a **different client** → 200 proves token/gateway/endpoint
   are fine and the fault is client-scoped.
3. `SELECT client_info_id FROM parent_txn_info WHERE payments_txn_id='OS-PAY-…'` → the client.
4. `SELECT client_info_id, COUNT(*), SUM(is_active=1) FROM client_payment_mode_config GROUP BY 1`
   → the offending client is missing from the list entirely.

Note the OS-PAY id lives in `parent_txn_info.payments_txn_id`, NOT in `txn_info` (which has
`client_txn_id` only).

**The DB insert alone does NOT fix it — you must also clear the cache.** Payments caches this
lookup per client+platform at `PAYMENTS_CLIENT_PAYMENT_MODE_<clientInfoId>_<PLATFORM>` with a
**~6 day TTL (519164s)**, and it caches the *empty* result: the key holds the literal
`["java.util.ArrayList",[]]`. Confirmed 2026-08-28 — after inserting all 6 rows for client 94 the
endpoint still returned 4106 until the key was deleted, after which it returned 200 immediately.
`redis-cli -h otpl-db-redis.otpl.internal -p 6379 del PAYMENTS_CLIENT_PAYMENT_MODE_<id>_<PLATFORM>`
(self-healing — repopulates from DB on next read). Only platforms actually requested have keys.

**Nuance vs the 4087 note:** that memory warns `"Returning value: null found in redis"` means a
cache MISS. That still holds for a *null*, but here the cached value is a real empty ArrayList —
a genuine poisoned-cache entry. So for 4106, always `GET` the key and look at its contents; do not
assume "no cached null" means "not a cache problem".

**QA DB access:** `mysql -h otpl-db-mysql.otpl.internal -u read_write_only_user -p'lZdHyuNcb'`
reads every env schema (`qa_/preprod_/stage_/demo_payments_services`). Requires VPN.

Related: [[reference_payments_mid_os_pay_4087]], [[project_dental_service_architecture]]
