---
name: dc-doctor-details-wallet-400
description: New-DC doctor-details walletApplicable is ALWAYS false — wallet check-member-eligibility 400s because @JsonIgnore strips userId from the outbound body
metadata: 
  node_type: memory
  type: project
  originSessionId: 189b31e7-18dc-4074-8bf8-f8f22a2e1b89
  modified: 2026-09-10T19:47:38.632Z
---

Found Sep 10 2026 (QA). In doctor-consultation-service, `DoctorService.resolveWalletApplicable`
→ `EligibilityService.checkWalletEligibility` → POST wallet.staging `/api/v1/wallets/check-member-eligibility`
fails 100% of the time with 400 `{"field":[{"field":"userId","message":"User ID is mandatory"}]}`.

**Root cause (verified):** `EligibilityCheckRequest.userId` is `@JsonIgnore` (added to make the
inbound `/api/v1/eligibility/check` spoof-proof — userId injected via `@AuthUserId`), but the SAME
DTO is serialized for the outbound wallet call, so the body has no userId and EligibilityService
sends no auth header either. `RestClientUtil.post` → `executeSilently` swallows the 400 → null →
`walletApplicable=false` silently. QA logs Sep 10: 28 null responses, 0 successes (plus a few
wallet.staging 503s). `/api/v1/eligibility/check` is broken the same way.

Booking-summary is unaffected because it never uses this API: `CartService.getBookingSummary`
→ cart service `GET /cart/api/v2/user/{userId}/product/DOCTOR` (userId in path) → cart's
WalletService → wallet `/api/v1/wallets/eligible-wallets`. Hence "wallet applied in booking
summary but walletApplicable=false in doctor details".

**Fix 1 SHIPPED:** `@JsonIgnore` → `@JsonProperty(access = READ_ONLY)`; Aakarsh committed it
as db4e403 "Wallet Eligibility" (Sep 10 23:53 IST), deployed in image
`on-prem-qa-10-09-26-23-57-28` (23:57 IST). Verified on QA Sep 11: wallet call returns 200,
zero "User ID is mandatory" errors. NOTE: QA stack redeploys change the Portainer service ID
(was 20acyowu4n9wyoci5fxxlscgl, then 5086wzs6i3lczkmyrxisbov3v) — re-list services each time.

**Defect 2 (found Sep 11, VERIFIED by controlled probe, NOT yet fixed):** walletApplicable
still false because `DoctorService.resolveWalletApplicable` sends the catalog **doctorId**
(…6565) as the eligibility item skuId, but wallet benefits are keyed by the **global SKU id**
(…656b — the id cart items use). Live probe against wallet.staging: identical body with only
skuId swapped doctorId→skuId flips canApply false→true (wallet BUY_SEP_7, OPD Self benefit,
balance 1500, expires 2026-09-12). Speciality display-name-vs-code is NOT the discriminator
(tested). `DoctorListingSearchService` line ~237 has the same bug (`item.setSkuId(doctor.
getDoctorId())` — the ES doc and DoctorListItemDTO carry BOTH skuId and doctorId as separate
fields). Test user 68ee28f4d2eac539017257f4 / member 641972f5-4ea8-422d-91da-0650c086ca33;
wallet dies Sep 12.

**Fix 2 applied Sep 11 (uncommitted, on-prem-qa):** DoctorService.resolveWalletApplicable now
takes the path skuId (item, response filter, warn log); DoctorListingSearchService uses
doctor.getSkuId() for items + walletMap lookup. 2 new TDD tests (distinct doctorId/skuId
fixtures + request captors); 3 existing tests updated off the buggy identifier (their fixtures
had doctorId==skuId or skuId==null, which is why they never caught it). Full suite: same 57
pre-existing failures, 0 regressions. Awaiting Aakarsh's commit go-ahead + QA deploy.

**HC service comparison (checked Sep 11, all VERIFIED):** healthcheck-backend-service
`/api/v1/package/{id}` detail does NOT populate `isWalletApplicable` (null in response;
`ProviderService.getHealthCheckById` builder omits it; endpoint has no @AuthUserId so it
can't check eligibility today). The `/packages-list` LISTING is wired correctly (no
@JsonIgnore bug — userId in body; keyed by skuId not doctorId) but dead at runtime: deployed
QA container calls wallet.qa.onsurity.org (56/56 null responses in logs) and wallet.qa 502s
on every path — repo comment says to set WALLET_SERVICE_BASE_URL=wallet.staging, env override
missing on the QA stack. Separately: test user 68ee28f4… has NO HEALTH_CHECK wallet at all
(staging eligible-wallets → empty; BUY_SEP_7 is DOCTOR/OPD only), so HC shows false even via
staging until an HC wallet is issued. HC Portainer service id p5dvpvmk1ffy24cq6qllktfnd.

**Fitness + Vaccination audit (Sep 11, VERIFIED):** fitness-service has FULL wiring (listing
isWalletEnabled + detail, skuId-keyed, wallet.staging on QA) but its
dto/eligibility/EligibilityCheckRequest.userId is @JsonIgnore → SAME 400 "User ID is mandatory"
as DC (fitness QA logs: 94/94 wallet calls failed) — FIXED Sep 11 (uncommitted, branch
feature/catalog-mappings-city-listing): @JsonProperty(access=READ_ONLY) + serialization test,
full suite 0 failures. Vaccination config fix still pending.
vaccination-service (~/vaccination-service, NOT Desktop) has full wiring and no @JsonIgnore bug,
but application-qa.properties wallet.service.eligibility-path=/api/v1/eligibility/check → 404 on
wallet.staging (probe-verified; correct path /api/v1/wallets/check-member-eligibility) → every
call fails soft to false. Config-only fix. User 68ee28f4… has NO FITNESS_SUBSCRIPTION and NO
VACCINATION wallets on staging either (eligible-wallets empty for both product types).

**HC detail wiring applied Sep 11 (uncommitted, branch qa):** `CatalogService.isWalletApplicable`
(single-sku, skuId-keyed, fail-soft false), `ProviderService.getHealthCheckById(packageId,
userId)` overload (1-arg = internal callers, no wallet call, field null), `PackageController`
+@AuthUserId. 7 new tests + 1 updated; full suite same 5 pre-existing failures, 0 regressions.
Still shows false on QA until: (1) WALLET_SERVICE_BASE_URL=wallet.staging env var set on the
healthcheck QA stack (wallet.qa 502s), (2) an HC-applicable wallet is issued to the test user.

Gotchas hit while verifying: NewDC-QA-Logs skill's example service id is stale — real one is
`20acyowu4n9wyoci5fxxlscgl` (doctorconsultation-qa_doctor-consultation-qa); docker service logs
are a multiplexed stream (8-byte frame headers) that split long lines mid-JSON — demux before
grepping or the "— body: ..." tail of error messages is lost. Related: [[oms-wallet-staging-timeout-outage]]
