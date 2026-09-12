---
name: redcliffe-failure-mapping
description: "Redcliffe center-create-booking 400 responses (e.g. slot unavailable) get surfaced as 'RedCliff returned NULL or malformed response' — real reason is in the 400 body; WE-1926 tracks the fix"
metadata: 
  node_type: memory
  type: reference
  originSessionId: ccfde1d9-321a-4feb-923a-4de0c1875620
  modified: 2026-08-24T08:11:00.695Z
---

Redcliffe lab bookings go to `POST https://apiv3.redcliffelabs.com/api/external/v2/center-create-booking/?lite=true`. On failure Redcliffe returns **HTTP 400** with a clean JSON body, e.g. `{"status":"failure","message":"A Slot Not Available, Please try with another slot."}` — but our side reports it as **"RedCliff returned NULL or malformed response"**, losing the actual reason.

Evidence: COSHOW-1989116 (Aug 2026, member Raghavendra J booking for "Pallavi", package CAMP6575, collection_slot 3): 3 identical attempts, all 400 slot-unavailable, surfaced to CS as NULL/malformed. Note: the request payload DID contain customer_phonenumber, contradicting the CS report that phone wasn't captured.

**How to apply:** when CS reports a Redcliffe "NULL or malformed response" failure, pull the actual 400 body from logs before concluding anything — the real reason is usually there (slot unavailable, etc.). [[WE-1926]] (Wellness Jira) tracks consuming actual Redcliffe failure reasons.

**UPDATE (Aug 2026): the 4xx-message-loss part is FIXED and merged** — commit `c767622b` / PR #701
("Fix: capture RedCliffe create-booking failure message on 4xx") changed
`RedCliffProviderService.createOrderAtRedcliff` to `exchangeToMono` and read the body regardless of
status, so Redcliffe's real message is now captured instead of discarded.

Two things that are still true and matter more:
- `createOrderAtRedcliff` (line ~241) calls the shared `WebClient` bean **directly, not via
  `WebClientUtil`** — it is the only method in that class that does. Fixes applied to `WebClientUtil`
  do NOT touch the create-booking call.
- Its `catch (Exception e)` at line ~257 builds `"RedCliff API exception: " + e.getMessage()` and
  returns a non-null response with `status="failure"`. That means a **transport** fault (connection
  reset) is indistinguishable downstream from a genuine **business** rejection ("A Slot Not
  Available"), and `OrderService` marks the order `ORDER_PLACE_FAILED` for both. See
  [[project_we1961_redcliffe_booking_resets]].
