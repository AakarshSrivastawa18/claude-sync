---
name: hc-members-api-validation
description: "HC members API: fasting info + provider/mode restrictedLabTests validation (Sep 2026); ES data locations; local-run JWT trick (parser doesn't verify signatures)"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-11T07:56:54.357Z
---

`GET /api/v1/members?skuId=&providerId=&mode=` (healthcheck-service) — Sep 9 '26, branch `fix/decline-on-partner-book-failure`:
- Response now carries SKU-level `fastingStatus`/`fastingHours` (top level, next to `members`). Source: `global_catalog_packages` doc — **fields not yet populated there** (they exist only in diagnostics' `lab_test_v2`; no join key — 0 vendorSkuId overlap), so null until the catalog pipeline backfills.
- Optional `providerId`+`mode`: if the provider ES doc's `restrictedLabTests` (`global_catalog_hc_providers`, entries `MODE#skuId#vendorCode`) matches mode (ci) + skuId, ALL members return `isApplicable:false` with "…not available with the selected provider for <mode>." — outranks in-cart/age/gender reasons. Fail-open on missing params/provider/lookup errors.

**Why:** validation was user-requested (fasting surfaced as info, not a gate; restricted = disable-all with reason, per design Q&A).

**LIVE-VERIFIED on QA (Sep 11 '26):** the gate WORKS on the deployed service. Seeded config:
ThyroCare provider doc **providerId 6a685142f8dc33ae1f582b30** has
`HOME_COLLECTION#6a9d2799e6e6adacf447b819#TST-CBC-001` + `#PRL` (TSH Ultra-Sensitive sku).
TSH+that providerId+HOME_COLLECTION → all members `isApplicable:false` "…not available with the
selected provider for home collection."; LAB_VISIT and other skus unaffected (mode/sku-specific).
⚠️ ID-SPACE TRAP: package-detail's `availableLabPartners[].partnerId` for ThyroCare is
6a684d5ff8dc33ae1f5829e1 (catalog pricing id, NOT in global_catalog_hc_providers) — passing THAT
id to /members fails open (no restriction). FE must send the ES providerId (from provider-list);
verify which id FE actually passes.

**Enforcement added Sep 11 '26 (uncommitted, branch qa):** restriction now also gates
(1) `/providers/provider-list` — restricted providers flagged `isApplicable:false`+reason via new
`applyRestrictions` (DTO gained isApplicable/disabledMessage), and (2) cart writes — `ValidateCart`
throws **ONS-CART-011** (mapped to 400 via CLIENT_CART_ERROR_CODES) when the request's
providerId+mode+skuId matches. Shared matcher: `util/RestrictedLabTests` (MemberService delegates).
Live-proved locally against QA data (ThyroCare + TSH/Prolactin). Gotcha: any new CART_* ApiError
must be added to GlobalExceptionHandler.CLIENT_CART_ERROR_CODES or it surfaces as 502 (ONS-CART-010
still 502s, pre-existing). Prolactin restriction entry on QA ES is a TEST SEED (added Sep 11) —
remove `HOME_COLLECTION#6a9d278ae6e6adacf447ab27#PRL` from provider doc 6a685142f8dc33ae1f582b30
when testing is done.

**How to apply / test locally:** healthcheck's `JwtTokenParser` decodes the Bearer payload **without signature verification** (gateway verifies upstream) — for a local bootRun any crafted `header.payload.sig` with `{"id":"<userId>"}` authenticates. Local run recipe: qa profile + repo `.env` + `SPRING_DATA_MONGODB_URI=mongodb://localhost:27017/healthcheck_local`. QA ES `192.168.1.119:9200` docs can be temp-stamped via `_update` (remember to `ctx._source.remove(...)` after). Members-API gate does NOT block a direct add-to-cart — cart/create validation is a possible follow-up. Related: [[redcliffe-thyrocare-callback-flow]], [[hc-no-refund-on-cancel]]
