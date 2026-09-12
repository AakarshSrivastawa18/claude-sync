---
name: we-1962-healthians-res0033-vendor-billing-user-id
description: "WE-1962: Healthians createBooking_v3 rejects with RES0033 'Vendor billing user id mapped with other user'; identical payloads succeeded in July, so the change is Healthians-side"
metadata: 
  node_type: memory
  type: project
  originSessionId: 34867dc0-696b-4a09-9ec1-537db20289cc
  modified: 2026-08-28T12:23:26.977Z
---

WE-1962 (Aug 24, 2026, reporter Ananya Prabhu, assignee Aakarsh). Orders COSHOW-1998053 /
COSHOW-1999648 / COSHOW-2000747 plus 10 diagnostics order UUIDs.

**VERIFIED (full req/resp bodies in prod logs):** every one failed at
`POST hbridge.healthians.com/api/onsurity/api/onsurity/createBooking_v3` → HTTP 200 with
`{"status":false,"message":"Vendor billing user id mapped with other user","data":null,"resCode":"RES0033","code":200}`.

- Onset **2026-07-30T20:58Z** — zero RES0033 in old-ELK's full retained window (Mar 20 → Jul 29).
- 9 booking attempts across 6 users through Aug 20. Rate on prod-EKS since Aug 19: 139 RES0001 vs 1 RES0033; none after Aug 20.
- COSHOW-1999648: ONE createBooking covered 2 members (Neeta + Prakash Gawde) yet
  "Sending notifications for status: ORDER_PLACE_FAILED ... (8 child orders)" — one rejection fails all 8 children.
  That is why the ticket lists 8 UUIDs for one COSHOW.
- COSHOW-2000747 (d5519be2) is Sarthak Arya's **retry** of COSHOW-1998053 — identical payload, failed twice on Aug 20. Retry is futile: the id sent is deterministic.

**Two of my own hypotheses were DISPROVEN — do not repeat them:**
1. "Commit d92e348d (Jul 2, fall through to encode(userId)) caused it" — WRONG. Bookings on Jul 1/10/25/29 already sent base64(userId).
2. "Reusing one billing id for a different member causes it" — WRONG. 135 such bookings succeeded in the same window. Decisive counter-case: user 66cca93551f66da072cf179d booked **Shaira Khatoon** (cust 5c4f0b7e…) successfully May 9 + Jul 14, then the **byte-identical** identity payload got RES0033 on Aug 16 (only slot_id / deal_ids / application_number differed).

**Therefore: our request did not change → the trigger is Healthians-side** (validation or data migration). HYPOTHESIS, needs Healthians to confirm: they enforce a 1:1 vendor_billing_user_id ↔ customer binding and some accounts hold a stale/duplicate binding.
Supporting evidence: `getVendorIdDetails{"mobile_number":7975646863}` returned top-level `vendor_user_id:null`
but `family_members_data[0]` = `{"vendor_user_id":"NjI5ZWRiOTBiYWU5ZjZmNjBkNDIxMDIy","name":"Schbel Arya","gender":"F","age":"45"}` —
i.e. base64(629edb90bae9f6f60d421022), the exact id we send, bound to a *different* person than the booked customer (Sarthak Arya, M/37).

**Our-side code facts (verified by reading, repo /Users/aakarsh/LabTest/backend-wellness-diagnostics):**
- `HealthiansProviderService.getVendorId(memberId,userId)` (~line 215): Redis cache keyed by **memberId** but value derived from the **primary user's mobile**; on miss calls getVendorIdDetails; uses only top-level `vendor_user_id`; **ignores `family_members_data[]`**; else falls back to `EncoderDecoderUtil.encode(userId)`.
- **No resCode is ever branched on** — only logged at HealthiansProviderService:132. RES0033 collapses into generic ORDER_PLACE_FAILED.
- Inconsistency: `OrderService.freezeSlots()` line ~515 sends the **raw** userId as vendor_billing_user_id while createBooking sends base64. freezeSlot still returns RES0001.

**Redis vendorId cache (verified Aug 28 '26, prod kendra-prod-2 db0):** key = bare `memberId`
UUID, NO prefix (`RedisCache` adds none; `RedisConfig` key serializer = plain `StringRedisSerializer`),
and **no TTL** (`set(key,value)` 2-arg overload at HealthiansProviderService:218).
`customer_id` in the createBooking payload = base64(memberId), so the key is just that field decoded.
Live example (WE-1952 / COSHOW-1996593): key `b62e9f7d-4991-4eb9-a83b-d6b5211af4dd` →
`{"@class":"...VendorDetails","vendorId":"NjZmMjY5MTY1MWY2NmRhMDcyZmYzNzEz"}` = base64(66f2691651f66da072ff3713) = base64(**userId**).
**DELETING THE KEY DOES NOT FIX RES0033** — the fallback branch never writes to Redis (verified in all 3
local repo copies + git HEAD), so a cached value can only come from the success branch, and on a miss both
paths re-derive the identical string (Healthians echoes the same `vendor_user_id`, or `encode(userId)` is
deterministic). Cache-clearing is a dead end; the lever is Healthians-side unbinding or reading `family_members_data[]`.

**DECISIVE COUNTER-EVIDENCE vs Healthians (live call, Aug 28 '26 12:2x UTC):**
`POST hbridge.healthians.com/api/onsurity/getVendorIdDetails {"mobile_number":7338603359}` →
`{"status":true,"message":"Data available!","data":{"customer_name":"Amulya basappa","age":"34","gender":"F","vendor_user_id":"NjZmMjY5MTY1MWY2NmRhMDcyZmYzNzEz"},"code":200}`.
Healthians' OWN api says that id belongs to **Amulya basappa, F** — the exact customer whose
createBooking_v3 they rejected with RES0033 "mapped with other user" (WE-1952 / COSHOW-1996593).
So the id is correctly bound on their side and our cache is NOT poisoned; their two endpoints
disagree with each other. This is the strongest thing to put in the Healthians email.
(Unlike the Sarthak Arya case, top-level `vendor_user_id` is populated here and there is no `family_members_data`.)
Last RES0033 anywhere on prod-EKS = **2026-08-20T03:50Z** (COSHOW-2000747); none in the 8 days since.

**Getting a live Healthians token without secrets:** prod logs print the full `Authorization: Bearer …`
on every outbound call (`log_type:application`, "Request URL : …hbridge…"), and the `Basic` cred for
`/getAccessToken` too. Grab the newest from kibana-prod and reuse it.

Related: [[project_we1915_healthians_failures]], [[reference_healthian_rescode_mapping]],
[[reference_diagnostics_logs_live_on_eks]] (Aug 18 failure only in old ELK, Aug 20 only on EKS — query BOTH stacks).

**UPDATE Sep 10 '26 (QA, live E2E):** the QA failure mode is now **createBooking_v3 → 401 UNAUTHORIZED** (twice, X-Checksum header present), while getAccessToken/serviceability/getSlots/freezeSlot_v1 all succeed with the same Bearer — so it's not token expiry; checksum or partner-side account auth for createBooking specifically. 401 body not logged (only headers). After two 401-then-refreeze loops the 3rd freeze gets RES0011 → decline path → REJECTED (MOSHOW-1070317). **hc_booking stat: 61 Healthians rows on QA, 0 ever got a vendor_booking_id — a Healthians booking has NEVER succeeded on QA healthcheck.**

