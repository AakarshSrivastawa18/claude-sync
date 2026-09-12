---
name: oms-wallet-staging-timeout-outage
description: "QA order-create outage Sep 9 '26 ~18:00-18:11 UTC: OMS→wallet.staging validate-wallets timed out for ALL products/users; DC surfaced 'Order creation is temporarily unavailable'; self-recovered"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-09T18:15:45.584Z
---

**Incident (Sep 9 2026, ~18:00–18:11 UTC, QA):** every `POST /dc/api/v1/order/create` failed after **exactly ~15s** with HTTP 400
`"Order creation is temporarily unavailable. Please try again."` — affected multiple users (68ee28f4…, 662764a3…, 60900264…), i.e. systemic, not cart-specific.

**Distinguish the two DC error strings** (`consultation/service/OrderService`):
- `"Order creation is temporarily unavailable. Please try again."` → the OMS **call itself** threw / returned null (transport failure). Lines ~698 & ~703.
- `"Order creation failed: <msg>"` → OMS answered with `isSuccess=false` (business rejection, e.g. the wallet-allocation `PLEASE TRY AGAIN LATER`). Different bug — see [[dc-order-create-wallet-allocation-mismatch]].

**Root cause:** OMS's call to `https://wallet.staging.onsurity.org/api/v1/wallets/validate-wallets` hung then timed out:
`ResourceAccessException: I/O error on POST … "…/validate-wallets": Request timed out: null` → OMS logs `Wallet validation API returned null response for userId=…`. In the log window: **7 wallet calls, 1 response** (last success 17:19:16); 16 timeout markers 18:00:58→18:10:00.

**Not an OMS egress problem and not a wallet outage:** OMS's other outbound hosts kept working through the window (payments.qa + employeesure.qa last OK 18:02:10, invoice.qa/cart.qa/dc.qa/zohoapis 17:38), and the wallet endpoints answered **my** direct calls in 0.07–0.48s throughout — with and without OMS's exact headers (`access_key: token dpHau891H5uKt5ACrGKHENIuQLGL2JkD`, Bearer JWT, `platform: backend`). So the break was on the **OMS-container → wallet.staging path** specifically.

**Structural risk this exposes:** wallet is the ONLY `*.staging.onsurity.org` dependency in the QA order flow (everything else is `*.qa`), and `validateAppliedWallets` runs on **every** create — so a QA→staging blip takes down order-create for all products. Worth (a) pointing QA at a QA wallet service, and/or (b) making wallet validation fail-soft / short-timeout when no wallets are applied.

**Self-recovered:** re-ran at 18:15:18 UTC → HTTP 200 in 0.78s, order `MOSHOW-1070126` / `OS-PAY-090926yPJdJetymLV1Gy` created. No code change made.
