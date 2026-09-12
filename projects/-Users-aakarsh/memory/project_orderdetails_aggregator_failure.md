---
name: orderdetails-aggregator-failure
description: RCA SOLVED — OMS_ORD_ERC_4005 on lab-test orders was a DB column ALTER (onsurity_slot TIMESTAMP→varchar) on Jul 6 2026, no code change involved
metadata: 
  node_type: memory
  type: project
  originSessionId: 6668a317-8756-41c0-aa47-8da1cfe4a21c
---

# Lab-test orderDetails failure — RCA SOLVED (Jul 8 2026)

**Symptom:** `GET /aggregator/api/v2/orderDetails` (admin-panel-v2) returns `OMS_ORD_ERC_4005` when the result contains a LABTEST_PROD order created ≥ Jul 6 2026; CS blocked.

**Root cause (confirmed via DB CREATE_TIME):** On **Jul 6 2026 13:05** (`information_schema.TABLES.CREATE_TIME` for `child_orders`), `child_orders.onsurity_slot` was ALTERed from `TIMESTAMP` → `varchar(255)` (repo `db.sql` still says `timestamp`; prod now varchar). The JPA entity maps it as `String`; for ~3 years diagnostics-service wrote ISO-T strings (`2026-07-08T00:30:00` — output of `convertTimestampWithZToSqlTimestamp`, whose "ToSqlTimestamp" name lies: output pattern is `yyyy-MM-dd'T'HH:mm:ss`, since commit 940a009b Sep 2023) and **MySQL silently normalized them to `yyyy-MM-dd HH:mm:ss`** because the column was a native timestamp. After the ALTER, raw ISO-T persists verbatim → strict space-format parser at `OrderDetailResponse.java:65` throws `DateTimeParseException` ('...could not be parsed at index 10') → diagnostics `GET /diagnostics/api/v1/order/{id}` 500s → OMS wraps as OMS_ORD_ERC_4005 → aggregator `apiException` (no stack trace logged). First exception ever: Jul 7 03:58 UTC.

**Exonerated (proven):** FE apps (ELK `http.requestBody` shows add-slots `time` as `...T...Z`, byte-identical before/after, same app versions); all backend deploys (fleet on identical build since Jul 2, git shows zero slot-write changes since 2023); odd/even routing #669; getVendorId fallback #674; payment state.

**Investigation gold:** ELK `log_type:http_request` docs carry full `http.requestBody` — real request payloads, use this before reconstructing curls. "Slot Timing Details, content=" in OMS/aggregator response logs exposes raw `onsurity_slot` DB values retroactively (lets you diff DB formats across dates without DB access). `provider_slot` is a real `Timestamp` entity field → immune; String-mapped timestamp columns are the trap.

**Fixes:** (1) lenient dual-format parsing in `OrderDetailResponse`, `OrderResponses`, `getSlotTime/getSlotDate` + write-site normalization (`OrderService:218`, `SlotsService:834`) — working tree of `~/LabTest/backend-wellness-diagnostics` branch WE-1781 (user reverted them twice during local testing; re-apply if missing). (2) One-off: `UPDATE child_orders SET onsurity_slot = REPLACE(REPLACE(onsurity_slot,'T',' '),'Z','') WHERE onsurity_slot LIKE '%T%'`. (3) Decide: restore column to TIMESTAMP (match provider_slot) vs keep varchar + normalized writes. (4) Identify who ran the Jul 6 13:05 DDL.

**Side bugs found:** payment cron hammers OMS with PENDING updates every 1–2s for stuck Juspay-NEW orders; healthsure `POST /api/v1/P4/callback` UncaughtError 300–500×/day chronic; diagnostics/consultation APM agents can't reach APM server (no traces); invoice `name` field concatenates literal "null" lastName. See [[elk-console-proxy-endpoint]] for prod ELK querying.
