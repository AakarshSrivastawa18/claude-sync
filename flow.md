# Execution Flow Log

## 2026-09-12 — restrictedLabTests → pairwise combination gates (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `qa`, uncommitted)
- **Trigger:** `PUT/POST /cart/*`, `GET /providers/provider-list`, `GET /members`

### Call chain (per gate, only changed steps)
1. Cart: `ValidateCart.validate` → `validateRestrictedCombinations(request, existingCart, provider)` ← 🔧 REWORKED — skus = request+existing cart; `ProviderService.getVendorSkuIdMap(skus, providerId, mode)`; `RestrictedLabTests.firstConflict` → throw ONS-CART-011 "«A» cannot be booked together with «B» for «mode»." (per-item blanket check ❌ REMOVED)
2. Listing: `applyRestrictions` ← 🔧 REWORKED — pair check per card using its own skuPricings (skuId→vendorSkuId from applyPricing); flags only a conflicting CART pair
3. Members: `MemberService.resolveRestrictedMessage(userId, …)` ← 🔧 REWORKED — disables members only when the CART already holds a conflicting companion (cartService summary + getVendorSkuIdMap); +ProviderService dep
4. Shared: `util/RestrictedLabTests` ← 🔧 REWORKED to conflictVendorCodes/firstConflict/conflictMessage (MODE#skuId#vendorCode = un-combinable pair, sku alone bookable)

### Notes
- Full suite = same 5 pre-existing failures. My Prolactin ES seed removed; original TSH entries (TST-CBC-001, PRL) are correct config under pair semantics. +1 pricing-API call on cart writes with ≥2 skus and a provider.

## 2026-09-11 — Instant DC Order Detail flags (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `fix/http-connection-pooling`, uncommitted)
- **Trigger:** HTTP `GET` order-details v3 (master orderId, e.g. MOSHOW-1070541) → `getOrderDetailsV3` → product DOCTOR; also `POST` chief-complaint update

### Call chain (in execution order)
1. `OrderServiceV3.getOrderDetailsV3(orderId)` → `loadOrder` → `OrdersEntityV2Repository.findAllByMasterOrderId` (DB, unchanged)
2. `ProductCategory.DOCTOR` → `OrderServiceV3.getDoctorOrderDetails(order)` — parses `orders.metadata` (carries `is_instant`, stamped at create from DC's top-level `isInstant`)
   2a. doctor snapshot / `GlobalSkuService.fetchDoctorProfile` (ES) + `ProfileService.getProfile` (identity HTTP, async) (unchanged)
   2b. `.reschedulable(...)`     ← 🔧 MODIFIED — now `!isInstant(orderMetadata) && resolveReschedulable(status, children)`; instant orders never offer reschedule
   2c. `.isChiefComplaintAllowed(isChiefComplaintAllowed(order))`     ← 🔧 MODIFIED — gate short-circuits to true when `isInstant(parseJson(order.getMetadata()))`, before the `doctor.chiefComplaint.partners` whitelist → `PartnerCatalogService.getPartner` (catalog HTTP) is skipped for instant
3. Write path sharing the same gate: `OrderServiceV3.updateChiefComplaint(orderId, complaint)` → gate (🔧 same change) → merge into `metadata.consultationDetails.chiefComplaint` → `ordersEntityV2Repository.save` — instant submits now accepted (previously OMS_REQ_001 rejection)

### Boundaries crossed
- One FEWER external call for instant orders (partner-catalog lookup skipped). No new calls, no schema change.

### Notes
- TDD: 3 tests RED (reschedulable true / chiefComplaint false / update rejected OMS_REQ_001) → GREEN, OrderServiceV3Test 170/170. Pre-existing blocker: committed `PaymentStatusNotificationControllerTest` references a controller class that never existed in git — breaks `compileTestJava` on every branch; sidelined during the run and restored. Follow-up flagged: reschedule/cancel endpoints have no server-side instant guard (flag-only enforcement).

## 2026-09-11 — Fitness member contact flow: cart → child metadata → downstream confirm → Fitpass (fitness-service + backend-wellness-oms)
- **Project:** fitness-service + backend-wellness-oms (both uncommitted)
- **Trigger:** HTTP `POST /api/v1/order/create` (fitness), then Kafka `payment_to_oms_status` SUCCESS (OMS)

### Call chain — order create (fitness)
1. `FitnessOrderController` → `FitnessOrderService.createOrder` → `doCreateOrder` → `cartClient.getCartDetails` (HTTP cartV2) (unchanged)
2. `buildOmsRequest` → `toOmsItem(item, request, productType, cart)`     ← 🔧 MODIFIED (cart passed through)
3. `toItemMetaData(item, request, cart)`     ← 🔧 MODIFIED — memberDetails{name,age,email,mobile}: request-first, else cart item metaData `memberName`/`memberAge`, else cart-level `email`/`phoneNumber`; stamped alongside existing additionalData
4. `omsClient.createOrder` (HTTP POST /order/api/v2/create) → OMS persists item metaData verbatim into `child_orders.metadata` (merge-safe: mergeChildMetadata) (unchanged)

### Call chain — payment success (OMS)
1. Kafka consumer → `PaymentConfirmationMessageListener.handlePaymentConfirmation` → `processPaymentConfirmation` → `updateOrderPaymentStatus` (DB) (unchanged)
2. `triggerDownstreamServiceEvent`: mobile = order.phoneNumber → child metadata `mobile` → child `memberDetails.mobile`     ← 🔧 MODIFIED (last fallback new)
3. email = order metadata `doctorEmail` → child `memberDetails.email` → `orders.email`     ← ➕ NEW chain (was doctorEmail only); memberName = `memberDetails.name` via `extractMemberDetailField`     ← 🔧 REFACTORED (shared helper)
4. `httpUtils.post(fitness-booking-api /api/v1/order/confirm, DownstreamServiceEvent)` → fitness `FitnessMembershipService.confirm(event)` → `FitpassAdapter.buildActivationRequest` (user_name=memberName, email_address=email, mobile_number=phoneNumber) → `POST api.fitpass.dev/thirdparty/onsurity/activate-membership` (unchanged)

### Boundaries crossed
- No new external calls. Cart data (already fetched at create) and child metadata (already loaded at confirm) are the only sources.

### Notes
- TDD both repos: fitness 3 new tests RED→GREEN (722/722 total); OMS 3 new tests RED→GREEN (listener 74/74) via local init-script exclusion of the upstream-broken PaymentStatusNotificationControllerTest. ⚠️ Real QA carts currently carry `"memberName": null` — FE must fill it at add-to-cart for Fitpass user_name to be non-null end-to-end.

## 2026-09-11 — Partner booking limits at provider listing + cart attach (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `qa`, uncommitted)
- **Trigger:** HTTP `GET /hc/api/v1/providers/provider-list` and `POST /add-to-cart` / `PUT /cart/update`

### Call chain — provider listing
1. `ProviderController.listProviders` — now stamps `@AuthUserId` onto the filter request     ← 🔧 MODIFIED
2. `ProviderListingSearchService.filterProviders` → ES → toResponseDTO → applyPricing → applyRestrictions (unchanged)
3. `applyBookingLimits(content, docs, req)`     ← ➕ NEW — per card (skipped if already restricted): `BookingLimitService.isHealthianActiveLocked(userId, doc.partnerId)` → on true sets `isApplicable=false` + OS-LT-ERC-410 display text
4. `BookingLimitService.isHealthianActiveLocked`     ← ➕ NEW probe — registry type check (local, short-circuits non-Healthians) → OMS listing (paid order ids) → hc_booking EXISTS(active future); fail-open false

### Call chain — cart write
1. `CartController` → `CartService` → `ValidateCart.validate` (existing wiring; selectedProvider already resolved for the restricted-test gate)
2. after item loop: `enforceBookingLimits(request, selectedProvider)`     ← ➕ NEW — partnerId = request.partnerId else providerDoc.partnerId; slotStart = tolerant parse of request.slotDetails.startTime (null → Redcliffe defers to order-create)
3. `BookingLimitService.enforceLimit(userId, partnerId, slotStart)` (existing engine) → throws OS-LT-ERC-409/410 → `AbstractBadRequestException` → HTTP 400 (existing handler)

### Boundaries crossed
- +1 OMS listing GET per cart write carrying a providerId, and per listing render with a Healthians card; both fail open.

### Notes
- Redcliffe intentionally NOT flagged on the listing (its cap is per chosen-slot IST day — unknown there). Order-create/reschedule gates unchanged and still final. Tests: 7 new RED→GREEN; full suite = same 5 pre-existing failures.

## 2026-09-11 — LetsDoc callback relay for unknown orders (backend-wellness-consultation)
- **Project:** backend-wellness-consultation (branch `DC-revamp`, uncommitted)
- **Trigger:** LetsDoc webhooks `POST /api/v2/callback/letsdoc/status-update` and `POST /api/v2/callback/letsdoc/prescription` (old consultation service — LetsDoc's single webhook target; booking requests carry no per-order callback URL)

### Call chain (in execution order)
1. `CallbackV2Controller.handleLetsDocStatusUpdate` / `handleLetsDocPrescription` — logs, delegates, wraps exceptions (unchanged)
2. `CallbackV2Service.processLetsDocStatusUpdate` / `processLetsDocPrescription` → `OrdersRepository.findByOrderId(orderId)` (DB, unchanged)
3. Order found → existing local path: `saveLetsdocCallbackRecord` → terminal-status guard → ASSIGNED/success handling + notifications (unchanged)
4. Order NOT found → `CallbackV2Service.forwardLetsDocCallbackToNewDc(orderId, request, path)`     ← ➕ NEW shared by both endpoints (was: throw `INVALID_ORDER`)
   4a. no `newdc-base-url` configured → throw `INVALID_ORDER` (legacy behaviour preserved)
   4b. `HttpUtils.post(newdc-base-url + newdc-letsdoc-status-update-path | newdc-letsdoc-prescription-path, request)` → external HTTP to new doctor-consultation-service `CallbackController` (`/api/v1/callback/letsdoc/status-update` | `/api/v1/callback/letsdoc/prescription` — v1 there, unlike practo/oncare v2)
   4c. non-2xx / exception → throw `INVALID_REQUEST` so controller returns failure and LetsDoc retries

### Boundaries crossed
- +1 HTTP POST to the new DC service, only for callbacks whose order isn't in the local DB. No local DB writes for foreign orders.

### Notes
- TDD: 6 new tests (forward success / unconfigured → throw / forward 500 → throw, per endpoint). RED verified (forward tests died with `INVALID_ORDER`, rest hit UnnecessaryStubbing) → GREEN: CallbackV2ServiceTest 84/84. Full suite: same 40 pre-existing failures (CallbackServiceTest 2, ConsultationOrderServiceTest 38) previously verified identical on clean HEAD — 0 regressions. Old vs new LetsDoc DTOs diffed: identical fields, nothing dropped on the forward hop.

## 2026-09-11 — Restricted-lab-test gates: provider listing + cart write (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `qa`, uncommitted)
- **Trigger:** HTTP `GET /hc/api/v1/providers/provider-list` and `POST /add-to-cart` / `PUT /cart/update`

### Call chain — provider listing (in execution order)
1. `ProviderController.listProviders` → package codes resolved from the user's cart (unchanged)
2. `ProviderListingSearchService.filterProviders` → ES search → `toResponseDTO` per doc (unchanged)
3. `applyPricing(content, req)` (unchanged)
4. `applyRestrictions(content, docs, req)`     ← ➕ NEW — per provider doc, `RestrictedLabTests.isRestricted(doc, mode, sku)` over the cart skus; on match sets `isApplicable=false` + reason (package names via `ProviderService.getPackageNamesBySkuIds`, lazy, fail-open)

### Call chain — cart write (in execution order)
1. `CartController.addToCart`/`updateCart` → `CartService` → `validateCart.validate(...)` (unchanged wiring)
2. `ValidateCart.resolveSelectedProvider(request)`     ← ➕ NEW — ES `ProviderRepository.findFirstByProviderId` once, only when request has providerId+mode; fail-open null
3. Per item: `validateRestrictedTest(item, provider, mode, itemDetail)`     ← ➕ NEW — throws `CartApiException(ONS-CART-011)` with "«test» is not available with the selected provider for «mode»." (before the fasting check; restriction outranks)
4. `GlobalExceptionHandler` maps ONS-CART-011 → HTTP 400     ← 🔧 MODIFIED (added to CLIENT_CART_ERROR_CODES)

Shared: `util/RestrictedLabTests` (➕ NEW static matcher) also now backs `MemberService.resolveRestrictedMessage` (🔧 MODIFIED to delegate — behavior unchanged).

### Boundaries crossed
- Listing: no new external calls except one lazy package-name lookup when a restriction actually matches. Cart: +1 ES provider lookup per validated write that carries a providerId.

### Notes
- TDD: 5 new tests RED→GREEN (throw + message, mode-specificity, no-provider skip, lookup fail-open, listing flag). Live-proved on local bootRun against QA data: ThyroCare flagged for TSH+Prolactin; PUT /cart/update → 400 ONS-CART-011. Full suite: same 5 pre-existing failures. NOTE: Prolactin's restriction entry on QA ES is my test seed — remove after testing.

## 2026-09-11 — Wallet-covered dental order create (dental-service)
- **Project:** dental-service (uncommitted)
- **Trigger:** HTTP `POST /dental/api/v1/orders/create` `{cartId, billingAddressId}` (also `GET booking-summary` for the bill block)

### Call chain (in execution order)
1. `OrderController` → `OrderCreationServiceImpl.createOrderFromCart(cartId, userId)` (unchanged)
2. `CartClient.getCartForOrder` → cart service HTTP (items + billSummary + eligibleWallets raw maps) (unchanged)
3. `OrderCreationServiceImpl.buildOmsRequest`     ← 🔧 MODIFIED — consultation path now derives totals AND forwarded wallets from one scope
   3a. `consultationLines(cart)`     ← ➕ NEW (extracted; empty → legacy fallback: cart-wide bill + verbatim wallets)
   3b. `scopeWallets` → `ConsultationWalletScope.of(rawWallets, consultSkuId, consultationPayable)`     ← ➕ NEW — keeps only consultation `applicableItems`, caps at consultation payable, recomputes `appliedAmount`, drops procedure-only wallets
   3c. `consultationTotals(cart, lines, scope)`     ← 🔧 MODIFIED (was `toConsultationOnlyTotals`) — `walletSavings` = scoped share (null if 0), `payable` = discounted − share (0 when fully covered)
4. `OrderClient.create` → OMS `POST /order/api/v2/create` (external HTTP) — now receives a self-consistent story:
   4a. OMS `hasWalletOffset` true → `validateAppliedWallets` → wallet service validate (netBeforeWallet 500 = deduction 500 + payable 0 ✓)
   4b. OMS `saveOrderPaymentDetails`: consultation leg nets 0, procedure leg has no wallet share but `orderPayable`=0 → no PG row; payments initiate SKIPPED (`payable == 0` bypass) — previously died here with OS_PAY_4072 on empty `childPaymentDetailDTOS`
   4c. OMS `triggerWalletOnHold` → wallet holds the consultation share only (₹500, not ₹3000)
   4d. OMS post-commit async self-confirm (zero-payable path) → downstream /confirm → MDP booking
5. Parallel read path: `CartServiceImpl.getBookingSummary` → `consultationOnlyBill`     ← 🔧 MODIFIED — same scoper; bill shows walletDeduction=share, subWallet=0, finalPayable=netted (review == charge)

### Boundaries crossed
- No new external calls from dental. OMS-side effect: wallet validate + hold now fire for wallet-carrying dental orders (walletSavings was previously always null on this path), and the payments call disappears for fully covered consultations.

### Notes
- TDD: 4 tests RED (wallet forwarded verbatim / walletSavings null / summary showed cart-wide 3700) → GREEN; full suite green. OMS-side defensive fix (empty children with payable>0 → explicit error or order-level leg) deliberately NOT done here — separate OMS change.

## 2026-09-11 — Practo callback relay for unknown orders (backend-wellness-consultation)
- **Project:** backend-wellness-consultation (branch `DC-revamp`, uncommitted)
- **Trigger:** Practo webhook `POST /api/v2/callback/practo` (old consultation service — single webhook URL for both old and new DC orders)

### Call chain (in execution order)
1. `CallbackV2Controller.handlePractoCallback` — logs, delegates, wraps exceptions into failure response (unchanged)
2. `CallbackV2Service.processPractoCallback` → `OrdersRepository.findByTransactionId(partnerTransactionId)` (DB, unchanged)
3. Order found → existing local path: `saveCallbackRecord` → prescription S3 upload if COMPLETED/PRESCRIPTION_SHARED → `handleOrderUpdatesAndNotifications` (unchanged)
4. Order NOT found → `CallbackV2Service.forwardPractoCallbackToNewDc(request)`     ← ➕ NEW (was: throw `INVALID_ORDER`)
   4a. no `newdc-base-url` configured → throw `INVALID_ORDER` (legacy behaviour preserved)
   4b. `HttpUtils.post(newdc-base-url + newdc-practo-callback-path, request)` → external HTTP to new doctor-consultation-service `CallbackController.practoCallback` (`/api/v2/callback/practo`) → `PractoCallbackHandler.process`
   4c. non-2xx / exception → throw `INVALID_REQUEST` so controller returns failure and Practo retries

### Boundaries crossed
- +1 HTTP POST to the new DC service, only for callbacks whose order isn't in the local DB. No local DB writes for foreign orders.

### Notes
- TDD: 3 new tests mirroring the Oncare relay trio (forward success / unconfigured → throw / forward 500 → throw). RED verified (forward test died with `INVALID_ORDER`, others hit UnnecessaryStubbing since no relay path existed) → GREEN: CallbackV2ServiceTest 78/78. Exact mirror of Oncare relay commit 5a51c2e0.

## 2026-09-11 — Fitness wallet eligibility userId in outbound body (fitness-service)
- **Project:** fitness-service (branch `feature/catalog-mappings-city-listing`, uncommitted)
- **Trigger:** HTTP `GET /api/v1/fitness` (listing) and `GET /api/v1/fitness/{skuId}` (detail) — both resolve per-SKU `isWalletEnabled`

### Call chain (in execution order)
1. `FitnessProductController` → `FitnessProductService.resolveWalletFlags` (unchanged — already skuId-keyed, SELF member from profile)
2. `EligibilityService.walletEnabledBySku` → `RestClientUtil.post` with `ServiceCallHeaders.withUserToken()` (unchanged)
3. Jackson serialization of `EligibilityCheckRequest`     ← 🔧 MODIFIED — userId was `@JsonIgnore` (dropped → wallet 400 "User ID is mandatory", 94/94 QA failures); now `@JsonProperty(access = READ_ONLY)`
4. → wallet `POST /api/v1/wallets/check-member-eligibility` (external HTTP; QA config already targets wallet.staging)
5. Response → walletMap by skuId → `isWalletEnabled` per plan/detail (unchanged)

### Boundaries crossed
- No new calls; the existing wallet POST now carries the mandatory userId body field.

### Notes
- TDD: serialization test RED (body lacked userId) → GREEN; spoof-proof deserialization test guards the inbound direction. Full suite 0 failures (baseline was also 0). Expect honest false on QA post-deploy: user 68ee28f4… has no FITNESS_SUBSCRIPTION wallet on staging (eligible-wallets empty).

## 2026-09-11 — HC package-detail wallet applicability (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `qa`, uncommitted)
- **Trigger:** HTTP `GET /hc/api/v1/package/{packageId}`

### Call chain (in execution order)
1. `PackageController.getPackageById(packageId, @AuthUserId userId)`     ← 🔧 MODIFIED (userId param added, passed through)
2. `ProviderService.getHealthCheckById(packageId, userId)`     ← ➕ NEW overload (1-arg keeps old behaviour for ValidateCart/CartService: no wallet call, field null)
3. `CatalogService.getHealthCheckById(packageId)` → catalog HTTP (unchanged)
4. `enrichPartnerPricing(...)` → pricing/ES (unchanged)
5. `CatalogService.isWalletApplicable(packageId, pricingServiceMode, priceStartFrom, userId)`     ← ➕ NEW
   5a. `buildMembersFromProfile(userId)` → `ProfileService.getProfile` (identity HTTP, existing helper)
   5b. `EligibilityService.checkWalletEligibility` → wallet `POST /api/v1/wallets/check-member-eligibility` (external HTTP; item keyed by global SKU id = path packageId)
6. Response DTO builder `.isWalletApplicable(walletApplicable)`     ← 🔧 MODIFIED (was never set → null)

### Boundaries crossed
- +1 profile fetch and +1 wallet POST per authenticated package-detail request (skipped entirely when userId is absent).

### Notes
- Guards fail soft to false (parity with the listing's applyWalletEligibility). Tests: 4 new CatalogServiceTest + 3 new ProviderServiceTest (RED via compile-fail on new API → GREEN), PackageControllerTest updated; full suite = same 5 pre-existing failures, 0 regressions. QA blocker: deployed stack calls wallet.qa (502) — needs WALLET_SERVICE_BASE_URL=wallet.staging env var; test user also has no HEALTH_CHECK wallet yet.

## 2026-09-11 — Wallet eligibility keyed by SKU id (doctor-consultation-service)
- **Project:** doctor-consultation-service (branch `on-prem-qa`, uncommitted)
- **Trigger:** HTTP `GET /api/v1/doctors/{skuId}/provider/{providerId}` and `GET /api/v1/doctors/filter`

### Call chain (in execution order)
1. `DoctorController.getDoctorProfile` → `DoctorService.getDoctorProfile` (unchanged)
2. `DoctorService.resolveWalletApplicable(catalogDTO, mode, userId, isOnline, skuId)`     ← 🔧 MODIFIED — now receives the path skuId; eligibility item skuId, response filter, and warn log all use it (was catalog doctorId)
3. `EligibilityService.checkWalletEligibility` → wallet `POST /api/v1/wallets/check-member-eligibility` (external HTTP, unchanged)
4. Response items matched by skuId → `walletApplicable` in the profile response     ← 🔧 MODIFIED (filter key)

Listing variant:
1. `DoctorController.filterDoctors` → `DoctorListingSearchService.filterDoctors` → ES search (unchanged)
2. Per-card eligibility items built with `doctor.getSkuId()`     ← 🔧 MODIFIED (was getDoctorId)
3. Same wallet call as above (one request, N items)
4. `walletMap` lookup by `doctor.getSkuId()` → per-card `walletApplicable`     ← 🔧 MODIFIED

### Boundaries crossed
- No new calls; the existing wallet HTTP request now carries the identifier the wallet's benefit config is keyed by.

### Notes
- Verified premise live: wallet.staging returns canApply=true/BUY_SEP_7 for the SKU ids where the doctorId variant returns "No eligible wallets available". Tests: 2 new RED→GREEN (distinct doctorId/skuId fixtures + request captor); 3 existing tests updated off the buggy identifier; full suite = same 57 pre-existing failures, 0 regressions. Needs commit + QA deploy; then `getDoctorProfile - walletApplicable` should log true for wallet-holding users (test wallet BUY_SEP_7 expires 2026-09-12 ~17:15 IST).

## 2026-09-10 — Wallet eligibility userId in outbound body (doctor-consultation-service)
- **Project:** doctor-consultation-service (branch `on-prem-qa`, uncommitted)
- **Trigger:** HTTP `GET /api/v1/doctors/{skuId}/provider/{providerId}` (also `GET /api/v1/doctors/filter`, `POST /api/v1/eligibility/check`)

### Call chain (in execution order)
1. `DoctorController.getDoctorProfile` → `DoctorService.getDoctorProfile` (unchanged)
2. `DoctorService.resolveWalletApplicable` — builds `EligibilityCheckRequest` (skuId=catalog doctorId, speciality, mode, fee, SELF member from `ProfileService.getProfile`) (unchanged)
3. `EligibilityService.checkWalletEligibility` → `RestClientUtil.post` (unchanged code)
4. Jackson serialization of `EligibilityCheckRequest`     ← 🔧 MODIFIED — `userId` was `@JsonIgnore` (dropped from body → wallet 400 "User ID is mandatory"); now `@JsonProperty(access = READ_ONLY)` so the body carries userId
5. → wallet service `POST https://wallet.{env}/api/v1/wallets/check-member-eligibility` (external HTTP)
6. Response → `resolveWalletApplicable` maps `members[].canApply` → `walletApplicable` in profile response (unchanged)

Parallel consumers of steps 3–5 (same fix applies): `DoctorListingSearchService` (per-card walletApplicable on listing) and `EligibilityController./eligibility/check` (inbound deserialization still ignores client-sent userId; `@AuthUserId` injects it).

### Boundaries crossed
- No new calls; the existing wallet HTTP call now carries the mandatory body field instead of failing 400.

### Notes
- Booking-summary is a different path entirely (cart service → `/wallets/eligible-wallets`) and was never affected. Tests: new serialization test RED→GREEN; full suite diffed with/without change — 57 pre-existing failures identical, 0 regressions. Behavior on QA verifiable post-deploy by `getDoctorProfile - walletApplicable` log lines flipping to true where wallets exist.

## 2026-09-10 — Cart redundant-test validation (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `feature/cart-redundant-test-validation`)
- **Trigger:** HTTP `POST /hc/api/v1/cart/add-to-cart` / `PUT /hc/api/v1/cart/update`

### Call chain (in execution order)
1. `CartController` → `CartService.addToCart` / `updateCart` (unchanged)
2. `validateCart.validate(request, cartSummary, healthCheck)`     ← 🔧 MODIFIED (appends step 3)
3. `ValidateCart.validateNoRedundantTests(request, existingCart)`     ← ➕ NEW
   3a. build member → {skuIds} from request items + existing-cart items (member-scoped)
   3b. per distinct sku: `ProviderService.getIncludedTestNames(skuId)`     ← ➕ NEW → `CatalogService.getHealthCheckById` (catalog HTTP), names lowercased; memoised per request; empty set on failure (fail-open)
   3c. subset check per member: sku A's names ⊆ sku B's names → throw `ONS-CART-010 CART_TEST_ALREADY_INCLUDED`
4. `addCartItems`/`updateCartItems` → cart service (unchanged)

### Boundaries crossed
- Up to (distinct skus per member) catalog GETs per validated request, memoised. No new services.

### Notes
- Blocks Onsurity Gold + standalone CBC for the same member (live gap, cart 3043 accepted it). Different members allowed; overlapping-but-not-subset packages allowed; catalog gaps fail open. ValidateCartTest 14/14; suite 852 = same 5 baseline. Uncommitted. NOTE: validate() still only fasting/ownership-checks item[0] (the `break` was restored by the user); the new check iterates independently.


## 2026-09-10 — Cart add/update validation: every item checked (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/cart-validate-all-items`)
- **Trigger:** HTTP `POST /hc/api/v1/cart/add-to-cart` and `PUT /hc/api/v1/cart/update`

### Call chain (in execution order)
1. `CartController` → `CartService.addToCart` / `CartService.updateCart`
2. `validateCart.validateServiceModes(request)` (unchanged)
3. `providerService.getHealthCheckById(cartItems[0].skuId)` → catalog detail for item[0] only (unchanged upstream)
4. `getCartSummary(userId)` → cart service `/cart/api/v2/user/{userId}/product/HEALTH_CHECK`
5. `validateCart.validate(request, cartSummary, healthCheck)`     ← 🔧 MODIFIED
   5a. `resolveCartFastingAnchor(existingCart)` → catalog detail of first existing-cart sku (unchanged)
   5b. loop over ALL request items (was: `break` after item[0]) — ownership check per member, then fasting per item
   5c. `resolveItemDetail(skuId, memo)` for items 1..n → `providerService.getHealthCheckById` per distinct sku, fail-open on catalog error     ← ➕ NEW
6. `addCartItems` / `updateCartItems` → cart service POST/PUT `/cart/api/v2/items` (unchanged)

### Boundaries crossed
- Up to (distinct request skus − 1) extra catalog GETs per validated request, memoised. No other new calls.

### Notes
- Fixes live bypass: update with `[non-fasting, fasting]` passed while add of the fasting sku alone 400'd ONS-CART-009 (order-dependent validation). Member-ownership on items 1..n also previously unchecked. Known remaining gap: add-to-cart into an EMPTY cart skips validate() entirely (intra-request mix unvalidated) — logged in decisions, out of scope. ValidateCartTest 13/13; suite 851 = 5 baseline. Uncommitted.


## 2026-09-10 — Booking limits PIVOT: create/reschedule gate on per-USER caps via OMS listing (healthcheck only)
- **Project:** healthcheck-backend-service `feature/partner-booking-limits-v3` (OMS `feature/order-ids-by-phone` DELETED — no OMS change anymore)
- **Trigger:** `POST /hc/api/v1/healthcheck/create` (and `/reschedule`)

### Call chain (in execution order)
1. `OrderService.createBooking` — validateSlotAvailability (unchanged)
2. `BookingLimitService.enforceLimit(userId, partnerId, slotStart)`        ← 🔧 MODIFIED (phone arg dropped; still BEFORE createOrderInOms)
   2a. `PartnerGatewayRegistry.getProviderTypeByPartnerId` → REDCLIFF | HEALTHIAN | other(no-op); fail-open
   2b. BOTH partners → `fetchPaidOrderIds(userId)` → OMS `GET /order/api/v2/listing?userId&productType=HEALTHCHECK&page=1&limit=100`; rows filtered to PAID = status ∉ {INITIATED, PAYMENT_PENDING, FAILED, ABANDONED}        ← 🔧 MODIFIED (ids-by-phone endpoint gone; listing Row now carries status)
   2c. REDCLIFF → count `hc_booking`: orderId IN paidIds + partnerId + slotStartTime in the IST calendar day of the chosen slot (boundaries converted IST→UTC storage) — NO slot-state filter → ≥4 → 400 **OS-LT-ERC-409**        ← 🔧 MODIFIED
   2d. HEALTHIAN → exists `hc_booking`: orderId IN paidIds + partnerId + slotState IN [CONFIRMED, PENDING_CONFIRMATION, RESCHEDULED, RESCHEDULE_REQUESTED] + slotStartTime > now(UTC) → 400 **OS-LT-ERC-410**        ← 🔧 MODIFIED (future-slot condition new)
3. `createOrderInOms` → saveBooking → response (unchanged)
4. `rescheduleOrder` → `enforceLimitForReschedule(userId, partnerId, newSlot, orderId)` — Redcliffe-only, excludes own orderId        ← 🔧 MODIFIED (no more null phone arg)

### Boundaries crossed
- +1 OMS HTTP call (listing) per create/reschedule for Redcliffe/Healthians; 1 local hc_booking query. Fail-open on infra errors.

### Notes
- BookingLimitServiceTest 9/9; full suite 847 = 5-failure baseline. Uncommitted. JPA derived-query names validate at boot (QA deploy).


## 2026-09-10 — Booking limits: create/reschedule now gate on partner caps via OMS phone lookup (healthcheck + OMS)
- **Project:** healthcheck-backend-service `feature/partner-booking-limits-v3` + backend-wellness-oms `feature/order-ids-by-phone`
- **Trigger:** `POST /hc/api/v1/healthcheck/create` (and `/reschedule`)

### Call chain (in execution order)
1. `OrderService.createBooking` — validateSlotAvailability (unchanged)
2. `BookingLimitService.enforceLimit(userId, request.phoneNumber, partnerId, slotStart)`        ← ➕ NEW (BEFORE createOrderInOms — user blocked before paying)
   2a. `PartnerGatewayRegistry.getProviderTypeByPartnerId` → REDCLIFF | HEALTHIAN | other(no-op); fail-open on resolution error
   2b. REDCLIFF → `fetchPhoneOrderIds` → OMS `GET /order/api/v2/orders/ids-by-phone?phoneNumber&productType=HEALTH_CHECK`        ← ➕ NEW OMS endpoint (OrderControllerV2 → PhoneOrderLookupService → jdbcTemplate RIGHT(phone_number,10)=? LIMIT 100)
   2c. count `hc_booking` rows: orderId IN ids + partnerId + slotStartTime in slot-day + slotState NOT IN [HOLD,CANCELLED,FAILED,REJECTED] → ≥4 → 400 HC_BK_4291
   2d. HEALTHIAN → user listing (`/order/api/v2/listing`) → existsBy… active states → 400 HC_BK_4292
3. `createOrderInOms` → saveBooking → response (unchanged)
4. `rescheduleOrder`: same Redcliffe check against NEW slot day, excluding own orderId, **userId fallback** (no phone on reschedule)        ← ➕ NEW

### Boundaries crossed
- +1 OMS HTTP call per create/reschedule for Redcliffe/Healthians partners only; 1 local count query. All checks fail-open on infra errors.

### Notes
- TDD: OMS 3/3, HC 8/8; HC full suite 846 = 5-failure baseline. Uncommitted, both branches. QA boot will validate the new JPA derived queries.


## 2026-09-10 — HC provider snapshot: add-to-cart → booking summary → order → v3 order details (healthcheck-backend-service, backend-wellness-oms)
- **Projects:** healthcheck-backend-service (branch `feature/hc-provider-snapshot-cart-metadata`), backend-wellness-oms (branch `feature/oms-hc-provider-address`)
- **Triggers:** `POST /hc/api/v1/cart/add-to-cart`, `GET /hc/api/v1/cart/booking-summary`, HC order creation, `GET /order/api/v3/order/{orderId}/details`

### Write path — snapshot the centre at add-to-cart (HC)
1. `controller/CartController` → `service/CartService.addToCart` → `buildCartServiceBody`
2. `CartService.buildCartMetaData(request)` → `buildProviderDetails(providerId, partnerId)` → `ProviderService.getProviderById` → **Elasticsearch** provider index     ← ➕ NEW (one extra lookup on this path; HC has no already-fetched provider document to reuse)
3. `isReadableProvider(...)` gate, then `metaData.put("providerDetails", provider)`     ← ➕ NEW (an ids-only block is NOT stored)
4. `RestClientUtil.post` → **cart-service** `/v1/items` → `cart.carts.meta_data` (free-form `JsonNode`, so no cart-repo change)

### Read path — booking summary prefers the snapshot (HC)
5. `CartService.getBookingSummary` → `buildBookingSummaryView(data, profile, packageNames)`
6. `providerSnapshotFrom(meta)` reads `metaData.providerDetails`     ← ➕ NEW
7. `.provider(snapshot != null ? snapshot : buildProviderDetails(providerId, partnerId))`     ← 🔧 MODIFIED (was always the live ES lookup; carts predating the snapshot still take it)

### Carry path — order creation (HC → OMS), unchanged code
8. `service/OrderService` order mapper reads `cart.getProvider()` — which is now the snapshot from step 7 — into `CreateBookingRequest.MetaData.providerName/providerLogo/providerAddress` (flat) + `.providerDetails` (nested)  *(no code change; it inherits the snapshot)*
9. HTTP POST **OMS** order create → `OrderServiceV2` → `objectMapper.convertValue(metaData, Map)` → `oms.orders.metadata`  *(unchanged; `CartMetaData.providerDetails` is free-form `Object`)*

### Read path — v3 order details (OMS)
10. `OrderControllerV3` → `OrderServiceV3` (health-check / vaccination / DC / fitness branches) → `buildOrderProviderDetails(orderMetadata, children)`
11. Flat keys read as before from order metadata merged with the primary child's  *(unchanged)*
12. `nestedProviderDetails(merged)` — accepts an object OR a list (dental sends either)     ← ➕ NEW
13. `providerAddressFrom(nested)` → `ProviderAddressDto{line1, city, state, pinCode, latitude, longitude}`, accepting `pincode` and `pinCode`; an all-blank block yields null so it is omitted     ← ➕ NEW
14. `joinAddress(address)` fills the single-line `providerAddress` when a product sent only the nested block     ← ➕ NEW
15. Response: `providerDetails` gains `partnerId` + `address`; `providerAddress` keeps its String shape     ← 🔧 MODIFIED

### Boundaries crossed
- **Elasticsearch** (HC provider index): +1 read per add-to-cart; **fewer** on booking summary, which now serves the snapshot.
- **cart-service** / **OMS create**: same calls, one more key inside the existing `metaData`.
- **MySQL** `oms.orders.metadata`: no new key — the nested block was already being persisted; only the read side changed.

### Notes
- Verified live (local OMS vs QA, read-only): MOSHOW-1070220 (HEALTH_CHECK) returns the structured `address` + `partnerId` alongside the unchanged flat string; MOSHOW-1070211 (VACCINATION, flat keys only) is byte-unchanged with no `address` key. Steps 1–8 are covered by tests only until HC is deployed.
- OMS `:test` 1520/0; HC 835/5 vs baseline 831/5 with an identical failing set.


## 2026-09-10 — Doctor snapshot: add-to-cart → order create → v3 order details (doctor-consultation-service, backend-wellness-oms)
- **Projects:** doctor-consultation-service (branch `feature/dc-doctor-snapshot-cart-order-metadata`), backend-wellness-oms (branch `feature/oms-doctor-snapshot-order-details`)
- **Triggers:** `POST /consultation/api/v1/cart/add-to-cart` (write path), `POST /consultation/api/v1/order/create` (carry path), `GET /order/api/v3/order/{orderId}/details` (read path)

### Write path — capture at add-to-cart (DC)
1. `controller/CartController.addToCart` → `service/CartService.addToCart`
2. `CartService.resolvePrices(skuId, providerId, mode)` → `elastic/DoctorListingRepository.findFirstBySkuIdAndProviderIdAndServiceMode` → **Elasticsearch** `catalog_doctors`  *(existing call — prices come from this same document)*
3. `service/DoctorSnapshotService.from(doc, skuId, providerId)` → `util/SymptomUtil.getSpecialtyNamesByCodes` (in-memory global-SKU cache)     ← ➕ NEW (no extra ES query; the document from step 2 is reused)
4. `CartService.ResolvedPrice` now carries `doctorSnapshot`     ← 🔧 MODIFIED (record widened)
5. `CartService.buildCartRequest` → `CartService.buildCartMetaData(request, price)` → `CartMetaData.setDoctorDetails(...)`     ← 🔧 MODIFIED (both signatures took `String clinicAddress`, now take `ResolvedPrice`)
6. `CartService.addItemsToCart` → HTTP POST **cart-service** `/add` → `cart.carts.meta_data` (free-form `JsonNode`, so no cart-repo change was needed)

### Carry path — cart → order → OMS (DC, then OMS)
7. `controller/OrderController.createOrder` → `service/OrderService.createOrder` → `IdempotentExecutor.execute` → `OrderService.doCreateOrder`
8. `OrderService.stampDoctorSnapshot(request)` — fills `metaData.doctorDetails` only when absent; resolves via `DoctorSnapshotService.resolve(item.skuId, providerId, request.mode)` → **Elasticsearch**     ← ➕ NEW
   - 8a. For carts built by this service the snapshot is already present (step 5 → `CartService.buildOrderMetaData` → `CreateOrderRequest.OrderMetaData.doctorDetails`     ← 🔧 MODIFIED), so step 8 is a no-op and does NOT re-query.
9. `RestClientUtil.postForBody(omsUrl, headers, request, …)` → HTTP POST **OMS** `/order/api/v2/order/place` *(the request is forwarded verbatim — this is why the snapshot must be on it before this line)*
10. OMS `OrderServiceV2` order-create mapping → `objectMapper.convertValue(request.getMetaData(), Map.class)` → `entity.setMetadata(json)` → MySQL `oms.orders.metadata`  *(unchanged code; it persists whatever survives the typed `PlaceOrderV2RequestDto.CartMetaData` allowlist — hence the DTO widening)*     ← 🔧 MODIFIED (`CartMetaData.DoctorDetails` gained skuId/providerId/image/experience/language/location/rating/specialities)
11. `OrderService.saveBooking` → `dc.booking` row (unchanged)

### Read path — order details (OMS)
12. `controller/OrderControllerV3` → `service/OrderServiceV3.getDoctorOrderDetails(order)`
13. `OrderServiceV3.doctorSnapshot(orderMetadata)` reads `orders.metadata.doctorDetails`; returns null when there is no snapshot, it has no `doctorName`, or `isBookingTimeCapture` says it is the LEGACY `{doctorName, speciality}` pair (66 of 756 QA doctor orders) — that pair has no avatar, so it must not suppress step 14     ← ➕ NEW (with `stringListFrom` / `integerFrom` / `decimalFrom` readers — metadata values arrive untyped after the JSON round-trip)
14. **Only when step 13 returns null:** `GlobalSkuService.fetchDoctorProfile(skuId)` → HTTP **catalog-service** → name/avatar/speciality only     ← 🔧 MODIFIED (was unconditional and eager; now lazy, so an order with a snapshot makes no catalog call at all — asserted by `verify(globalSkuService, never())`)
15. Response `doctorDetails` → `DoctorOrderDetailsResponseDto.DoctorDetailsDto`     ← 🔧 MODIFIED (widened + `@JsonPropertyOrder`)

### Boundaries crossed
- **Elasticsearch** (`catalog_doctors`): no new query on add-to-cart (reuses the pricing read); one possible new query on order-create, only for requests that arrive without a snapshot.
- **cart-service** and **OMS create**: same calls, one more key inside the existing `metaData` object.
- **catalog-service**: strictly fewer calls — the doctor-profile fetch on order details is now skipped whenever a snapshot exists.
- **MySQL** `oms.orders.metadata`: ~250 extra bytes per DC order.

### Notes
- Contract between the two repos is pinned from both sides: `DoctorSnapshotServiceTest.snapshot_serialisesWithTheKeysOmsCreateOrderExpects` asserts the exact JSON DC emits, and OMS's `DoctorSnapshotMetadataContractTest` feeds that same literal through `PlaceOrderV2RequestDto` + the `convertValue` step that writes `orders.metadata`. One of its cases proves the hazard the `specialities` key avoids: an array on the String `speciality` field throws `MismatchedInputException`, failing the whole create-order request.
- Verified live (local OMS vs QA, read-only): MOSHOW-1070179 legacy pair → avatar restored via step 14 (`Doctor profile found for sku_id=…` in the log); MOSHOW-1070090 no-metadata → catalog fallback names the doctor and `members: ["Mask"]` is unchanged; MOSHOW-1070112 → invoice keys present-and-null. Steps 1–11 (the write path) and the snapshot branch of step 13 are covered by tests only — no QA order has a rich snapshot until DC is deployed. OMS `:test` 1515/1 (the one failure is `UniqueIdGeneratorServiceTest`, which fails in isolation on an untouched file); DC 1701/65 vs baseline 1689/65, identical breakdown.
- OMS `compileTestJava` is broken on `on-prem-qa` (`PaymentStatusNotificationControllerTest` references a class that never existed); moved aside to run tests, then restored untouched.


## 2026-09-09 — v3 order details: payment leg renders the order's instrument (backend-wellness-oms)
- **Project:** backend-wellness-oms, branch `fix/payment-mode-from-orders`
- **Trigger:** HTTP `GET /order/api/v3/order/{orderId}/details?userId=…` (app → gateway → OMS)

### Call chain (in execution order)
1. `OrderControllerV3` → `OrderServiceV3` detail builder (unchanged) → `buildBilling(order)`
2. `paymentLegs(masterOrderId)` → `OrderPaymentDetailsRepository.findByOrderId` → MySQL `oms.order_payment_details` (unchanged)
3. `toPaymentMode(leg, order.getPaymentMode())` — PG leg renders `orders.payment_mode` (NET_BANKING/CARD/UPI), falling back to `PG` when the order has no instrument; WALLET/PROMO keep their own type        ← 🔧 MODIFIED (was `toPaymentMode(leg)`, always the enum name)
4. Response: `billingSummary.paymentMode[].paymentType` now carries the instrument for the gateway leg (order-level `paymentInstrument`, added by parallel in-flight work, carries the same value)

### Boundaries crossed
- None new: no extra query (the master order is already loaded, legs already fetched). Contained to the v3 details response — `PaymentModeDto` has no other consumer; the ops Refunds board projects its own DTO with a `type` field and is unaffected.

### Notes
- Verified: OrderServiceV3PaymentModeTest 4/4 (TDD, watched `expected NET_BANKING but was PG`), OrderServiceV3Test 125/125. Full suite 1270 tests / 21 failures, all 21 proven pre-existing against a clean origin/on-prem-qa worktree.

## 2026-09-09 — Reschedule reconstructs booking from OMS when hc_booking missing (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/reschedule-reconstruct-from-oms`)
- **Trigger:** HTTP `POST /hc/api/v1/healthcheck/reschedule` for an order with no `hc_booking` row

### Call chain (in execution order)
1. `OrderController.rescheduleOrder` → `OrderService.rescheduleOrder`
2. `fetchOrderDetails(orderId, userId)` → OMS `/details` (returns order + `childOrderInfo[].partnerBookingId`)
3. `hcBookingRepository.findByOrderId(orderId)` → empty → `reconstructBookingFromOms(request, order)`     ← ➕ NEW (was `orElseThrow` BOOKING_NOT_FOUND)
   3a. `extractVendorBookingId(order)` pulls `childOrderInfo[].partnerBookingId`; null → still BOOKING_NOT_FOUND
4. `orderValidator.validate(...)` → `validateCutoffWindow`     ← 🔧 MODIFIED (null slot start: skip for `booking.isReconstructed()`, else throw as before)
5. `reschedulingAtPartner` → `partnerServiceFactory.getService(partnerId)` → `RedCliffProviderService.reschedule` (uses reconstructed `vendorBookingId`)
6. `updateOmsOnRescheduled` → OMS status update. Save of `hc_booking` SKIPPED when reconstructed (NOT NULL service_mode/sku_id unavailable)     ← 🔧 MODIFIED

### Boundaries crossed
- OMS `/details` (read) now also yields the partner booking id (DTO field was previously ignored). No new external calls.

### Notes
- Only affects orders lacking an `hc_booking` row (e.g. created via the direct OMS+partner recipe, bypassing HC `createBooking`). Real app orders unchanged. New tests: `OrderServiceTest.rescheduleOrder_noHcBooking_reconstructsFromOmsPartnerBookingId`, `OrderValidatorTest.step5_reconstructedBookingWithoutSlotStart_skipsCutoff`; existing `reschedule_confirmedMissingSlotStart_throwsCutoffWindow` preserved via the `reconstructed` flag. Suite 829 = same 5 baseline failures. Uncommitted.


## 2026-09-09 — CORRECTION: Redcliffe reschedule runs through the LEGACY service, not the gateway (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/redcliffe-reschedule-raw-slotid`)
- **Trigger:** HTTP `POST /hc/api/v1/healthcheck/reschedule` for a Redcliffe order

### Actual runtime call chain (VERIFIED from live log `RedCliffProviderService.reschedule - request: ...`)
1. `controller/OrderController.rescheduleOrder` → `service/OrderService.rescheduleOrder`
2. `OrderService.reschedulingAtPartner` (line ~533) → `partnerServiceFactory.getService(partnerId)` → **legacy `RedCliffProviderService`** (NOT `partnerFacade`/`RedCliffGateway`)
3. `RedCliffProviderService.reschedule` (line 230) → `parseNewSlot(request)`     ← 🔧 MODIFIED (was `AppUtil.parseSlotId`, composite-only)
4. `RedcliffeRescheduleRequest` (collectionDate + collectionSlot from parsed) → Redcliffe reschedule API

### Correction to prior entry
- The earlier "Redcliffe reschedule slot parse" entry marked `RedCliffAdapter.buildRescheduleRequest` (gateway) MODIFIED — that class is NOT on the reschedule path (it serves confirm/book). Reschedule + cancel go via `partnerServiceFactory` → `*ProviderService`. The real fix is in `RedCliffProviderService.reschedule`. Adapter change kept (harmless). See memory `hc-partner-dual-routing`.

### Notes
- `RedCliffProviderServiceRescheduleTest` 4/4 green (raw ok, composite ok, missing-datetime + non-numeric null). Needs QA deploy to go live; interim workaround = send composite slotId. Uncommitted (this fix); adapter fix already on qa.


## 2026-09-09 — Redcliffe reschedule slot parse: raw slotId + datetime (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/redcliffe-reschedule-raw-slotid`)
- **Trigger:** HTTP `POST /hc/api/v1/healthcheck/reschedule` for a Redcliffe order

### Call chain (in execution order)
1. `controller/OrderController.rescheduleOrder` → `service/OrderService.rescheduleOrder`
2. `OrderService.reschedulingAtPartner` builds `RescheduleRequestDTO.newSlotId = newSlotDetails.slotId` (raw, passed through) + `newSlotStartDateTime`
3. `PartnerService.reschedule` → `RedCliffAdapter.buildRescheduleRequest`     ← 🔧 MODIFIED (was `AppUtil.parseSlotId` composite-only; now `parseNewSlot`)
   3a. `RedCliffAdapter.parseNewSlot(request)`     ← ➕ NEW: composite (`__`) → `AppUtil.parseSlotId`; else raw `Long.parseLong(newSlotId)` + date from `newSlotStartDateTime` (mirrors create's `parseSlotDetails`)
4. `RedCliffRequestBuilder.buildReschedulePayload(request, bookingId, parsed)` → uses `parsed.collectionDate` + `parsed.partnerSlotId` only → Redcliffe reschedule API

### Boundaries crossed
- No new hops. Only the slot-parse at step 3 changed — it now accepts the same raw shape create/`/slots` use, so the app sends one slotId form everywhere.

### Notes
- `/slots` emits raw ids (`RedCliffResponseMapper:66`); create's `parseSlotDetails` already accepts raw id + datetime; reschedule was the lone composite-only outlier (live HC_BK_5020, MOSHOW-1069859 slotId "32"). Composite still accepted (skuId discarded either way). `RedCliffAdapterRescheduleTest` 4/4 green; redcliff package green. Uncommitted.


## 2026-09-09 — Invoice generation on status update: charge/line-item reconciliation (backend-wellness-oms)
- **Project:** backend-wellness-oms, branch `fix/invoice-charge-excl-gst`
- **Trigger:** HTTP `POST /order/api/v2/update/status` with status CONFIRMED/FULFILLED (called by DC after payment confirm)

### Call chain (in execution order)
1. `OrderControllerV2` → `OrderServiceV2.updateOrderStatusV2` → `shouldGenerateInvoice(status)` (unchanged)
2. `UserServiceV2` identity fetch (name/phone/email) → external identity HTTP (unchanged)
3. `OrderServiceV2.buildNewInvoiceRequest(order, identity, productId)` — line items from `order.childOrdersById` (child.total_amount, NET)        ← unchanged
4. `OrderServiceV2.invoiceChargeExclGst(lineItemAmounts, baseAmount)` — charge = Σ line items; base_amount only as empty-list fallback        ← ➕ NEW (was `chargeExclGst = order.base_amount`)
5. `NewInvoiceService.generateInvoice` → `HttpUtils.post` → external invoice service `POST https://invoice.{env}.onsurity.org/api/v1/invoices/generate`
6. Non-2xx path: HttpUtils deserializes the 400 body into `NewInvoiceApiResponse` — now succeeds because nested Meta tolerates unknowns and maps `errors[]`        ← 🔧 MODIFIED (previously UnrecognizedPropertyException → null body)
7. `NewInvoiceService.describeFailure(body)` → ApiException message names the rejected fields        ← ➕ NEW (was bare "request validation failed" / "returned null response")
8. Caller catches, logs WARN, and commits the status update WITHOUT an invoice — `orders.invoice_url` stays NULL (unchanged, deliberate best-effort)

### Boundaries crossed
- OMS → invoice service (HTTP): request payload semantics changed (chargeExclGst value only; no new/removed fields). No DB or queue changes.

### Notes
- Verified: NewInvoiceRequestAmountsTest 6/6 (TDD) plus every existing invoice/OrderServiceV2 suite green (18 suites, 0 failures, JDK 17). Real payload evidence: MOSHOW-1069913 lineItems 900 vs chargeExclGst 1000 → 400 twice at 08:39:44.

## 2026-09-09 — Reschedule request flow: token-userId validation gate (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/reschedule-userid-not-required`)
- **Trigger:** HTTP `POST /hc/api/v1/healthcheck/reschedule` (iOS app → gateway strips `/hc` → HC)

### Call chain (in execution order)
1. Spring MVC binds body → `@Valid RescheduleOrderRequest` — bean validation gate     ← 🔧 MODIFIED (userId no longer `@NotBlank`; was 400ing here before the controller ran)
2. `controller/OrderController.rescheduleOrder(request, @AuthUserId userId)` → `request.setUserId(userId)` (token value)
3. `service/OrderService.rescheduleOrder(request)` → `fetchOrderDetails(orderId, request.getUserId())` (OMS lookup, user-scoped) → partner reschedule via `HealthCheckPartnerFacade.reschedule` → `PartnerGatewayRegistry` → `RedCliffGateway.reschedule` → Redcliffe reschedule API (needs composite newSlotId `{skuId}__{yyyy-MM-dd}__{slotId}`)
4. On partner RESCHEDULED → OMS status update + `hc_booking` slot update

### Boundaries crossed
- No new hops. The only change is at step 1 (validation), which previously rejected token-authenticated app requests before step 2 could inject userId.

### Notes
- Two OTHER problems in the original failing app call were client-side, not fixed here: wrong path `/api/v1/order/reschedule` (→500, should be `/api/v1/healthcheck/reschedule`) and flat `date/time/endTime` body (should be `newSlotDetails` with composite slotId). Live-proven working via the userId-in-body workaround (200 RESCHEDULED, MOSHOW-1069887 → 2026-09-11 slot 5). `cancel` shared the same `@NotBlank userId` defect — also fixed. Uncommitted.


## 2026-09-09 — Zero-payable order confirm deferred to post-commit async (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `fix/zero-pay-confirm-async`)
- **Trigger:** HTTP `POST /order/api/v2/create` for a zero-payable order (finalPayableAmount 0, e.g. healthcheck-service `createBooking` → `createOrderInOms`)

### Call chain (in execution order)
1. `OrderControllerV2.createOrderV2` → `service/OrderServiceV2.createOrderV2(orderRequest)`
2. `OrderServiceV2.createOrderV2` → `transactionTemplate.execute(createAndSaveOrder)` (DB tx)
3. `OrderServiceV2.createAndSaveOrder` — save order + `saveOrderPaymentDetails`; zero-pay branch now ONLY logs, no confirm     ← 🔧 MODIFIED (removed inline `handlePaymentConfirmation`)
4. tx COMMITS (execute returns) — order row now visible
5. `OrderServiceV2.createOrderV2` — wallet on-hold (if any), then zero-pay check     ← ➕ NEW (post-commit dispatch)
6. `PaymentConfirmationMessageListener.handlePaymentConfirmationAsync(confirmation)` — @Async, runs on `paymentConfirmExecutor` thread     ← ➕ NEW (async hop; create response returns to caller here without waiting)
7. [async thread] `processPaymentConfirmation` → `PaymentConfirmationOrderServiceV2.updateOrderPaymentStatus` (new tx) → `triggerDownstreamServiceEvent` → HTTP POST downstream `/confirm` (e.g. hc `/api/v1/healthcheck/confirm`)
8. [caller side, concurrently] healthcheck-service `createBooking` receives the create response from step 4/5 → `saveBooking` persists `hc_booking` HOLD row — now completes BEFORE step 7's callback arrives

### Boundaries crossed
- DB tx (steps 2-4), then async thread hop (step 6), then new tx + outbound HTTP (step 7). Old flow did step 7 inline inside step 3 (same thread, inside the tx) — that raced the caller's step 8 and 404'd.

### Notes
- Payable orders are unchanged: step 3 `else` branch calls `initiatePaymentForOrder`; confirmation arrives later via the payment callback, so they never raced. `PaymentConfirmationMessageListenerTest` +3 async tests green; `:compileJava`/`:compileTestJava` clean on JDK 17. Uncommitted.


## 2026-09-09 — Members API: fasting passthrough + restricted-test gate (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/decline-on-partner-book-failure`)
- **Trigger:** HTTP `GET /api/v1/members?skuId=&providerId=&mode=` (app: pick members for a lab test; providerId/mode NEW optional params)

### Call chain (in execution order)
1. `controller/MemberController.getEligibleMembers(userId, skuId, providerId, mode)`        ← 🔧 MODIFIED (+2 optional params)
2. `service/MemberService.getEligibleMembers(userId, skuId, providerId, mode)`        ← 🔧 MODIFIED (2-arg overload delegates with nulls)
3. `CatalogPackageRepository.findById(skuId)` → ES `global_catalog_packages` (unchanged call; doc now also maps fastingStatus/fastingHours ← ➕ NEW fields)
4. `ProfileService.getProfile(userId)` → identity (unchanged)
5. `fetchMemberIdsAlreadyInCart` → cart service (unchanged)
6. `resolveRestrictedMessage(skuId, providerId, mode, testName)`        ← ➕ NEW
   6a. `ProviderRepository.findFirstByProviderId` → ES `global_catalog_hc_providers` (+restrictedLabTests field ← ➕ NEW); entries `MODE#skuId#vendorCode` matched on mode (ci) + skuId; fail-open on any miss/error
7. `buildMember(...)` per member        ← 🔧 MODIFIED (restrictedMessage outranks in-cart > age > gender reasons; forces applicable=false)
8. `new MembersResponseDTO(members, fastingStatus, fastingHours)`        ← 🔧 MODIFIED (fasting fields top-level)

### Boundaries crossed
- One extra ES lookup (provider doc) only when providerId+mode supplied. No new services.

### Notes
- Live-verified against QA ES with temp-stamped docs (removed after): restricted match disabled all members with the reason; mode mismatch unaffected; fasting fields surfaced. Suite 814 = 5 baseline failures. Uncommitted.


## 2026-09-09 — Post-payment confirm: partner failure now declines the order (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/redcliffe-callback-status-handling`)
- **Trigger:** OMS payment listener → HTTP `POST /api/v1/healthcheck/confirm` (fires after payment SUCCESS, incl. synthesized zero-payable payments)

### Call chain (in execution order)
1. OMS `PaymentConfirmationMessageListener.triggerDownstreamServiceEvent` → POST hc `/api/v1/healthcheck/confirm` (unchanged, other repo)
2. `OrderService.confirmBooking` — resolve hc_booking, enrich members (unchanged)
3. `HealthCheckPartnerFacade.book(partnerId, request)` → partner adapter → partner HTTP API        ← 🔧 MODIFIED (now try/caught; a thrown call becomes a FAILED BookingResponseDTO instead of a 5xx)
4. `isBookingPlaced(response)`?
   - yes → existing success path: `resolveChildOrderIds` → `updateOmsOnConfirm` (CONFIRMED/PENDING_CONFIRMATION) → `updateBookingStateOnConfirm` → voucher async (unchanged)
   - no → `declineBooking(request)`        ← ➕ NEW
     4a. `resolveChildOrderIds(request)` (existing helper — fetch OMS child ids if absent)
     4b. build `OrderUpdateRequest`: master REJECTED, items status=FAILED + partnerStatus=REJECTED → `updateOrderStatus` → POST OMS `/order/api/v2/update/status` (best-effort, caught)
     4c. `updateBookingStateOnConfirm(orderId, null, REJECTED)` — hc_booking.slot_state → REJECTED
5. Return partner response with 200 (a 5xx here would trigger OMS's markOrderPendingConfirmation and could overwrite the decline)
6. OMS v3 details render: child partner_status REJECTED → `OrderStatusNormalizer` → BOOKING_DECLINED → "Booking Declined" (other repo, unchanged)

### Boundaries crossed
- On failure path: +1 OMS details fetch (only when child ids missing) and +1 OMS update/status POST; one hc_booking write. No new external systems.

### Notes
- TDD: `ConfirmBookingPartnerFailureTest` (3 red→green), `OrderServiceTest.confirmBooking_failedStatus_*` updated to the new contract. Suite 808 tests, same 5 pre-existing baseline failures. Refund on decline NOT wired (OMS auto-refund keys on CANCELLED). Uncommitted.

## 2026-09-08 — Cancel-booking mode resolution made null-safe (doctor-consultation-service)
- **Project:** doctor-consultation-service, branch `fix/cancel-missing-booking-npe`
- **Trigger:** HTTP `POST /api/v1/order/cancel` (app → gateway → DC)

### Call chain (in execution order)
1. `BookingCancellationService.cancelBooking` → idempotent executor → `doCancelBooking` (unchanged)
2. `OmsClient.fetchOrderDetails` → OMS HTTP (unchanged)
3. `bookingService.findByOrderId(...).orElse(null)` — booking MAY be null (order created outside DC)
4. `CancellationPolicy.evaluate(orderData, Supplier)` — status rejections first; mode resolved LAZILY only on the CONFIRMED branch        ← 🔧 MODIFIED (was eager `booking.getServiceMode().name()` → NPE on null booking, unparseable INHOUSE_* names)
5. `resolveCancelServiceMode(request, orderData)` — request mode → booking serviceMode (mapped via mapBookingServiceModeToConsultationMode) → clean MODE_REQUIRED error        ← now the single mode source for the policy
6. partner cancel (`partnerFacade.cancelByType`) → OMS `update/status` (unchanged)

### Boundaries crossed
- None new. Failure mode changed: missing booking + no mode now returns ONS-DC-CAN-004 bad request instead of NPE→500 "Something went wrong".

### Notes
- BookingCancellationServiceTest 14/14 (was 9/12 red on mainline — NPE regression from d29e303 + missing ApplicationProperties mock). Verified whole-module compile.

## 2026-09-08 — Order-details billing: billSummary for all products (backend-wellness-oms)
- **Project:** backend-wellness-oms, branch `feature/order-details-bill-summary`
- **Trigger:** HTTP `GET /order/api/v3/order/{orderId}/details` (and the other v3 detail variants — all four call sites share `buildBilling`)

### Call chain (in execution order)
1. `OrderControllerV3` → `OrderServiceV3` detail methods (4 call sites, unchanged) → `buildBilling(order)`        ← 🔧 MODIFIED
2. `paymentLegs(masterOrderId)` → MySQL `order_payment_details` (unchanged)
3. `billSummaryFrom(order)` — cart summary from `orders.metadata` (unchanged; HC orders only)
4. NEW branch: metadata summary absent → `synthesizeBillSummary(order)` from orders columns (base_amount/discount_amount/gst/amount_paid_wallet/total_amount)        ← ➕ NEW
5. DTO out: `billingDetails[0].billSummary` now ALWAYS present; legacy flat fields kept when synthesized, omitted when stored (existing HC behavior preserved)

### Boundaries crossed
- None new — no extra queries; pure in-process mapping. Response contract WIDENED additively for non-HC products (DC/offers/fitness now carry billSummary in booking-summary shape).

### Notes
- Verified: OrderServiceV3BillingTest 4/4 (TDD), OrderServiceV3Test 105/105. Also fixed mainline compileTestJava break (wallet event test vs new HttpUtils ctor dep).

## 2026-09-08 — Wallet purchase Kafka event enriched with fulfillment fields (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** payment-confirmation message for a WALLET-product order (SQS/Kafka consumer)

### Call chain (in execution order)
1. `service/consumer/PaymentConfirmationMessageListener.java` → payment confirmed → fetch `childOrderEntities` via `findByOrdersByMasterOrderId_Id` (entities now kept, rows still derived from them)        ← 🔧 MODIFIED
2. WALLET product short-circuit → `PaymentConfirmationOrderServiceV2.publishWalletPurchaseEvent(order, childOrderEntities)` (signature was `(order, firstChildMetadataJson)`)        ← 🔧 MODIFIED
3. `PaymentConfirmationOrderServiceV2.buildWalletPurchaseEvent(order, childOrders)` — walletCode/issuanceId from first child metadata (unchanged semantics); NEW: items[] (childOrderId/skuId/memberId/relation/memberName from each child's metadata, same key precedence as the HTTP downstream callback), phoneNumber (order phone → first child metadata mobile fallback), billingAddressId, paymentTransactionDate (yyyy-MM-dd)        ← ➕ NEW (extracted, testable)
4. → external: Kafka publish to `oms_to_wallet_status` (`SELF_PURCHASE_WALLET_ISSUANCE` event) — topic and envelope unchanged
5. HTTP downstream callback path for DC/LABTEST/FITNESS untouched.

### Boundaries crossed
- Kafka event contract to wallet service WIDENED (additive, NON_NULL — old consumers unaffected). No new DB/HTTP calls (child orders were already fetched).

### Notes
- Old test drift fixed: suite asserted eventType `WALLET_PURCHASE_SUCCESS`, code publishes `SELF_PURCHASE_WALLET_ISSUANCE` since before this change. Verified via PaymentConfirmationWalletPurchaseEventTest (3/3) + PaymentConfirmationOrderServiceV2Test (74/74), JDK 17.

Documents how execution actually travels through the code being worked on — between files,
functions, and modules: what calls what, in what order, and exactly which steps of that path
the current change is modifying. Newest entries at the top.

An entry is written whenever a change touches a non-trivial execution path (a request flow,
a job/consumer flow, a multi-class call chain). Skip it for single-function changes with no
callers/callees affected.

## 2026-09-09 — Wallet order details v3: catalog wallet enrichment (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `feature/wallet-details-catalog-enrichment`)
- **Trigger:** HTTP `GET /order/api/v3/order/{orderId}/details` for a WALLET (self-purchase) order

### Call chain (in execution order)
1. `OrderControllerV3.getOrderDetails` → `OrderServiceV3.getOrderDetailsV3` → product switch → `getWalletOrderDetails` (unchanged)
2. `buildWalletDetails(children)`        ← 🔧 MODIFIED (was metadata-only)
   2a. child metadata → walletId/walletCode/mobile (unchanged)
   2b. `WalletCatalogService.getWalletSku(child.skuId)`        ← ➕ NEW (TTL-memoised, same knob as partner lookups; negative results cached)
       → HTTP `GET ${globalsku.base-url}/api/v1/skus/{skuId}` (external; null-safe — failure degrades to 2a fields)
   2c. merge catalog `detail` block (walletName/category/amount/currency/validityDays/expiryDate/benefits/description) + sku display fields (skuName/defaultSp→sellingPrice/defaultMrp→mrp) into `WalletDetailsDto`        ← 🔧 MODIFIED DTO (+11 nullable fields)

### Boundaries crossed
- +1 catalog HTTP call per wallet-details view on cache miss (30-min TTL default). No writes, no queue.

### Notes
- Live-verified via local OMS vs QA: MOSHOW-1069693 renders the full CHECK_RELATIONS catalog document. Persisted walletCode wins over catalog copy.


## 2026-09-08 — Fitness city/provider/logo: stash at checkout, read in v3 details (fitness-service + backend-wellness-oms)
- **Projects:** fitness-service (write), backend-wellness-oms (read)
- **Trigger:** create → `POST /order/api/v2/create` (fitness); read → `GET /order/api/v3/order/{id}/details`

### Call chain (in execution order)
WRITE (fitness-service):
1. `controller/OrderController.create` → `service/FitnessOrderService.createOrder` (unchanged)
2. `FitnessOrderService.buildOmsRequest` → `toOmsItem(item, …)` → `toItemMetaData(item, request)`        ← 🔧 MODIFIED (now takes cart item)
3. `toItemMetaData` reads cart item metadata (`CartMetaKeys.UI_LOGO/UI_PARTNER_NAME/UI_CITY_NAME/REF_PROVIDER_ID`) → `ItemMetaData.additionalData`        ← ➕ NEW
4. `service/OmsClient.createOrder` → OMS `POST /order/api/v2/create` → OMS persists item metadata (incl. additionalData) into `child_orders.metadata`
READ (backend-wellness-oms):
5. `controller/OrderControllerV3` → `OrderServiceV3.getFitnessOrderDetails(order)` (unchanged entry)
6. `getFitnessOrderDetails` → `providerSource(parseJson(primary.getMetadata()))` flattens additionalData over root        ← 🔧 MODIFIED
7. reads `providerId`, `logo`, `cityCode`||`cityName`, `partnerName` → `PlanDetailsDto` (new fields)        ← ➕ NEW
8. DTO out (unchanged)

### Boundaries crossed
- Write: no new external call (piggybacks the existing create). Read: no new call (reads persisted child metadata; no read-time catalog fetch).

### Notes
- `cityCode` carries cityName until a canonical code is stashed. Old orders → null (nothing stamped at their creation). Verified: fitness-service 717/717; OMS OrderServiceV3Test 102/102 (JDK 17; `:common` flaky-unrelated).

## 2026-09-08 — Redcliffe webhook live-test fixes: lookup filter, slotDetails guard, cancel-reason key (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/redcliffe-callback-status-handling`, follow-up to the status-mapping entry below)
- **Trigger:** HTTP `POST /api/v1/callback/redcliffe/order-status-update` — same chain as the entry below; three steps changed after live E2E against QA OMS

### Call chain deltas (full chain in the sibling entry below)
- Step 4a `OrderService.getOrderByPartnerBooking` — request now carries `productId = applicationProperties.getProductType()` ("HEALTH_CHECK")        ← 🔧 MODIFIED (was `"101"`; OMS filters children by `child_orders.product_id`, so items[] came back empty and child updates were starved)
- Step 4 `buildMetadata` — `slotDetails` emitted only when `start_time`/`ref_booking_end_time` present        ← 🔧 MODIFIED (empty `{}` used to overwrite stored slotDetails via OMS's per-key metadata merge)
- Step 6 serialization: `OrderUpdateRequest.UpdateItem.cancellationReason` now serializes as `cancellation_reason`        ← 🔧 MODIFIED (matches OMS `OrderStatusItem` binding; camelCase was silently dropped by ignoreUnknown — affects Redcliffe, Healthian, BetaCura, OrangeHealth and HC's own cancel flow, all of which send this DTO)

### Notes
- Live-verified on QA (order MOSHOW-1069493, stamped partner_booking_id 9990071069493, local service → real QA OMS): PHLEBO_ASSIGNED stamped + slot preserved; FULFILLED + report_url; CANCELLED master+children + reason. Suite 804 tests, same 5 pre-existing failures as base qa. Known residue: OMS by-partner-booking sends no `status` → milestone echo falls back to CONFIRMED until OMS adds it.

## 2026-09-08 — Payment confirm → order persist → invoice generate: missing fields wired (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `fix/invoice-payment-fields`)
- **Trigger:** payments Kafka success → OMS confirm flow; later `POST /order/api/v2/update/status` CONFIRMED → invoice

### Call chain (in execution order)
1. `KafkaPaymentStatusConsumer.consume` → `PaymentStatusNotificationListener.handleSteadyState` — builds PaymentConfirmationMessage incl. paymentMode + pgReferenceId (unchanged; values were always present here)
2. `PaymentConfirmationMessageListener.handlePaymentConfirmation` → `PaymentConfirmationOrderServiceV2` SUCCESS persist        ← 🔧 MODIFIED (+setPaymentMode/+setPgReferenceId, null-guarded — previously only status+date were saved)
3. — later, product confirm — `updateOrderStatusV2` → `updateMasterOrder` → `shouldGenerateInvoice(CONFIRMED)` → `buildNewInvoiceRequest`        ← 🔧 MODIFIED (+.providerTxnId(order.getPgReferenceId()))
4. `newInvoiceService.generateInvoice` → HTTP `POST https://invoice.qa.onsurity.org/api/v1/invoices/generate` — was 400 (payment.mode/providerTxnId required) on EVERY call; now 200 (unchanged code, changed data)

### Notes
- E2E verified via local OMS vs QA invoice service: MOSHOW-1069742 → invoice TLT20260979. Known residual: orders lacking address 400 on customer.address/state; pre-fix orders have null mode/pgReference until backfilled.

## 2026-09-08 — Order cancel → auto PG refund after commit (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `feature/refund-on-user-cancellation`)
- **Trigger:** HTTP `POST /order/api/v2/update/status` with `status=CANCELLED` (sent by hc/DC/dental cancel flows and Ops)

### Call chain (in execution order)
1. `OrderControllerV2.updateOrderStatus` (unchanged)
2. `OrderServiceV2.updateOrderStatusV2` — @Transactional(rollbackFor=Exception) (unchanged)
3. `updateMasterOrder`        ← 🔧 MODIFIED (captures previousStatus at load; registers hook at end)
   3a. existing: metadata merge, invoice (FULFILLED/CONFIRMED only), status persist, child updates, cart clear (unchanged)
   3b. `isTransitionToCancelled(previousStatus, newStatus)`        ← ➕ NEW guard (fires only on the transition INTO CANCELLED)
   3c. `TransactionSynchronizationManager.registerSynchronization(afterCommit → 4)`        ← ➕ NEW (refund must not join this tx: RefundService is @Transactional and a refund failure would mark it rollback-only — reproduced: cancel 500'd and status was lost when called inline)
4. — after commit — `initiateRefundOnCancellationQuietly(order, updateRequest)`        ← ➕ NEW
   4a. kill switch `refund.auto-on-cancel.enabled` (qa=true, prod=false)
   4b. `orderPaymentDetailsRepository.findByOrderIdAndPaymentType(orderId, PG)` — skip if none (free/wallet-only) or none SUCCESS (unpaid cancel) or mixed statuses (Ops case)
   4c. `refundService.initiateRefund(FULL, USER_CANCELLATION, order.paymentTxnId)` (@Lazy-injected to break the RefundService→OrderServiceV2 constructor cycle) → HTTP `POST payments…/payments/internal/api/v1/initiate-refund`
   4d. any failure: caught + ERROR log ("initiate manually via the Refunds board") — cancel outcome unaffected

### Boundaries crossed
- New external call per paid-cancel: payments initiate-refund (after commit, own transaction). No new queue/cache.

### Notes
- Live-verified on local OMS vs QA: unpaid cancel → skip log; paid(stub) cancel → CANCELLED persists, refund fired, payments OS_PAY_4159 (stub txn not SUCCESS payments-side) contained; repeat cancel → no second attempt. Real-payment happy path pending QA deploy.

## 2026-09-08 — Redcliffe webhook → OMS status update: status mapping fixed (healthcheck-backend-service)
- **Project:** healthcheck-backend-service (branch `fix/redcliffe-callback-status-handling`)
- **Trigger:** HTTP `POST /api/v1/callback/redcliffe/order-status-update` (Redcliffe webhook: phleboassigned / pickup / consolidatereport / cancelled / rescheduled)

### Call chain (in execution order)
1. `controller/CallbackController.redcliffeOrderStatusUpdate(request)` (unchanged; no auth on this route)
2. `service/CallbackDumpService.dumpRedcliffe(request)` → Mongo `RedcliffeCallbackDumpDocument` (unchanged)
3. `service/partner/redcliff/RedcliffeCallbackHandler.handleRedcliffeStatusCallback(request)` (unchanged shell)
4. `RedcliffeCallbackHandler.buildOrderStatusUpdateFromRedCliffeCallback(request)`        ← 🔧 MODIFIED
   4a. `OrderService.getOrderByPartnerBooking` → HTTP `POST {oms}/order/api/v2/partner/by-partner-booking` (lookup by `data.booking_id`/`id`; `client_refid` unused) (unchanged)
   4b. `mapWebhookTypeToPartnerStatus(webhookType)` — now unconditional (was gated on `data.type=="UPDATED"`); reportUrl-only payloads still infer REPORT_GENERATED        ← 🔧 MODIFIED
   4c. `resolveOrderStatus(partnerStatus, lookup.status)` — cancel/reschedule assert, report→FULFILLED, milestones/unknown echo lookup status (default CONFIRMED); never null        ← ➕ NEW (replaces `mapRedCliffeWebhookTypeToOrderStatus` ❌ REMOVED)
   4d. items built with child status = CANCELLED on cancel, else null (OMS keeps stored child status)        ← 🔧 MODIFIED (was hardcoded SUCCESS)
5. `applySlotStateUpdate(bookingId, orderStatus)` → `resolveSlotState` (FULFILLED→COMPLETED now; CANCELLED/RESCHEDULED unchanged; milestones null → no hc_booking write)        ← 🔧 MODIFIED
6. `OrderService.submitOmsStatusUpdate(update)` → HTTP `POST {oms}/order/api/v2/update/status` (unchanged; exceptions still swallowed → always "processed")
7. OMS `OrderControllerV2.updateOrderStatus` → `OrderServiceV2.updateOrderStatusV2` → `validateOrderStatus` (Java-enum check that previously 400'd null/REPORT_GENERATED) → `updateMasterOrder` → `updateOrders` (child partner_status/reportUrl stamped; null child status = keep) (unchanged, other repo)

### Boundaries crossed
- Mongo dump write; 2 OMS HTTP calls (lookup + update); MySQL `hc_booking` write only for cancel/reschedule/report events.

### Notes
- TDD: 6 tests red → green; full suite 801 tests, same 5 pre-existing failures as base `qa` (CartServiceTest×2, OrangeHealthCallbackHandlerTest×1, OrderServiceTest×2), 0 new. Nothing committed yet.

## 2026-09-07 — Fitness v3 details: order-status copy registry + config override (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `GET /order/api/v3/order/{masterOrderId}/details?userId=` for a FITNESS order

### Call chain (in execution order)
1. `omsV2/controller/OrderControllerV3` → `getOrderDetails(...)` (unchanged)
2. `omsV2/service/OrderServiceV3.getOrderDetails(...)` → dispatch on productType → `case FITNESS -> getFitnessOrderDetails(order)` (line 151, unchanged)
3. `OrderServiceV3.getFitnessOrderDetails(order)` (unchanged body) → calls `buildFitnessOrderStatus(order.getStatus())`
4. `OrderServiceV3.buildFitnessOrderStatus(status)`        ← 🔧 MODIFIED (was CONFIRMED/FULFILLED-only, now registry+override)
   4a. `fitnessStatusCopyOverride(status)` → `ConfigPropsService.get("fitness.statusCopy")` → DB config_props; parse JSON → title/subTitle        ← ➕ NEW
   4b. else `FITNESS_STATUS_COPY.get(status)` (static registry)        ← ➕ NEW
   4c. else blank
5. invoice fields `order.getInvoiceUrl()`/`getPaidInvoiceId()` set on the DTO (lines 831-832, unchanged — already wired)
6. DTO out via `ResponseUtilV2.getSuccessResponse` → HTTP 200 (unchanged)

### Boundaries crossed
- One extra config_props read (`ConfigPropsService.get`) per fitness details call (cheap; same as healthcheck's override path). No new external calls.

### Notes
- Verified `OrderServiceV3Test` 100/100 (JDK 17). `:common:test` flaky-fails intermittently (pre-existing, unrelated; passes in isolation). Invoice null on the sample order because it's INITIATED (unpaid), not a bug.

## 2026-09-07 — New endpoint: SKU purchasable-cities via catalog /mappings (fitness-service)
- **Project:** fitness-service
- **Trigger:** HTTP `GET /api/v1/products/{skuId}/cities?providerId=&page=&limit=` (app: cities where a specific plan is buyable)

### Call chain (in execution order)
1. `controller/FitnessProductController.cities(skuId, providerId, page, limit)`        ← ➕ NEW route
2. `service/FitnessProductService.listSkuCities(skuId, providerId, page, limit)`        ← ➕ NEW
3. `service/CatalogClient.listMappingCities(skuId, providerId, page, limit)` — previously unwired, now reached        ← 🔧 now-live
4. HTTP `GET https://catalog.qa.onsurity.org/api/v1/mappings?skuId=&providerId=&page=&limit=` → rows `mappingList[]{cityCode,...}`
5. map → distinct `cityCode`s (in order) → `CatalogPartnerCityPage.cityNames` + meta
6. `PaginationMapper.toPagination(meta)` → `PaginatedResponseDTO<String>` → `ResponseUtil.getSuccessResponse` → HTTP 200

### Boundaries crossed
- One catalog HTTP call per request; no cache, no Redis (this path is uncached, like `/partners/{id}/cities`).

### Notes
- Returns cityCodes (mappings rows have no cityName). Distinct-per-page vs meta.total caveat for multi-page SKUs. Verified: service+controller unit tests, full suite 716/716; catalog `/mappings?skuId=6a141aaf…&providerId=6a1419c4…` → 4 cities live. Fitness route not yet deployed to QA.

## 2026-09-07 — Order create: PG amount now wallet-adjusted before payments initiate (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `POST /order/api/v2/create` (app checkout) for an order with wallet applied

### Call chain (in execution order)
1. `OrderControllerV2` → `createOrderV2` (unchanged)
2. `OrderServiceV2.createOrderV2AndInitiatePayment` → save order + children, `saveOrderPaymentDetails` (PROMO/WALLET/PG rows — already wallet-correct, unchanged)
3. zero-payable guard: `totals.payable == 0` → bypass PG, direct SUCCESS confirmation (unchanged)
4. `initiatePaymentForOrder(orderRequest, order)`        ← 🔧 MODIFIED (passes wallet map)
   4a. `walletAppliedByChild(orderRequest, childOrders)` — appliedWallets → applicableItems → `resolveChildOrderIdForApplicableItem` → Map<childOrderId, walletAmt>        ← ➕ NEW
   4b. `buildChildPaymentDetails(children, subClientId, childClientId, walletByChild)` — per-child amount = total − promo − wallet, floor 0, drop zero lines        ← 🔧 MODIFIED
   4c. `buildPaymentInitiateRequest` — master amount = Σ child lines (now equals cart `finalPayableAmount`) (unchanged code, changed value)
5. `initiatePayment` → HTTP `POST https://payments…/payments/internal/api/v1/initiate-payment` (external; amount now wallet-net)
6. Wallet hold (separate, unchanged): `buildWalletOnHoldRequest` → HTTP `POST wallet…/api/v1/transactions/hold`

### Boundaries crossed
- No new external calls; the payments call's amount semantics change from promo-net to promo+wallet-net.

### Notes
- Compile-verified (JDK 17). No unit tests exist for this chain. QA verification pending: wallet DC order → payments parent txn amount == cart finalPayableAmount.

## 2026-09-07 — Fitness product listing: partner filter resolves partnerId→providerId via mappings (fitness-service)
- **Project:** fitness-service
- **Trigger:** HTTP `GET /api/v1/products?serviceMode=&city=&isPopular=&partnerId=&page=&limit=` (app browse; partner-filter chip was returning zero)

### Call chain (in execution order)
1. `controller/FitnessProductController` → `listProducts(...)` (unchanged)
2. `service/FitnessProductService.listProducts(...)`        ← 🔧 MODIFIED (filter pipeline reworked)
3. `commons/CityCodeResolver.resolve(city)` (unchanged; graceful-empty guard from earlier entry)
4. `fetchListing(criteria)` → `CatalogCacheService.getListing` (Redis) → on miss `CatalogClient.listFitness` → catalog `GET /api/v1/fitness` (unchanged). Criteria still omits isPopular/partnerId (catalog rejects them).
5. `applyPopularFilter(page, isPopular)` — client-side isPopular filter        ← ➕ NEW (split out of old `applyFitnessFilters`)
6. `applyPartnerFilter(page, partnerId)`        ← ➕ NEW (replaces the broken `partnerId.equals(providerId)` match)
   6a. for each **distinct** `providerId` on the page → `resolvePartnerId(skuId)` → `CatalogClient.findPartnerIdForSku(skuId)` → catalog `GET /api/v1/mappings?skuId=&page=1&limit=1` → read `mappingList[0].partnerId`        ← ➕ NEW external call
   6b. keep SKUs whose resolved owning partnerId equals the requested partnerId
7. `resolveWalletFlags` → `EligibilityService.walletEnabledBySku` (unchanged)
8. `FitnessListingMapper.toPage(filteredPage, walletBySku)` → `ResponseUtil.getSuccessResponse` → HTTP 200 (unchanged)

### Boundaries crossed
- New: 1 catalog HTTP call per **distinct** providerId on a cache-miss listing (deduped; a city serves ~1–2 providers). No new Redis/queue.
- Pagination meta still reflects the pre-filter catalog total (unchanged client-side-filter limitation).

### Notes
- Two RED→GREEN cycles. `CatalogClientTest` 26/26, `FitnessProductServiceTest` 35/35, full suite 714/714 (JDK per project). NOT smoke-tested on live QA — gateway/catalog was DNS-unreachable at implementation time.

## 2026-09-07 — Apollo reschedule now carries new slotId + ISO date (doctor-consultation-service)
- **Project:** doctor-consultation-service (branch `fix/apollo-booking-payload`)
- **Trigger:** HTTP reschedule request (app) for an Apollo-routed consultation

### Call chain (in execution order)
1. `BookingRescheduleService.java` → `rescheduleBooking()` — parses NewSlotDetails        ← 🔧 MODIFIED (+`.newSlotId(newSlot.getSlotId())`)
2. `RescheduleConsultationRequest` — partner-layer DTO        ← 🔧 MODIFIED (+newSlotId)
3. `HealthCheckPartnerFacade.rescheduleByType` → `AbstractPartnerGateway.reschedule()`        ← 🔧 MODIFIED (passes full request to adapter)
4. `PartnerAdapter.buildRescheduleRequest(request)` — default delegates to legacy 4-arg        ← ➕ NEW (other partners unaffected)
5. `ApolloAdapter` — rich override: appointmentId + slotId (tail of composite doctorId-date-apolloId) + "start-end" slotTime + ISO date        ← 🔧 MODIFIED
6. → external: Apollo UAT `POST /api/consultation/appointment/reschedule` — verified live: success
7. Slot listing side: `ApolloSlotItem`+capacity/bookingStatus → `ApolloResponseMapper.isAvailable()`        ← 🔧 MODIFIED (real availability for roster-backed slots)

### Boundaries crossed
- DC → Apollo UAT (HTTP). Note Apollo's per-endpoint date formats: booking dd-MM-yyyy, reschedule yyyy-MM-dd.

### Notes
- Live E2E post-fix: book 5928 → reschedule success → cancel success (no dangling UAT data).

## 2026-09-07 — Fitness partners listing: unmapped-city graceful-empty guard (fitness-service)
- **Project:** fitness-service
- **Trigger:** HTTP `GET /api/v1/partners?serviceMode=&city=&page=&limit=` (app browse; observed 400 for `city=Modinagar`)

### Call chain (in execution order)
1. `controller/FitnessPartnerController.java` → `list(serviceMode, city, page, limit)` (unchanged)
2. `service/FitnessProductService.java` → `listPartners(serviceMode, city, page, limit)`        ← 🔧 MODIFIED
3. `commons/CityCodeResolver.java` → `resolve(city)` — alias-map lookup; throws `ApiException(INVALID_REQUEST)` on miss (unchanged)
4a. **miss branch (NEW):** catch `ApiException` → build empty `CatalogPartnerPage` → `service/FitnessPartnerMapper.toPage(emptyPage)` → HTTP 200 empty page. Catalog + cache NOT touched.        ← ➕ NEW
4b. hit branch (unchanged): `fetchPartners` → `CatalogCacheService.getPartners` (Redis) → on miss `CatalogClient.listPartners` (catalog `GET /api/v1/partners`) → cache write → `FitnessPartnerMapper.toPage`
5. `util/ResponseUtil.getSuccessResponse` → HTTP 200 `{meta, data}` (unchanged)

### Boundaries crossed
- Miss branch: none (no Redis, no catalog HTTP) — returns before any I/O. Hit branch: Redis + catalog HTTP as before.
- Note: `listProducts` already had this guard (2026-09 products fix); `listPartnerCities` and the admin `invalidate*` paths still use strict `resolve()` by design.

### Notes
- Verified via `FitnessProductServiceTest` (31/31 pass); RED confirmed first (ApiException propagated), then GREEN.

## 2026-09-07 — Wallet status-query endpoint: wallet-action derivation added (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `GET /order/api/v2/order/{masterOrderId}/status` (wallet service polls to decide HOLD/CONSUME/RELEASE/REFUND)

### Call chain (in execution order)
1. `omsV2/controller/OrderControllerV2.java` → `getOrderStatus(orderId)` (unchanged from yesterday's entry)
2. `omsV2/service/OrderServiceV2.java` → `getOrderStatusByMasterOrderId(masterOrderId)`        ← 🔧 MODIFIED
3. `omsV2/repository/OrdersEntityV2Repository.findAllByMasterOrderId` → MySQL `oms.orders` (unchanged)
4. `omsV2/repository/OrderPaymentDetailsRepository.findByOrderIdAndPaymentType(orderId, WALLET)` → MySQL `oms.order_payment_details` (existing method, new call site)        ← ➕ NEW step
5. `OrderServiceV2.recommendWalletAction(rowStatus, order)` — per-row action from OrderPaymentDetailStatus × PaymentStatusV2 × terminal order statuses        ← ➕ NEW
6. Rollup: max-urgency item action → master `walletAction` (`WalletAction` enum, REFUND>RELEASE>CONSUME>HOLD>NONE)        ← ➕ NEW
7. DTO out via `ResponseUtilV2.getSuccessResponse` (unchanged)

### Boundaries crossed
- One extra MySQL read (order_payment_details) per poll; still no queue/cache/external HTTP. Push-side Kafka flows in `PaymentConfirmationOrderServiceV2` untouched — this is their read-only mirror.

### Notes
- Verified via `OrderServiceV2StatusQueryTest` (11/11 pass, JDK 17).

## 2026-09-06 — Wallet status-query endpoint (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `GET /order/api/v2/order/{masterOrderId}/status` (wallet service → OMS, service-to-service)

### Call chain (in execution order)
1. `omsV2/controller/OrderControllerV2.java` → `OrderControllerV2.getOrderStatus(orderId)` — path var = MOSHOW id, no userId        ← ➕ NEW
2. `omsV2/service/OrderServiceV2.java` → `OrderServiceV2.getOrderStatusByMasterOrderId(masterOrderId)`        ← ➕ NEW
3. `omsV2/repository/OrdersEntityV2Repository.java` → `findAllByMasterOrderId(masterOrderId)` → external: MySQL `oms.orders` (single row, unchanged existing query method)
4. null row → `ApiException(ApiError.INVALID_ORDER)` → `ApiExceptionHandlerV2.handleApiException` → HTTP 200, `meta.isSuccess=false`, `OMS_DB_ORD_4006` (existing handler, unchanged)
5. found → map entity → `OrderStatusQueryResponseDto` (statuses as enum names, amounts, txn id, payment date)        ← ➕ NEW
6. `omsV2/utils/ResponseUtilV2.getSuccessResponse(dto)` → HTTP 200 `{meta: OMS_2000, data}` (unchanged)

### Boundaries crossed
- wallet service → OMS (HTTP, new consumer); OMS → MySQL (existing read path). No child-order join, no cache, no queue.

### Notes
- Read-only endpoint; nothing existing modified except the two ➕ insertion points. Verified via `OrderServiceV2StatusQueryTest` (3/3 pass, JDK 17).

## 2026-09-06 — Booking-limit check now resolves user orders via OMS (healthcheck-service)
- **Project:** healthcheck-service (branch `feature/booking-limits-via-oms`)
- **Trigger:** HTTP `POST` create-booking (and reschedule) in healthcheck-service, for Redcliffe/Healthians partners

### Call chain (in execution order)
1. `OrderService.java` → `createBooking()` — after slot validation, before OMS order create (unchanged wiring)
2. `BookingLimitService.java` → `enforceLimit()` — partner-type gate via `PartnerGatewayRegistry`        ← 🔧 MODIFIED
3. `BookingLimitService.java` → `fetchUserOrderIds()` — `GET {oms}/order/api/v2/listing?userId&productType=HEALTHCHECK&page=1&limit=100`; fail-open on error/empty        ← ➕ NEW
4. → external: OMS HTTP (user's order ids)
5. `HcBookingRepository` → `countByOrderIdIn.../existsByOrderIdIn...` — partner + slot-day + slot-state filters, local MySQL        ← 🔧 MODIFIED (was userId-keyed)
6. On breach → `AbstractBadRequestException` (HC_BK_4291/4292) → user blocked before payment
7. ❌ REMOVED: `hc_booking.user_id` entity field + saveBooking stamp (DB column may remain; validate tolerates it)

### Boundaries crossed
- healthcheck-service → OMS (HTTP) added to the checkout hot path for the two limited partners only; other partners skip the call entirely.

### Notes
- Full booking history now visible to limits (pre-rollout rows included). OrderServiceTest/CartServiceTest failures are pre-existing on branch HEAD (verified identical with/without this change).

## 2026-09-06 — Wallet deduction double-count fix (DC assembler + OMS validation)
- **Project:** doctor-consultation-service + backend-wellness-oms (+ cart, wallet-service as external)
- **Trigger:** `POST /dc/api/v1/order/create` body `{cartId, billingAddressId}` (gateway → DC service)

### Call chain (in execution order)
1. `consultation/controller/OrderController.java` → `OrderController.createOrder()` — receives `{cartId}`, userId from token
2. `consultation/service/OrderService.java` → `OrderService.createOrderFromCart(cartId, userId)` — orchestrates build + forward
3. `consultation/service/CartService.java` → `CartService.buildCreateOrderRequest(cartId, userId)` — assembles the OMS request
4. → external: cart-service `GET get-all-items` (`CartService.fetchCartBooking`) — returns `CartBookingResponseDTO` (billSummary + eligibleWallets)
   - cart side: `cartV2/service/CartServiceV2.buildCompletedCartResponse()` sets `totalWalletDeduction = totalSubWalletDeduction = cart.getWalletAmount()` (both equal)
5. `consultation/service/CartService.java` → `CartService.mapTotals(bill)` — builds `OrderTotals.walletSavings`   ← 🔧 MODIFIED (was `sum(total, subTotal)` → now `total` only)
6. `consultation/service/CartService.java` → `CartService.mapAppliedWallets(eligibleWallets)` — `appliedWallets` (appliedAmount sums to the true 500)
7. → external: OMS `POST order create` (`orderServiceClient` / `omsCreateOrderPath`)
8. `omsV2/service/OrderServiceV2.java` → `OrderServiceV2.validateAppliedWallets(orderRequest)` — builds `WalletValidationRequest`   ← 🔧 MODIFIED (deduction/cartAmount/payable derived from appliedWallets + net bill)
9. → external: wallet-service `POST /api/v1/wallets/validate-wallets` (`WalletEligibilityService.validateAppliedWallets`) — check1 `Σ appliedAmount == totalWalletDeduction`, check2 `totalCartAmount − Σ == finalPayableAmount`
10. `omsV2/service/OrderServiceV2.java` → zero-payable branch: if `totals.payable == 0` → `paymentConfirmationMessageListener.handlePaymentConfirmation(SUCCESS,0)` else `initiatePaymentForOrder`

### Boundaries crossed
- gateway → DC service (sync HTTP) → cart-service (sync HTTP, fetch) → OMS (sync HTTP) → wallet-service (sync HTTP)

### Notes
- Root cause was step 5: `mapTotals` summed two fields the cart always sets to the same value (500+500=1000). Fixed at the source-of-forwarding (step 5); step 8 is defense-in-depth so OMS's wallet-validation request is internally consistent regardless of upstream.
- The cart (step 4) is NOT changed — its data is correct (redundant, not additive). Both fixes verified by build; not yet deployed/retried live.

## Entry format

```markdown
## YYYY-MM-DD — <short title of the change>
- **Project:** <repo>
- **Trigger:** <what starts this flow: HTTP endpoint, SQS/Kafka message, cron, CLI, UI action>

### Call chain (in execution order)
1. `File.java` → `ClassName.methodName()` — <what it does in one line>
2. `File.java` → `ClassName.methodName()` — ...        ← 🔧 MODIFIED
3. `OtherModule/File.java` → `Class.method()` — ...
4. → external: <DB table / API / queue / cache touched, if any>

Mark every step the current change touches with `← 🔧 MODIFIED` (and `← ➕ NEW` for steps
that didn't exist before, `← ❌ REMOVED` for deleted ones).

### Boundaries crossed
- <module → module, service → service, sync → async hops (e.g., publishes to SQS, consumed by X)>

### Notes
- <ordering guarantees, transactions, retries, error paths that diverge from the happy path>
```

Conventions:
- List steps in actual runtime order, not file order. If a step branches, indent the branch.
- Include the async hop explicitly — "publishes to topic X" and "consumer Y picks it up" are
  two separate steps, not one arrow.
- Verify the chain by reading the code, not from memory of similar services.

---

## 2026-09-06 — WALLET branch in v3 order details (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `GET /order/api/v3/order/{orderId}/details` for a WALLET order (app order-details screen after wallet purchase)

### Call chain (in execution order)
1. `controller/OrderControllerV3.java` → `getOrderDetails()` — delegates
2. `service/OrderServiceV3.java` → `getOrderDetailsV3()` — loads order, switches on ProductCategory        ← 🔧 MODIFIED (new WALLET case)
3. `enums/ProductCategory.java` → `from("WALLET")` — now resolves instead of throwing INVALID_REQUEST        ← 🔧 MODIFIED
4. `service/OrderServiceV3.java` → `getWalletOrderDetails()` — builds OrderResponseDto (status copy, billing via buildBilling→order_payment_details, walletDetails from child metadata)        ← ➕ NEW
5. `dto/response/OrderResponseDto.java` → `WalletDetailsDto` (walletId/walletCode/mobile)        ← ➕ NEW
6. → external: none new (reuses existing order + payment-details repositories)

### Boundaries crossed
- none new

### Notes
- Previously: OMS_REQ_001 "INVALID PARAMETER" for every WALLET order (ProductCategory.from threw). v2 `/details/{id}?productType=WALLET` was the only working read.
- Tests: 2 new in OrderServiceV3Test (TDD red→green); class 64/64. Full suite 1114 tests, 21 failures — all pre-existing (stash-verified: identical without this change). Build requires JDK 17 (repo sourceCompatibility 17; default JDK 25 breaks Gradle 8.7 toolchain).

## 2026-09-06 — HC booking-limit enforcement flow (healthcheck-backend-service, feature/partner-booking-limits)
- **Project:** healthcheck-backend-service
- **Trigger:** `POST /api/v1/healthcheck/create` (also createBookingFromCart) and `POST /api/v1/healthcheck/reschedule`

### Call chain (in execution order)
1. `OrderService.java` → `createBooking()` — validateSlotAvailability, then limit gate ← 🔧 MODIFIED
2. `BookingLimitService.java` → `enforceLimit(userId, partnerId, slotStart)` ← ➕ NEW
3. `PartnerGatewayRegistry.getProviderTypeByPartnerId()` — catalog partner name → ProviderType (fail-open on error)
4. REDCLIFF → `HcBookingRepository.countByUserIdAndPartnerIdAndSlotStartTimeBetweenAndSlotStateNotIn` (slot-day window, HOLD/CANCELLED/FAILED excluded) → ≥ cap → throw HC_BK_4291 ← ➕ NEW
5. HEALTHIAN → `HcBookingRepository.existsByUserIdAndPartnerIdAndSlotStateIn` (CONFIRMED/PENDING_CONFIRMATION/RESCHEDULED/RESCHEDULE_REQUESTED) → exists → throw HC_BK_4292 ← ➕ NEW
6. (pass) `OrderService.createOrderInOms()` → external: OMS create → `saveBooking()` now persists `user_id` ← 🔧 MODIFIED
7. Reschedule: `OrderService.rescheduleOrder()` → `BookingLimitService.enforceLimitForReschedule()` — REDCLIFF only, own order excluded (`...AndOrderIdNot`) ← 🔧 MODIFIED/➕ NEW
8. Lock release (async): partner webhooks — e.g. `HealthianCallbackHandler` flips slot_state → COMPLETED (report) / CANCELLED — frees the Healthians active-lock (pre-existing, unchanged)

### Boundaries crossed
- HC service → catalog (partner name via cached registry lookup); HC DB `hc_booking` (+ new `user_id` column, MIGRATION REQUIRED before deploy: ddl-auto=validate)

### Notes
- Limit check runs BEFORE the OMS order exists — user is blocked pre-payment; no cleanup needed on block.
- Legacy hc_booking rows (null user_id) are not counted; enforcement is forward-only.

## 2026-09-05 — Chief complaint submit flow (doctor-consultation-service + backend-wellness-oms)
- **Project:** doctor-consultation-service + backend-wellness-oms
- **Trigger:** HTTP `POST /api/v1/order/{orderId}/chief-complaint` (app), body `{"chiefComplaint": "..."}`; read side `GET /order/api/v3/order/{orderId}/details`

### Call chain (in execution order)
1. `OrderController.java` (DC) → `submitChiefComplaint()` — validates body (@NotBlank, @Size 1000) ← ➕ NEW
2. `ChiefComplaintService.java` (DC) → `submit()` — booking lookup + owner check, persists `meetInfo.chiefComplaint`, saves booking ← ➕ NEW
3. `ChiefComplaintService.forwardToPartner()` — resolves provider (`DoctorIntegrationResolver.resolveBookingProvider`); ONCARE only ← ➕ NEW
4. `ConsultationPartnerFacade.forwardChiefComplaintByType()` → registry → `ResilientGatewayDecorator.forwardChiefComplaint()` (retry/CB) → `OncareGateway.forwardChiefComplaint()` ← ➕ NEW
5. → external: `POST {oncare}/v1/partner/bookings/{booking_ref}/chief-complaint` body `{"chief_complaint": ...}` (shared Bearer)
6. `ChiefComplaintService.pushToOms()` — reads current OMS status (`OmsClient.fetchOrderDetails`), then `OmsClient.updateOrderStatus` with status echoed + FULL consultationDetails (link/pin/complaint from meetInfo) ← ➕ NEW
7. → external: `POST orders.qa/order/api/v2/update/status` → OMS merges `metadata.consultationDetails` (wholesale per top-level key)
8. Read: `OrderServiceV3.buildConsultationDetails` (OMS) — now maps `chiefComplaint` into `ConsultationDetailsDto` ← 🔧 MODIFIED
9. Async guard: `OncareCallbackHandler.buildConsultationDetails` (DC) — includes chiefComplaint from meetInfo on every webhook push so callbacks don't wipe it ← 🔧 MODIFIED

### Boundaries crossed
- DC → Oncare partner API (new endpoint, resilience-wrapped); DC → OMS HTTP; app → DC HTTP

### Notes
- Persist-first ordering: partner/OMS failures never lose the complaint; `forwardedToPartner` in the API response reflects the Oncare outcome.
- OMS rejects null status (`validateOrderStatus`) and replaces `metadata.consultationDetails` wholesale — both constraints shape steps 6/9.
- No partner re-forward if booking_ref was absent at submit time (logged WARN).

## 2026-09-04 — Prescription URL: Oncare callback → child_orders.report_url → v3 details prescriptionUrl (backend-wellness-oms)
- **Project:** backend-wellness-oms (DC service unchanged — it already sends the data)
- **Trigger:** Oncare webhook `POST /api/v2/callback/oncare` with `event_type=prescription.uploaded` (carries `data.pdf_url`); read side triggered by app `GET /order/api/v3/order/{orderId}/details`

### Call chain (in execution order)

Write path (prescription arrives):
1. `OncareCallbackHandler.java` (DC) → `process()` — resolves booking, stores pdf_url in `meetInfo.prescriptionLink`
2. `OncareCallbackHandler.java` (DC) → `pushToOms()` → `buildUpdateItems()` — one item per OMS child line with `reportUrls=[pdf_url]` (already existed, was being dropped by OMS)
3. → external: HTTP `POST orders.qa/order/api/v2/update/status`
4. `UpdateOrderStatusRequestDto.java` (OMS) → `OrderStatusItem` — now deserializes `reportUrls` (list) + `report` alias; `resolvedReportUrl()` picks singular, else first non-blank of list ← 🔧 MODIFIED (was: only `reportUrl`, DC's array silently ignored)
5. `OrderServiceV2.java` (OMS) → `updateOrders()` — `child.setReportUrl(item.resolvedReportUrl())` ← 🔧 MODIFIED (both apply sites)
6. `OrderServiceV2.java` (OMS) → `applyItemUpdatesToChildOrdersForAudit()` — same resolution for the audit snapshot ← 🔧 MODIFIED
7. → external: DB `child_orders.report_url` (+ `child_orders_audit`)

Read path (details API):
1. `OrderControllerV3` (OMS) → v3 details → `OrderServiceV3.getDoctorOrderDetails(order)`
2. `OrderServiceV3.java` → `firstReportUrl(children)` — first non-blank `child_orders.report_url` ← ➕ NEW
3. `DoctorOrderDetailsResponseDto.java` → new top-level `prescriptionUrl` field ← ➕ NEW

### Boundaries crossed
- DC service → OMS over HTTP (`/order/api/v2/update/status`) — the contract gap fixed here
- OMS → PostgreSQL `child_orders.report_url` (256-char column, pre-existing)

### Notes
- Listing (`OrderServiceV2.populateDcFieldsForMaster`) already exposed `prescriptionUrl` from the same column; details now matches it.
- Terminal-status guard in the DC handler explicitly lets `prescription.uploaded` through on FULFILLED bookings, so late prescriptions still persist.
- `resolvedReportUrl()` returns null when nothing sent → existing report_url is never blanked (guarded by `!= null` at both apply sites).

## 2026-09-04 — Instant-consult doctor details → OMS metadata (doctor-consultation-service + backend-wellness-oms)
- **Project:** doctor-consultation-service + backend-wellness-oms
- **Trigger:** Oncare webhook `POST /api/v2/callback/oncare` (booking.confirmed) carrying the allocated doctor

### Call chain (in execution order)
1. `OncareCallbackHandler.process()` → `applyDoctorAndPrescription()` — stores doctor fullName/specialty into `booking.meet_info` (existing)
2. `OncareCallbackHandler.pushToOms()` → `buildDoctorMetadata(booking)` — builds `metadata.doctorDetails{doctorName, speciality}` from meetInfo   ← ➕ NEW
3. → external (sync HTTP): `POST orders.qa/order/api/v2/update/status` with `metadata.doctorDetails`
4. `OrderServiceV2.collectIncomingMetadata()` → `mergeOrderMetadata()` — persists `orders.metadata.doctorDetails` (existing merge)
5. (read path) `GET /order/api/v3/order/{id}/details` → `OrderServiceV3.getDoctorOrderDetails()` — builds doctorDetails: catalog `globalSkuService.fetchDoctorProfile(skuId)` first, else `metadataDoctorField(metadata, ...)`   ← 🔧 MODIFIED

### Notes
- Instant sku is generic `instant_dc_sku` → no catalog doctor profile, hence the metadata fallback. Image stays null (partner sends no photo). Doctor is only known after allocation, so pre-confirm reads are null by nature.

## 2026-09-04 — Partner-confirmation meeting link → OMS metadata (doctor-consultation-service + backend-wellness-oms)
- **Project:** doctor-consultation-service + backend-wellness-oms
- **Trigger:** Oncare webhook `POST /api/v2/callback/oncare` eventType=booking.confirmed (partner confirmation)

### Call chain (in execution order)
1. `OncareCallbackHandler.process()` — resolves booking, applies doctor/prescription, saves slotState=CONFIRMED
2. `OncareCallbackHandler.pushToOms()` — builds OMS update                              ← 🔧 MODIFIED (now attaches consultationDetails)
3. `OncareCallbackHandler.buildConsultationDetails(booking)` — meet_url→videoConsultationLink, user_pin→pin, dial_in_number→integrationNumber from `booking.meet_info`   ← ➕ NEW
4. → external (sync HTTP): `POST orders.qa/order/api/v2/update/status` with `consultationDetails`
5. `OrderControllerV2` → `OrderServiceV2.updateOrderStatusV2()` → `updateMasterOrder()`
6. `OrderServiceV2.collectIncomingMetadata()` — folds `consultationDetails` into incoming metadata   ← 🔧 MODIFIED
7. `OrderServiceV2.mergeOrderMetadata()` — overlays onto existing `orders.metadata` (preserves other keys), persists
8. → DB: `orders.metadata` now carries `consultationDetails.videoConsultationLink`
9. (read path) `GET /order/api/v3/order/{id}/details` → `OrderServiceV3.getDoctorOrderDetails()` → `buildConsultationDetails()` reads `metadata.consultationDetails` → returns videoConsultationLink

### Boundaries crossed
- doctor-consultation-service → OMS order service (sync HTTP)
- write path (callback) and read path (details API) are separate requests sharing `orders.metadata`

### Notes
- Idempotent: NON_NULL on both DTOs means a confirmation without a link never blanks a stored one; `mergeOrderMetadata` preserves existing keys, so the confirm-time write already survived the later status-only callback — the callback push just re-asserts it.

## 2026-09-04 — Instant-consult GMeet link creation (doctor-consultation-service)
- **Project:** doctor-consultation-service
- **Trigger:** HTTP `POST /api/v1/order/confirm` for an Oncare instant **video** consult

### Call chain (in execution order)
1. `OrderController` → `OrderService.confirmBooking()` — entry; resolves booking + provider
2. `OrderService.confirmBooking()` — computes `needsMeetLink` (true for Oncare video)
3. `OrderService.createGMeetLink(booking)` — builds `CreateMeetingRequestDTO`      ← 🔧 MODIFIED (default start=now(UTC), end=now+1h when booking slot times null)
4. → external: `POST {gmeet.base-url}/api/gmeet/meetings` (chatbot GMeet API) — returns `meet_url`/`meeting_code`/`meet_pin` on 200; was 400 `OSPEC_4094` when start/end null
5. `OrderService` — stores `meet_url` etc. into `booking.meetInfo` (`MEET_INFO_KEY_URL`)
6. `OrderService.buildOmsConsultationDetails(meetInfo)` → `omsClient.updateOrderStatus()` — pushes `consultationDetails.videoConsultationLink` to OMS
7. → external: `POST orders.qa/order/api/v2/update/status` — OMS persists link into `orders.metadata`
8. (async, later) Oncare `booking.confirmed` webhook → `OncareCallbackHandler` flips status to CONFIRMED (status-only; does not carry the link)

### Boundaries crossed
- doctor-consultation-service → chatbot GMeet API (sync HTTP)
- doctor-consultation-service → OMS order service (sync HTTP)
- Oncare → doctor-consultation-service (async webhook, separate later step)

### Notes
- GMeet is a soft dependency: `createGMeetLink` catches failure and returns null, so confirm still succeeds — which is why the null link went unnoticed (only a WARN). The fix ensures instant consults send a valid interval so the link is actually minted.

## 2026-09-03 — Downstream-confirm failure now marks order/children pending (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `fix/downstream-confirm-failure-pending`)
- **Trigger:** Kafka `payment_to_oms_status` SUCCESS whose post-payment downstream confirm (DC/healthcheck/fitness) fails

### Call chain (in execution order)
1. `KafkaPaymentStatusConsumer.consume()` → `PaymentStatusNotificationListener.handle()` → `handleSteadyState()` (child→master normalization)
2. `PaymentConfirmationMessageListener.handlePaymentConfirmation()` → `PaymentConfirmationOrderServiceV2.updateOrderPaymentStatus()` — commits payment_status=SUCCESS (own transaction)
3. `PaymentConfirmationMessageListener.triggerDownstreamServiceEvent()` — POST product confirm URL        ← 🔧 MODIFIED (response now checked)
   - → external: HTTP `hc.qa…/api/v1/healthcheck/confirm` or `dc.qa…/api/v1/order/confirm` etc.
4. Non-2xx or exception → `markOrderPendingConfirmation()`        ← ➕ NEW
   - → external: DB `oms.orders` UPDATE status=PENDING_CONFIRMATION (JPA save); `oms.child_orders` UPDATE status/partner_status=PENDING (`UPDATE_CHILD_ORDERS_STATUS_BY_MASTER_ORDER_ID` via JdbcTemplate — previously-dead helper now wired)
5. 2xx → unchanged INFO log; Zoho ticket creation follows either way

### Boundaries crossed
- payments → OMS (Kafka); OMS → product service (HTTP confirm); OMS → DB (orders + child_orders)

### Notes
- Marking is best-effort (own try/catch) — never fails payment processing; audit tables capture the transition.
- Error log now carries downstream status + response body (previously an INFO "sent" even on 400).

## 2026-09-03 — Oncare callback relay: legacy consultation → new DC for unknown bookings (backend-wellness-consultation)
- **Project:** backend-wellness-consultation (branch `prod-eks`)
- **Trigger:** Oncare webhook `POST /api/v2/callback/oncare` (single webhook for ALL bookings) arriving at the LEGACY service for a booking created by the NEW doctor-consultation-service

### Call chain (in execution order)
1. `CallbackV2Controller.java` → `CallbackV2Controller.handleOncareCallback()` — parses `OncareCallbackRequest`
2. `CallbackV2Service.java` → `CallbackV2Service.processOncareCallback()` — resolves the order        ← 🔧 MODIFIED (miss no longer throws)
3. `CallbackV2Service.resolveOncareOrder()` — DB `orders` by orderId (=partner_booking_id), then by transactionId (=booking_id) → both miss for MOSHOW-… bookings
4. `CallbackV2Service.forwardOncareCallbackToNewDc()` — relays the parsed request        ← ➕ NEW
   - → external: HTTP POST `{newdc-base-url}/api/v2/callback/oncare` (QA: dc.qa.onsurity.org)
5. NEW doctor-consultation-service: `CallbackController` → `OncareCallbackHandler.process()` → `pushToOms` → OMS `POST /order/api/v2/update/status` → orders CONFIRMED etc.

### Boundaries crossed
- Oncare → legacy consultation (webhook), legacy → new DC (HTTP relay), new DC → OMS (status update)

### Notes
- Blank `newdc-base-url` (default; prod currently) = legacy reject behavior unchanged.
- Relay failure (non-2xx/exception) throws → controller returns failure → Oncare retries; success returns 200 with NO local callback record (foreign booking leaves no trace in legacy `medibuddy_callback`).
- Local-order path is untouched — resolution order and all event handling identical.

## 2026-09-03 — Instant confirm: specialty ID normalized to code before partner routing (doctor-consultation-service)
- **Project:** doctor-consultation-service (branch `on-prem-qa`)
- **Trigger:** OMS payment-SUCCESS downstream event → `POST /api/v1/order/confirm` for an instant booking (also: instant doctor-listing flow via `resolveForProvider`)

### Call chain (in execution order)
1. OMS `PaymentConfirmationMessageListener.triggerDownstreamServiceEvent` — POSTs DownstreamServiceEvent (specialityId from order metadata = internal specialty ID) to DC
2. `OrderController` → `POST /api/v1/order/confirm` — builds `ConfirmBookingRequest` (specialtyId = the ID)
3. `OrderService.java` → `OrderService.confirmBooking()` → `doConfirmBooking()` — instant branch calls the router
4. `InstantProviderRouter.java` → `InstantProviderRouter.resolve(specialtyCode, now)`        ← 🔧 MODIFIED (now normalizes first)
5. `InstantProviderRouter.java` → `InstantProviderRouter.toSpecialtyCode()` — cached-specialties lookup: ID → code, pass-through otherwise        ← ➕ NEW
   - → external: Redis cached `GlobalSkuCacheService.getSpecialties()` (catalog `/api/v1/specialties` on cache miss)
6. `InstantProviderRouter.eligiblePartners()` — matches CODE against catalog partner-specialty-mappings + operating window → priority pick (`instant.consultation.providers`)
7. `OrderService.doConfirmBooking` — sets `request.partnerId` from the route → partner gateway `book()` (Oncare/Practo/LetsDoc/Zoho)
8. Partner books → DC calls OMS `POST /order/api/v2/update/status` → orders.status CONFIRMED

### Boundaries crossed
- OMS → DC (HTTP downstream confirm), DC → catalog (cache-aside via Redis), DC → partner API, DC → OMS (status update)

### Notes
- `resolveForProvider` (instant listing) gets the same normalization — both entry points share `toSpecialtyCode`.
- Failure mode fixed: ID-vs-code mismatch → 0 eligible → fallback provider (PRACTO) with NO partnerId → PractoGateway 400 → OMS logs "sent" anyway → order stuck INITIATED (MOSHOW-1069038).
- Pre-existing on-prem-qa test failures: 61/1600 at HEAD de2db81 (verified via stash-run-unstash); change adds 0 new failures.

## 2026-09-03 — Child-order id in payment-status message resolved to master order (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `on-prem-qa`)
- **Trigger:** Kafka message on `payment_to_oms_status` whose `paymentStatusResponseList[].clientTransactionId` carries a CHILD order id (e.g. `COSHOW-1068972`) instead of the master order id

### Call chain (in execution order)
1. `KafkaPaymentStatusConsumer.java` → `KafkaPaymentStatusConsumer.consume()` — deserializes `PaymentStatusNotificationDto` from `payment_to_oms_status`
2. `PaymentStatusNotificationListener.java` → `PaymentStatusNotificationListener.handle()` — fans out per item, isolating failures
3. `PaymentStatusNotificationListener.java` → `PaymentStatusNotificationListener.processItem()` — parses `ClientPaymentStatus`, routes by status        ← 🔧 MODIFIED (now calls step 4 first)
4. `PaymentStatusNotificationListener.java` → `PaymentStatusNotificationListener.normalizeToMasterOrderId()` — master-id lookup; on miss, child→parent resolution, rewrites item        ← ➕ NEW
   - → external: DB `oms.orders` (SELECT by master_order_id), `oms.child_orders` JOIN FETCH `oms.orders` (SELECT by child_order_id)
5. Branch SUCCESS/FAILED/PENDING: `PaymentStatusNotificationListener.handleSteadyState()` → `PaymentConfirmationMessageListener.handlePaymentConfirmation()` → `PaymentConfirmationOrderServiceV2.updateOrderPaymentStatus()` — updates `oms.orders.payment_status`, PG `oms.order_payment_details`, wallet consume/release Kafka events, coupon state; on SUCCESS triggers downstream product HTTP confirm
6. Branch AUTO_CANCELLED: `handleAutoCancelled()` → FAILED release flow (same service as step 5)
7. Branch AUTO_REFUND_*: `handleAutoRefund()` — updates `oms.orders.payment_status` + PG detail rows directly

### Boundaries crossed
- payments-service → OMS (Kafka `payment_to_oms_status`)
- OMS → product service (HTTP downstream confirm on SUCCESS, e.g. DC booking-confirm)
- OMS → wallet service (Kafka `oms_to_wallet_status` consume/release events)

### Notes
- Resolution is one extra SELECT when the id is already a master id; unresolvable ids pass through unchanged so existing "No order found" warns still fire.
- Caveat: for multi-child orders, a child-scoped SUCCESS now flips the MASTER `payment_status` (existing flow semantics, unchanged by this fix — flagged to Aakarsh).

## 2026-09-03 — Wallet top-up payment success → Kafka event to wallet service (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `feature/wallet-order-item-metadata`)
- **Trigger:** Kafka `payment_to_oms_status` message (payment confirmation) for an order with productType=WALLET

### Call chain (in execution order)
1. `PaymentConfirmationMessageListener.java` → Kafka listener → `processPaymentConfirmation()` — parses confirmation, loads order
2. `PaymentConfirmationOrderServiceV2.java` → `updateOrderPaymentStatus()` — marks order paid (unchanged)
3. `PaymentConfirmationMessageListener.java` → `triggerDownstreamServiceEvent()` — loads child orders        ← 🔧 MODIFIED (WALLET branch: skip HTTP callback, delegate to step 4, return)
4. `PaymentConfirmationOrderServiceV2.java` → `publishWalletPurchaseEvent(order, childMetadata)` — parses walletCode/issuanceId from child_orders.metadata, builds WALLET_PURCHASE_SUCCESS envelope        ← ➕ NEW
5. `KafkaProducerService.java` → `publish(oms_to_wallet_status, json)` — async hop
6. → external: Kafka topic `oms_to_wallet_status`; consumed by wallet-service (credits the wallet / activates issuance)
7. Non-WALLET products: unchanged — `AppUtil.getDownStreamServiceUrl()` → `httpUtils.post(downstreamEvent)`

### Boundaries crossed
- payments → OMS (Kafka, existing) → wallet-service (Kafka, NEW event type on existing topic `oms_to_wallet_status`)
- Data dependency: walletCode/issuanceId must be present in wallet's create-order item metaData (persisted via `CartItemMetaData` — same-branch change)

### Notes
- Publish failures are logged and swallowed — payment processing never fails on this event.

## 2026-09-03 — Wallet item metaData now reaches child_orders.metadata (backend-wellness-oms)
- **Project:** backend-wellness-oms (branch `feature/wallet-order-item-metadata`)
- **Trigger:** HTTP `POST /order/api/v2/create` from wallet-service (productId=WALLET, item metaData `{walletId, walletCode}`)

### Call chain (in execution order)
1. `OrderControllerV2.java` → `createOrderV2()` — deserializes body into `PlaceOrderV2RequestDto`
2. `PlaceOrderV2RequestDto.java` → `CartItemMetaData` — typed item metaData; previously dropped unknown wallet keys (`ignoreUnknown=true`)        ← 🔧 MODIFIED (+`walletId`, `walletCode` fields)
3. `OrderServiceV2.java` → `createOrderV2()` → `buildChildOrderEntity()` (:4340) — converts item metaData to Map, stamps `mobile`, serializes to JSON (unchanged; now receives the wallet keys)
4. → external: MySQL `child_orders.metadata` (JSON column) — wallet keys persisted
5. Downstream readers of child_orders.metadata (fulfillment/ops) can now resolve which wallet to credit

### Boundaries crossed
- wallet-service → OMS (HTTP): request contract now round-trips walletId/walletCode instead of silently discarding them.

### Notes
- No service-layer change was needed; persistence path already existed for fitness `memberDetails`.

## 2026-09-02 — Circuit-breaker recovery for partner calls (doctor-consultation-service)
- **Project:** doctor-consultation-service
- **Trigger:** any partner-backed endpoint (e.g. POST /api/v1/slots) after a partner has been failing

### Call chain (in execution order)
1. `service/DoctorService.java` / `SlotService` → `PartnerGatewayRegistry.getByProviderType()` — pre-checks `gateway.isAvailable()`
2. `service/partner/resilience/ResilientCall.java` → `isAvailable()` — bare `circuitBreaker.getState()` read (unchanged)
3. `service/partner/resilience/ResilienceFactory.java` → `circuitBreaker()` — breaker config        ← 🔧 MODIFIED (automaticTransitionFromOpenToHalfOpenEnabled=true)
4. resilience4j internal scheduler — flips OPEN→HALF_OPEN after waitDurationInOpenState (30s), so step 2's pre-check passes again and trial calls flow through `ResilientCall.execute()`

### Boundaries crossed
- none — config-only change inside the resilience layer; applies to all partners (ONCARE/APOLLO/PRACTO/LETSDOC)

### Notes
- Incident context: fake test-doctor vendor ids (test-vendor-gp-000x) made Oncare 500 → breaker opened at 10:44Z and never recovered; cleared by Portainer force-restart. Test mappings deactivated in catalog (toggle endpoint — one PATCH per flip, no body).
- Tests: 2 new in ResilienceFactoryTest (TDD red→green): config flag asserted + behavioral OPEN→HALF_OPEN recovery with no calls. Full suite 1600 tests, 61 failures — same pre-existing a324614 set, zero new.

## 2026-09-02 — fitness-service camelizes catalog content on details + listing paths
- **Project:** fitness-service (branch `fix/fitness-content-camelcase`)
- **Trigger:** HTTP `GET /api/v1/products/{skuId}` (details) and `GET /api/v1/products` (listing) on fitness.qa

### Call chain (in execution order)
1. `FitnessProductController.java` → `details()` / `list()`
2. `FitnessProductService.java` → `getProduct()` — Redis cache (`catalog:details:*`) hit, else `CatalogClient.findFitnessDetails()` → catalog `GET /api/v1/fitness/{skuId}/details`, then cache write
3. `FitnessProductService.java` → `getProductForMember()` — wallet flag + chips/coverImage layering        ← 🔧 MODIFIED (now also `fitness.setContent(ContentKeyUtil.camelizeKeys(content))`)
4. `util/ContentKeyUtil.java` → `camelizeKeys()` — recursive snake→camel key normalization, idempotent        ← ➕ NEW
5. Listing branch: `FitnessProductService.listProducts()` → `FitnessListingMapper.toPage()` → `extractHighlights()` — card bullets from content        ← 🔧 MODIFIED (normalizes content first; looks up `whatYouWillGet`/`sectionType` instead of snake_case)
6. → external: Redis (fitness cache), catalog-service HTTP

### Boundaries crossed
- catalog-service → fitness-service → app: app now always receives camelCase `fitness.content` keys regardless of stored doc shape (old snake_case docs, new camelCase docs, stale cached entries).

### Notes
- Conversion sits AFTER the cache read, so stale snake_case cache entries are normalized too; no cache flush needed for the contract change.

## 2026-09-02 — Fitness content keys camelCase at bulk-create (supersedes read-path version)
- **Project:** catalog-service
- **Trigger:** Bulk SKU upload (fitness rows) — POST bulk-upload endpoint → SKU + Fitness detail creation

### Call chain (in execution order)
1. bulk-upload route/controller → bulk SKU processing in `src/services/sku.service.ts`
2. `src/services/sku.service.ts` → `buildFitnessSku()` — assembles `detail.content` from pipe-delimited columns        ← 🔧 MODIFIED (keys now `whatYouWillGet`/`sectionTitle`/`sectionType`/`workoutCategories`/`howItWorks`/`termsAndConditions`)
3. → external: MongoDB `fitness_plans.content` (stored with camelCase keys for new SKUs)
4. Read path unchanged: `fitness.service.ts` `mapFitnessToResponse()` passes `content` through verbatim → fitness-service (Java) → app

### Boundaries crossed
- catalog-service → fitness-service → app: NEW fitness SKUs now serve camelCase content keys; EXISTING docs still serve snake_case until migrated/re-authored — mixed contract during transition.

### Notes
- Earlier same-day read-path `camelizeKeys()` change was reverted; see decisions.md.

## 2026-09-02 — VACCINATION support in v3 order details (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `GET /order/api/v3/order/{orderId}/details` (app order-detail screen; routed via gateway.qa `order/`)

### Call chain (in execution order)
1. `controller/OrderControllerV3.java` → `OrderControllerV3.getOrderDetails()` — path var orderId, delegates
2. `service/OrderServiceV3.java` → `OrderServiceV3.getOrderDetailsV3()` — loads order, dispatches on `ProductCategory.from(order.productType)`        ← 🔧 MODIFIED (new VACCINATION switch arm)
3. `enums/ProductCategory.java` → `ProductCategory.from()` — maps productType → category; previously threw OMS_REQ_001 for VACCINATION        ← 🔧 MODIFIED (+VACCINATION constant)
4. `service/OrderServiceV3.java` → `OrderServiceV3.getVaccinationOrderDetails()` — builds health-check-shaped OrderResponseDto        ← ➕ NEW
5. `service/ProfileService.java` → `ProfileService.getProfile()` — member names/relations → external: identity profile API
6. `service/OrderServiceV3.java` → `OrderServiceV3.buildMemberItems(children, profile, this::buildVaccinationTest)` — grouping by memberId        ← 🔧 MODIFIED (Function<Child,TestDto> overload; existing callers unchanged via delegating overload)
7. `service/OrderServiceV3.java` → `OrderServiceV3.buildVaccinationTest()` → `fetchSku()` — vaccine name → external: catalog `GET /api/v1/skus/{skuId}` (null-safe, degrades to null name)        ← ➕ NEW
8. `service/OrderServiceV3.java` → `buildRating(order, "VACCINATION")` → external: order_rating / rating_config tables
9. (if cancellable) `service/ConfigPropsService.java` → `get("vaccination.cancellationdetails")` → external: config_props table        ← 🔧 MODIFIED (new key in OrderConstant)

### Boundaries crossed
- OMS → identity service (profile fetch, sync HTTP)
- OMS → catalog service (SKU lookup, sync HTTP, per distinct skuId)
- OMS → Postgres (orders/child_orders via JPA load in step 2; rating + config_props reads)

### Notes
- `fetchSku` swallows failures → catalog outage degrades to null vaccine names, request still succeeds.
- No change to DOCTOR/HEALTH_CHECK/FITNESS/DENTAL arms; `OpsService` uses `fromOrNull` + `==` checks, so new enum constant falls through to its generic branch (no behavior change).
- Missing `vaccination.cancellationdetails` config row → cancellationDetails null (same degradation as health check).


## 2026-09-01 — Instant-audio add-to-cart PHONE binding (doctor-consultation-service)
- **Project:** doctor-consultation-service
- **Trigger:** HTTP `POST /api/v1/cart/add-to-cart` (instant audio: body has `consultationMode:"PHONE"`, `isInstant:true`)

### Call chain (in execution order)
1. Spring web message conversion (Jackson 3 / tools.jackson) → binds body to `dto/cart/AddToCartRequest`
2. `enums/ConsultType.java` → `ConsultType.fromJson()` — case-insensitive, PHONE→AUDIO        ← ➕ NEW (@JsonCreator)
3. on bad value: Jackson 3 `ValueInstantiationException` → Spring `HttpMessageNotReadableException`
4. `exception/GlobalExceptionHandler.java` → `handleHttpMessageNotReadable()` — friendly field/value/allowed-values 400 for Jackson 2 AND 3 enum failures        ← 🔧 MODIFIED
5. `exception/GlobalExceptionHandler.java` → `fieldPath3()` / `enumValueFromRootCause()`        ← ➕ NEW
6. happy path continues unchanged: `CartController.addToCart()` → `CartService.addToCart()` → cart-service

### Boundaries crossed
- none new — change is at JSON binding/exception-mapping layer

### Notes
- Key discovery: web-layer deserialization runs Jackson 3 (`tools.jackson`), so the pre-existing Jackson 2 enum-error branch never fired on real requests.
- HEAD (a324614) had left the test suite uncompilable (getSymptoms signature change); repaired mechanically (mode="ONLINE" arg). Full suite now runs: 1598 tests, 61 failures — all in a324614-affected areas (GlobalSkuCacheServiceTest, SpecialityDTOServiceTest, BookingCancellationServiceTest, UserDocumentControllerTest, CartServiceCoverageTest), none in classes this change touches.
- Tests: ConsultTypeJsonTest (3, TDD red→green) + GlobalExceptionHandlerTest.EnumCreatorBindingTests (1, red→green); handler suite 37/37.

## 2026-09-01 — Booking-summary contact number fallback (healthcheck)
- **Project:** healthcheck-backend-service
- **Trigger:** HTTP `GET /api/v1/cart/booking-summary?lite=false` (gateway `/hc/...`)

### Call chain (in execution order)
1. `controller/CartController.java` → `CartController.getBookingSummary()` — delegates by lite flag
2. `service/CartService.java` → `CartService.getBookingSummary()` — cart-service GET, slot validation        ← 🔧 MODIFIED (fetches identity profile once via fetchProfileSafely)
3. `service/ProfileService.java` → `ProfileService.getProfile()` — identity `GET /api/v1/profiles/{userId}` (was called inside fetchMemberInfo; now hoisted)
4. `service/CartService.java` → `CartService.buildBookingSummaryView()` — maps cart → view        ← 🔧 MODIFIED (phoneNumber = resolvePhoneNumber(cartPhone, profile); memberInfo built from same profile)
5. `service/CartService.java` → `CartService.resolvePhoneNumber()` — cart phone wins, else first active identity mobile        ← ➕ NEW
6. → external: cart-service `GET /cart/api/v2/user/{userId}/product/HEALTH_CHECK`; identity-service `GET /api/v1/profiles/{userId}` (both pre-existing calls, count unchanged: profile now fetched once instead of once-inside-fetchMemberInfo)

### Boundaries crossed
- healthcheck-backend-service → cart-service (unchanged), → identity-service (unchanged endpoint, hoisted call site)

### Notes
- `getBookingSummaryLite` untouched (delegates to fetchMemberInfo → same profile path; lite response has no phoneNumber field).
- Tests: 2 new CartServiceTest cases (TDD red→green: fallback + cart-phone-wins). Full suite 770 tests, 5 failures — all pre-existing (stash-verified earlier today).

## 2026-09-01 — Pre-provider cart price stamping (healthcheck add-to-cart)
- **Project:** healthcheck-backend-service
- **Trigger:** HTTP `POST /api/v1/cart/add-to-cart` / `PUT /api/v1/cart/update` (gateway path `/hc/...`)

### Call chain (in execution order)
1. `controller/CartController.java` → `CartController.addToCart()` / `updateCart()` — injects userId, delegates
2. `service/CartService.java` → `CartService.addToCart()` — fetches HC detail + existing cart, validates
3. `service/ProviderService.java` → `ProviderService.getHealthCheckById()` — catalog HC detail (only `minPrice`=priceStartFrom populated)
4. `service/CartService.java` → `CartService.buildCartRequest()` → `expandCartItems()` — expands sku×members, stamps prices        ← 🔧 MODIFIED (no-provider branch: actual=defaultMrp, discounted=minPrice)
5. `service/ProviderService.java` → `ProviderService.getSkuDefaultMrp()` — resolves catalog defaultMrp        ← ➕ NEW
6. `service/CatalogService.java` → `CatalogService.getSkuById()` — GET `{catalog}/api/v1/skus/{skuId}`        ← ➕ NEW
7. → external: catalog-service `GET /api/v1/skus/{skuId}` (new call, pre-provider only); then cart-service `POST/PUT /cart/api/v2/items` (unchanged) persists items with the stamped prices
8. cart-service computes bill (gross=Σactual, discount=Σ(actual−discounted), payable=Σdiscounted) — unchanged, now sees 1499/999 instead of 999/999

### Boundaries crossed
- healthcheck-backend-service → catalog-service (new sync HTTP GET, graceful null fallback)
- healthcheck-backend-service → cart-service (existing, unchanged)

### Notes
- Provider-chosen branch (`hasProvider=true`) untouched — still prices from `/mappings/pricing`.
- Fallback preserves old behavior (actual=maxPrice?:minPrice) when catalog SKU fetch fails; latent NPE on null healthCheck removed.
- Tests: 2 new CartServiceTest (TDD red→green), 2 new ProviderServiceTest; full suite 768 tests, 5 failures — all verified pre-existing via stash runs.



## 2026-08-31 — Instant doctor listing now tries Oncare first
- **Project:** doctor-consultation-service (branch `feature/oncare-instant-doctor-list`)
- **Trigger:** `GET /dc/api/v1/doctors/instant?specialty={code}` (app instant-consultation screen)

### Call chain (in execution order)
1. `controller/DoctorController.java` → `DoctorController.getAvailableDoctor()` — binds `specialty`, optional `memberId`, `@AuthUserId`
2. `service/DoctorService.java` → `DoctorService.getAvailableDoctors()` — reads `instant.consultation.providers`, walks it in order, stops at first non-empty        ← 🔧 MODIFIED (fallback order now ONCARE,ZOHO,LETSDOC)
3. `service/DoctorService.java` → `DoctorService.fetchFromProvider()` — dispatch on provider name        ← 🔧 MODIFIED (`case "ONCARE"` added)
4. `service/DoctorService.java` → `DoctorService.fetchFromOncare()` — facade call + map to `InstantDoctorDTO`        ← ➕ NEW
5. `service/partner/facade/ConsultationPartnerFacade.java` → `getDoctorListByType(ONCARE, specialty)`
6. `service/partner/registry/…` → `PartnerGatewayRegistry.getByProviderType(ONCARE)` — resolves the Oncare bean
7. `service/partner/resilience/ResilientGatewayDecorator.java` → `getDoctorList()` — CB/retry/bulkhead wrapper, delegates
8. `service/partner/oncare/OncareGateway.java` → `OncareGateway.getDoctorList()` — blank-guard, call, map, degrade-to-empty        ← ➕ NEW
9. `service/partner/oncare/OncareAdapter.java` → `OncareAdapter.getAvailabilityUrl(specialty)` — builds the URL, encodes the specialty        ← ➕ NEW
10. `service/partner/gateway/AbstractPartnerGateway.java` → `buildHeaders()` → `AuthHandler` — OAuth2 client_credentials bearer
11. `util/RestClientUtil.java` → `RestClientUtil.get()` — swallowing GET (null on failure)
12. → external: Oncare `GET {oncare.base-url}/v1/partner/instant/availability?specialty=` (verified live: 200)
13. `service/partner/oncare/OncareGateway.java` → `toPartnerDoctor()` — `OncareDoctor` → `PartnerDoctorDTO`        ← ➕ NEW
14. `service/DoctorService.java` → `parseExperience()` — reads the numeric experience back out
15. → on empty: falls through to step 3 with `ZOHO`, then `LETSDOC` (unchanged)
16. `service/DoctorService.java` → `fetchOnlineConsultationMode()` → `GlobalSkuClient.fetchCatalogDoctorProfile()` — only on the success path
17. → external: catalog `GET /api/v1/doctors/{skuId}/profile`

### Boundaries crossed
- DC → Oncare (sync HTTPS, OAuth2 token fetched/cached by the auth handler); DC → catalog (sync, success path only).
- Before this change, step 3 hit its `default` arm for ONCARE and logged `unknown provider: ONCARE`, so steps 4–14 did not exist and the chain went straight to ZOHO.

### Notes
- Step 8 deliberately does NOT throw: unlike `book()` (which raises `ProviderException`), an availability failure returns empty so the provider walk continues. It logs `e.toString()` plus the throwable so a Jackson/transport fault is diagnosable — the gap that currently hides the ZOHO parse failure.
- Step 7 already delegated `getDoctorList`, so no decorator change was needed.
- Oncare staging currently reports 0 doctors and `instant_capacity: 0` for all 17 specialties, so this path returns empty end-to-end until doctors are on duty.


## 2026-08-30 — Healthians freeze-slot + vendor-id resolution inserted into the healthcheck booking path
- **Project:** healthcheck-backend-service (branch `qa`)
- **Trigger:** `POST /api/v1/healthcheck/confirm` for an order whose `hc_booking.partner_id` resolves to `HEALTHIAN`

### Call chain (in execution order)
1. `controller/OrderController.java` → `OrderController.confirmBooking()` — receives `ConfirmBookingRequest`
2. `service/OrderService.java` → `OrderService.confirmBooking()` — loads `hc_booking` by orderId, stamps partnerId/providerId/mode
3. → external: MySQL `hc_booking` (`HcBookingRepository.findByOrderId`)
4. `service/OrderService.java` → `OrderService.enrichItemsWithMemberDetails()` — fills relation/gender/age/dob per member
5. → external: identity/profile service (`ProfileService.getProfile`)
6. `service/partner/facade/HealthCheckPartnerFacade.java` → `HealthCheckPartnerFacade.book()` — resolves partnerId → gateway
7. `service/partner/registry/PartnerGatewayRegistry.java` → `PartnerGatewayRegistry.getByPartnerId()` — alias lookup → `ProviderType.HEALTHIAN`, circuit check
8. `service/partner/gateway/ResilientGatewayDecorator.java` → `ResilientGatewayDecorator.book()` — circuit breaker / retry / bulkhead wrapper
9. `service/partner/healthian/HealthianGateway.java` → `HealthianGateway.book()` — orchestrates the partner call
10. `service/partner/healthian/HealthianAdapter.java` → `HealthianAdapter.buildBookingRequest()` — resolves partner city/state ids and vendor SKUs
11. → external: catalog service (`ProviderService.resolvePartnerCityState`, `ProviderService.getVendorSkuIdMap` → `/mappings/pricing`)
12. `service/partner/healthian/HealthianRequestBuilder.java` → `HealthianRequestBuilder.buildCreateBookingPayload()` — builds the createBooking body
13. `service/partner/healthian/HealthianGateway.java` → `HealthianGateway.resolveZoneId()` — POST `/api/onsurity/checkServiceabilityByLocation_v2`, overwrites `zone_id`
14. `service/partner/healthian/HealthianVendorIdResolver.java` → `HealthianVendorIdResolver.resolve()` — Redis `hc:healthians:vendor:<memberId>`   ← ➕ NEW
    - cache hit → returns the stored `vendor_user_id`, no partner call
    - cache miss → POST `/api/onsurity/getVendorIdDetails` `{mobile_number}`; on `vendor_user_id` → `SET` key with 30d TTL   ← ➕ NEW
    - any failure (no id, HTTP error, Redis down, unusable mobile) → `Base64(userId)`, nothing cached   ← ➕ NEW
15. → external: Redis `hc:healthians:vendor:<memberId>` (GET, then SET with TTL)   ← ➕ NEW
16. → external: Healthians `POST /api/onsurity/getVendorIdDetails` (Bearer)   ← ➕ NEW
17. `service/partner/healthian/HealthianGateway.java` → `HealthianGateway.book()` — puts the resolved id on the payload as `vendor_billing_user_id`   ← 🔧 MODIFIED
18. `service/partner/healthian/HealthianRequestBuilder.java` → `HealthianRequestBuilder.buildFreezeSlotPayload()` — `{slot_id, vendor_billing_user_id, customer_list[Base64(memberId)]}`   ← ➕ NEW
19. `service/partner/healthian/HealthianGateway.java` → `HealthianGateway.freezeSlot()` — POST `/api/onsurity/freezeSlot_v1`   ← ➕ NEW
20. → external: Healthians `POST /api/onsurity/freezeSlot_v1` (Bearer, no HMAC)   ← ➕ NEW
    - held → `HealthianGateway.applyFrozenSlotId()` swaps `data.slot_id` into the nested `slot` object   ← ➕ NEW
    - **not held → returns `BookingResponseDTO(FAILED)` immediately; steps 21-24 never run**   ← ➕ NEW
21. `service/partner/healthian/HealthianRequestBuilder.java` → `HealthianRequestBuilder.serialize()` / `computeChecksum()` — HmacSHA256 over the exact bytes
22. `service/partner/healthian/HealthianGateway.java` → `HealthianGateway.callSigned()` — POST `createBooking_v3` with `X-Checksum`
23. → external: Healthians `POST /api/onsurity/api/onsurity/createBooking_v3` (Bearer + HMAC)
24. `service/partner/healthian/HealthianResponseMapper.java` → `HealthianResponseMapper.toBookingResponse()` — `bookingId`/`leadId` → `BookingResponseDTO`
25. `service/OrderService.java` → `OrderService.updateOmsOnConfirm()` / `updateBookingStateOnConfirm()` / `voucherService.generateVoucherAsync()` — only when the booking was placed

### Boundaries crossed
- healthcheck-backend-service → Redis (new synchronous GET/SET on the confirm path)
- healthcheck-backend-service → Healthians (three sequential calls before booking: serviceability → vendor lookup → freeze)
- healthcheck-backend-service → catalog service, identity service, OMS (unchanged)

### Notes
- Ordering is load-bearing: the vendor id must be resolved **before** step 18 (it is sent in the freeze body) and the freeze must run **before** step 21 (it rewrites the `slot_id` that gets signed). Moving the freeze after serialization would sign a stale slot id.
- Only `createBooking_v3` and `rescheduleBookingByCustomer_v1` are HMAC-signed. Freeze, serviceability, vendor lookup and both report calls are Bearer-only.
- Step 14 is on the critical path but can never fail it — every branch returns a usable value. Step 19 is the opposite: it is the one new step that can fail a booking, by design.
- Steps 19-20 add a partner round-trip to every Healthians confirm; the resilience wrapper at step 8 covers the whole `book()` call, so a freeze timeout counts against the same circuit breaker as a booking timeout.

## 2026-08-30 — Healthians report_uploaded callback now also pulls digital values; missed webhooks replayed
- **Project:** healthcheck-backend-service (branch `qa`)
- **Trigger:** Healthians webhook `POST /api/v1/callback/healthian/order-status-update` with `type: report_uploaded` — or `POST /api/v1/healthcheck/healthian/report-sync` for a webhook that never arrived

### Call chain (in execution order)
1. `controller/CallbackController.java` → `CallbackController.healthianOrderStatusUpdate()` — receives the webhook
2. `service/CallbackDumpService.java` → `CallbackDumpService.dumpHealthian()` — async raw-body audit
3. → external: Mongo `healthian_callback_dump`
4. `service/partner/healthian/HealthianCallbackHandler.java` → `HealthianCallbackHandler.handleHealthianStatusCallback()` — routes on `type`
5. `service/partner/healthian/HealthianCallbackHandler.java` → `buildOrderStatusUpdateFromHealthianCallback()` — looks the order up in OMS by `partnerBookingId`
6. → external: OMS `getOrderByPartnerBooking`
7. `service/partner/healthian/HealthianCallbackHandler.java` → `uploadReportToS3()` — downloads the partner PDF, re-hosts it
8. → external: partner report URL (download), S3 (upload)
9. `service/partner/healthian/HealthianCallbackHandler.java` → `dumpDigitalReport()` — best-effort, wrapped in try/catch   ← ➕ NEW
10. `service/partner/healthian/HealthianRequestBuilder.java` → `buildDigitalReportPayload()` — passes the callback's `vendor_customer_id` through **without** re-encoding   ← ➕ NEW
11. `service/partner/healthian/HealthianReportClient.java` → `HealthianReportClient.getDigitalReport()` — POST `/api/onsurity/getBookingCustomerDigitalValue`   ← ➕ NEW
12. → external: Healthians `POST /api/onsurity/getBookingCustomerDigitalValue` (Bearer)   ← ➕ NEW
13. → external: Mongo `healthian_digital_report` (`HealthianDigitalReportRepository.save`)   ← ➕ NEW
14. `service/partner/healthian/HealthianCallbackHandler.java` → `resolveTargetItems()` — decodes `vendor_customer_id` → memberId, narrows child orders
15. `service/partner/healthian/HealthianCallbackHandler.java` → `applySlotStateUpdate()` — flips `hc_booking.slot_state` to COMPLETED
16. → external: MySQL `hc_booking`
17. `service/OrderService.java` → `OrderService.submitOmsStatusUpdate()` — REPORT_GENERATED + S3 report url to OMS

### Recovery entry point (same chain from step 4)
1. `controller/OrderController.java` → `OrderController.syncHealthianReport()` — `POST /api/v1/healthcheck/healthian/report-sync`   ← ➕ NEW
2. `service/partner/healthian/HealthianReportSyncService.java` → `syncReport()` — pulls the report   ← ➕ NEW
3. `service/partner/healthian/HealthianReportClient.java` → `getCustomerReport()` — POST `/api/onsurity/api/onsurity/getCustomerReport_v2`   ← ➕ NEW
4. → external: Healthians `POST /api/onsurity/api/onsurity/getCustomerReport_v2` (Bearer)   ← ➕ NEW
5. `service/partner/healthian/HealthianReportSyncService.java` → `toReportUploadedCallback()` — shapes it as the webhook Healthians would have sent   ← ➕ NEW
6. → **joins the webhook chain above at step 4** (`handleHealthianStatusCallback`), so S3 re-host, digital dump, slot state and the OMS update are identical to a real callback

### Boundaries crossed
- Healthians → healthcheck-backend-service (inbound webhook), then healthcheck-backend-service → Healthians (outbound digital-report call inside the same request)
- healthcheck-backend-service → Mongo (two collections: raw dump, digital values), S3, OMS

### Notes
- Step 9 runs **before** the OMS update and inside the same request thread, so a slow Healthians digital-report call lengthens the webhook response. It is fully wrapped: any exception is caught and logged, and the report url from the callback still reaches OMS.
- Step 10 is the one place the encoding differs from every other builder: the id arrives already Base64-encoded on the callback, so re-encoding it (as backend-wellness-diagnostics effectively does elsewhere) would produce a double-encoded id Healthians cannot match.
- The recovery path is deliberately a replay, not a parallel implementation — there is exactly one place that decides what a report callback does.

## 2026-08-30 — Practo video "doctor assigned" comms routed to video_doctor_assigned_practo
- **Project:** backend-wellness-consultation (branch `WE-1971`)
- **Trigger:** Practo webhook `POST /api/v2/callback/practo` with `status: ALLOCATED` and a non-blank `patient_video_link`

### Call chain (in execution order)
1. `controller/CallbackV2Controller.java` → `CallbackV2Controller.handlePractoCallback()` — validates body, logs `partner_transaction_id` (= our orderId)
2. `service/CallbackV2Service.java` → `CallbackV2Service.processPractoCallback()` — `@Transactional`; resolves the order
3. → external: MySQL `orders` — `OrdersRepository.findByTransactionId(partnerTransactionId)`
4. `service/CallbackV2Service.java` → `CallbackV2Service.getPractoStatus()` — maps the raw string to `PractoStatus`, defaults to `PENDING`
5. `service/CallbackV2Service.java` → `CallbackV2Service.handlePrescriptionIfNeeded()` — no-op for `ALLOCATED`
6. `service/CallbackV2Service.java` → `CallbackV2Service.saveCallbackRecord()` — persists the raw payload
7. → external: MySQL `medibuddy_callback` — `MedibuddyCallbackRepository.save()`
8. `service/CallbackV2Service.java` → `CallbackV2Service.handleOrderUpdatesAndNotifications()` — terminal-state gate, then `switch (practoStatus)` → `case ALLOCATED`
9. `service/CallbackV2Service.java` → `CallbackV2Service.updateDoctorDetails()` — sets doctorName / qualification / specializations on the in-memory entity
10. `service/CallbackV2Service.java` → `CallbackV2Service.updateMeetingInfoIfVideo()` — writes `{"meetingLink": patient_video_link}` into `orders.meeting_info`; returns `isVideoAllocation`
11. `utils/NotificationUtils.java` → `NotificationUtils.sendOrderStatusNotifications(order, "Doctor Assigned")` — platform alert + important notification (fires for audio and video alike)
12. → external: OMS — `getMasterOrderIdFormOms()` for the deeplink; then platform-alert API
13. → external: MySQL `users` — `UserRepository.findAllByUserIdAndOnBehalfOfAndIsActive()`
14. `service/CallbackV2Service.java` → `orderUtils.sendWhatsAppPractoVideoDoctorAssigned(userEntity, ordersEntity)` — video branch only    ← 🔧 MODIFIED (was `sendWhatsAppVideoDoctorAssigned`, which used the Google-Meet event)
15. `utils/OrderUtils.java` → `OrderUtils.sendWhatsAppPractoVideoDoctorAssigned()` — Practo-only entry point; resolves `videoDoctorAssignedPractoEvent`    ← ➕ NEW
16. `utils/OrderUtils.java` → `OrderUtils.sendVideoDoctorAssignedComms(user, order, whatsAppEvent)` — **private** shared body; the LetsDoc/Oncare public method delegates here with `videoDoctorAssignedEvent`    ← ➕ NEW (extracted from the old public method body; the event id is deliberately not on the public API)
17. → external: user-identity service — `UserHelperService.getUserDetails(userId)` for mobile + email
18. `utils/OrderUtils.java` → `OrderUtils.resolveMeetingLinkFromOrder()` — parses `orders.meeting_info` → full link; `meetingCode` = substring after the last `/`
19. `service/CommunicationService.java` → `CommunicationService.sendWhatsApp(userId, mobile, params, whatsAppEvent, null, meetingCode)` — builds the `type:url, index:0` button with `meetingCode` as payload    ← 🔧 MODIFIED (event is now the arg threaded from the Practo/default entry point, not a hardcoded `getVideoDoctorAssignedEvent()`)
20. → external: communication service — WhatsApp send, event `video_doctor_assigned_practo`
21. `service/CommunicationService.java` → `CommunicationService.sendEmail(..., applicationProperties.getVideoDoctorAssignedEvent(), ...)` — unchanged; `meeting_link` = full URL in the body
22. → external: communication service — email send, event `video_doctor_assigned`
23. → external: MySQL `orders` — `OrdersRepository.save()` at the end of `handleOrderUpdatesAndNotifications`

    Branch — `isVideoAllocation == false` (no `patient_video_link`):
    14b. `utils/OrderUtils.java` → `OrderUtils.sendWhatsAppPractoDoctorAssigned()` — audio template `doctor_assigned`, 6 positional params incl. `resolvePartnerAudioNumber()`; no email. Unchanged.

### Boundaries crossed
- Practo (external) → consultation service, inbound webhook
- consultation service → OMS (master order id for the alert deeplink)
- consultation service → user-identity service (mobile/email)
- consultation service → communication service (WhatsApp, then email — two separate outbound calls, different event ids as of this change)

### Notes
- Steps 11–22 all run **inside** the `@Transactional(rollbackFor = Exception.class)` on `processPractoCallback`, and **before** the `orders` save at step 23. WhatsApp/email are irreversible: a throw between step 14 and step 23 rolls back `meeting_info` while the comms have already gone out. Pre-existing, not introduced here.
- Every comms call is individually try/caught, so a WhatsApp failure does not block the email or the order save.
- No idempotency guard on `ALLOCATED`: the terminal gate only blocks `COMPLETED`/`CANCELLED`, so a Practo webhook retry re-runs steps 9–23 and re-sends both messages. Pre-existing.
- `video-doctor-assigned-practo` is defined only in base `application.properties`, matching how `video-doctor-assigned` is declared; profile files inherit it. **The `video_doctor_assigned_practo` template must exist in the communication service before this deploys** — an unregistered event id fails inside `CommunicationService`, which swallows the exception, so the failure is silent.

## 2026-08-27 — Mid selection code resolution moved into AppUtil (create-order v2 payment initiation)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `POST /order/v2/create` (app checkout) — also reachable via `POST` child-payment initiation for an existing order

### Call chain (in execution order)
1. `OrderControllerV2.java:82` → `OrderControllerV2.createOrderV2()` — validates body, wraps the call in `IdempotencyService.execute`
2. `OrderServiceV2.java` → `OrderServiceV2.createOrderV2()` — cart/wallet validation, order + child order persistence
3. `OrderServiceV2.java:3407` → `OrderServiceV2.createAndSaveOrder()` — persists `orders_v2` + `child_orders_v2`
   → external: MySQL `orders_v2`, `child_orders_v2`, `order_payment_details`
4. `OrderServiceV2.java:3573` → `OrderServiceV2.initiatePaymentForOrder()` — builds the payment request for the master order
5. `OrderServiceV2.java:3602` → `OrderServiceV2.buildPaymentInitiateRequest()` — clientId via `AppUtil.mapProductIdToClientId`, subClientId via `AppUtil.mapProductIdToSubClientId`; does NOT set the mid code
6. `OrderServiceV2.java:4065` → `OrderServiceV2.initiatePayment()` — fills the mid code, checksums, POSTs    ← 🔧 MODIFIED
7. `AppUtil.java` → `AppUtil.resolveMidSelectionCode(productId)` — per-product override, else checkout fallback    ← ➕ NEW
8. `AppUtil.java` → `AppUtil.resolveCheckoutMidSelectionCode()` → `CartClientEnum.getMidSelectionCode()` — legacy path, still the default    ← ➕ NEW (logic moved out of `OrderServiceV2.getMidSelectionCode`, which is deleted    ← ❌ REMOVED)
9. `OrderServiceV2.java:4183` → `OrderServiceV2.generateChecksum()` → `GenericCheckSumService.generateCheckSum()` — HMAC-SHA512 over every non-null field, TreeMap order, joined by `|`; salt from `config_props` per product
   → external: `config_props` table (cached in `ConfigPropsService`)
10. `HttpUtils.post()` → `POST {payment-service-base-url}/payments/internal/api/v1/initiate-payment`
    → external: payments service
11. `OrderServiceV2.java` → response gate on `meta.isSuccess`, then `data`, then `paymentsTxnId`    ← 🔧 MODIFIED
12. `OrderServiceV2.java` → returns `PaymentInitiateResponse(paymentsTxnId)` up to the controller → app

### Boundaries crossed
- OMS → payments service (sync HTTP, checksum-authenticated via per-product salt from `config_props`)
- The app then calls payments DIRECTLY at `POST /payments/api/v3/make-payment` with that `paymentsTxnId` — OMS is not in that hop, which is where the MID is actually resolved and where `OS_PAY_4087` surfaces
- Payment result returns to OMS asynchronously (Kafka `payment_to_oms_status`), not on this chain

### Notes
- Step 7 is a no-op change while `product.mid.selection.code.map` is empty (default in qa/preprod/production): it falls through to step 8 and produces the same `OTPL` the old code produced.
- Ordering matters: the mid code MUST be set before step 9 — the checksum covers it. Both the old and new code place it there.
- Step 6 short-circuits entirely when `payment.initiation.stub.enabled=true`, but only on the child-payment caller (`initiateChildPayment`, `OrderServiceV2.java:827`), not on this create-order path.
- Error path: step 11 now throws `PAYMENT_INITIATION_FAILURE` with the payments status code instead of falling through to `PAYMENT_INITIATION_EMPTY_DATA`.

## 2026-08-25 — Oncare scheduled booking wired into the confirm flow (isInstant branch)
- **Project:** doctor-consultation-service
- **Trigger:** HTTP confirm-booking (FE confirms a chosen Oncare doctor + slot) → `OrderService.confirmBooking`

### Call chain (in execution order)
1. `controller/OrderController.java` → confirm endpoint → `OrderService.confirmBooking(ConfirmBookingRequest)`
2. `service/OrderService.java` → `buildPartnerBookingRequest(...)` — sets `slotStartIso` = booking.getSlotStartTime() (UTC) as ISO-8601 Z  ← 🔧 MODIFIED
3. `service/OrderService.java` → `partnerFacade.bookByType(ONCARE, ConsultationBookingRequest)`
4. `service/partner/facade/ConsultationPartnerFacade.java` → `bookByType` → registry → Oncare gateway
5. `service/partner/oncare/OncareGateway.java` → `book(request)` — branch: non-instant + slotStartIso present → scheduled  ← 🔧 MODIFIED
6a. (instant) `gateway/AbstractPartnerGateway.java` → `book` template → `POST /v1/partner/instant/request` → 202 ASSIGNING (unchanged)
6b. (scheduled) `OncareGateway.bookScheduled` → `OncareRequestBuilder.buildScheduledBookingRequest`  ← ➕ NEW
7. `service/partner/oncare/OncareAdapter.java` → `getScheduledBookingUrl()` → `POST /v1/partner/bookings`  ← ➕ NEW
8. `service/partner/auth/JwtAuthHandler.java` → `applyAuth` — OAuth2 client_credentials Bearer
9. → external: Oncare `POST /v1/partner/bookings` → `{status:CONFIRMED, booking_ref, meet_link}` (201)
10. `service/partner/oncare/OncareResponseMapper.java` → `toScheduledBookingResponse` → ConsultationBookingResponse(status=CONFIRMED, providerBookingId=booking_ref, joinLink=meet_link)  ← ➕ NEW
11. `service/OrderService.java` → `mapStatusToSlotState("CONFIRMED")` → confirmed slot; persists providerBookingId; updates OMS

### Boundaries crossed
- consultation-service → Oncare staging REST (token + bookings), sync
- Instant remains async (Oncare assigns doctor later via POST /api/v2/callback/oncare); scheduled is terminal-CONFIRMED on the sync response

### Notes
- Discriminator: a chosen slot start (`slotStartIso`) on a non-instant request → scheduled; else instant (prior behaviour preserved).
- `slot.start_time` is the exact UTC instant the slots API returned; not the IST `HH:mm` `slotTime`.

---

## 2026-08-24 — Oncare doctor-slots fetch wired into the slot-listing flow
- **Project:** doctor-consultation-service
- **Trigger:** HTTP `POST /api/v1/slots` (FE, after picking an Oncare doctor from the listing)

### Call chain (in execution order)
1. `controller/SlotController.java` → `SlotController.getSlots(SlotsRequest)` — inbound {skuId, providerId, serviceMode, date}
2. `service/SlotService.java` → `SlotService.getSlots(request)` — resolves routing, calls the facade
3. `service/partner/DoctorIntegrationResolver.java` → `resolve(skuId, providerId, serviceMode)` — reads the doctor-listing ES doc → `DoctorRouting{providerName=ONCARE, vendorSkuId=<Oncare doctor UUID from global catalog>, ...}`
4. → external: Elasticsearch `catalog_doctors_test` index (doctorId source)
5. `service/partner/facade/ConsultationPartnerFacade.java` → `getSlotsByType(ONCARE, doctorId=vendorSkuId, providerId, speciality, serviceMode, date)`
6. `service/partner/registry/PartnerGatewayRegistry.java` → `getByProviderType(ONCARE)` — returns the Oncare gateway (resilience-decorated)
7. `service/partner/oncare/OncareGateway.java` → `OncareGateway.getSlots(...)` — IST date→UTC window; builds URL; GET  ← ➕ NEW
8. `service/partner/oncare/OncareAdapter.java` → `getSlotsUrl(doctorId, from, to)` — `GET /v1/partner/doctors/{doctorId}/slots?from=&to=`  ← ➕ NEW
9. `service/partner/auth/JwtAuthHandler.java` → `applyAuth(headers)` — OAuth2 client_credentials Bearer (cached)
10. → external: Oncare staging `GET /v1/partner/doctors/{doctorId}/slots` → `{doctor_id, slots:[{start_time,end_time}]}`
11. `service/partner/oncare/OncareResponseMapper.java` → `toSlotResponse(OncareSlotsResponse)` — maps to SlotDTOs  ← ➕ NEW
12. `util/SlotUtil.java` → `groupByShift(list)` — buckets UTC instants into morning/afternoon/evening by IST
13. ← returns `SlotResponseDTO` up the chain to the controller

### Boundaries crossed
- consultation-service → Elasticsearch (doctorId/routing resolution)
- consultation-service → Oncare staging REST (token endpoint + slots endpoint), sync

### Notes
- `doctorId` is never chosen locally — it is the catalog's `vendor_sku_id` threaded through routing unchanged.
- Steps 7/8/11 are new; steps 1–6, 9, 12 pre-existed. Oncare previously threw UnsupportedOperationException for slots.

---

## 2026-08-20 — Oncare instant booking (video + audio) wired into confirm flow + webhook return path
- **Project:** doctor-consultation-service
- **Trigger:** HTTP `POST` confirm-booking (payment success → `OrderService.confirmBooking`); return path: Oncare webhook `POST /api/v2/callback/oncare`

### Call chain (in execution order) — outbound booking
1. `OrderService.java` → `OrderService.confirmBooking()` — idempotency key `order:confirm:<orderId>`
2. `OrderService.java` → `OrderService.doConfirmBooking()` — instant branch: `InstantProviderRouter.resolve(specialty, now)` walks `instant.consultation.providers` (now `ONCARE,ZOHO,LETSDOC,PRACTO`) over catalog partner-specialty mappings ← 🔧 MODIFIED (list only)
3. `OrderService.java` → GMeet gate — ZOHO/LETSDOC always; ONCARE only when booking's `meetInfo.consultType` ≠ audio ← 🔧 MODIFIED
4. `OrderService.java` → `OrderService.createGMeetLink()` — POST to GMeet service; map incl. meet_url/meeting_code/meet_pin/dial_in_number
5. `OrderService.java` → `OrderService.buildPartnerBookingRequest()` — now also copies meetCode/meetPin/dialInNumber onto `ConsultationBookingRequest` ← 🔧 MODIFIED
6. `ConsultationPartnerFacade.java` → `bookByType(ONCARE, request)` → `PartnerGatewayRegistry.getByProviderType`
7. `ResilientGatewayDecorator.java` → `book()` — circuit breaker + retry + bulkhead (`oncareResilientCall` bean) ← ➕ NEW (bean)
8. `OncareGateway.java` → inherited `AbstractPartnerGateway.book()` — build headers via `JwtAuthHandler` (`oncareAuthHandler` bean: POST `/v1/auth/token` JSON client_credentials, cached with expires_in−60s) ← ➕ NEW
9. `OncareAdapter.java`/`OncareRequestBuilder.java` — builds `OncareInstantBookingRequest` (mode from consultType: audio → no video_link/meet; else video + meet block) ← ➕ NEW
10. → external: `POST {oncare.base-url}/v1/partner/instant/request` (202 `ASSIGNING` + `booking_ref`)
11. `OncareResponseMapper.java` — booking_ref → `providerBookingId`, status `PENDING_CONFIRMATION` → SlotState AWAITING ← ➕ NEW
12. `OrderService.java` → persists booking (providerBookingId, meetInfo + `partnerProvider=ONCARE` for instant) ← 🔧 MODIFIED
13. `OmsClient.java` → `updateOrderStatus()` — parent PENDING_CONFIRMATION + child lines with partnerBookingId

### Call chain — inbound webhook (async, later)
1. `CallbackController.java` → `oncareCallback()` — `POST /api/v2/callback/oncare` ← ➕ NEW
2. `CallbackDumpService.java` → `dumpOncare()` — async mongo audit dump (`oncare_callback_dump`) ← ➕ NEW
3. `OncareCallbackHandler.java` → `process()` — resolve booking by orderId (partner_booking_id) → providerBookingId (booking_id); event→SlotState (confirmed/rescheduled→CONFIRMED, completed/prescription→FULFILLED, rejected→REJECTED, no_show→NO_SHOW, cancelled→CANCELLED); terminal no-regress except prescription link ← ➕ NEW
4. → external: booking row saved; `OmsClient.updateOrderStatus` with child lines (+ reportUrls on prescription.uploaded)

### Call chain — user document forwarding (Oncare-capable now)
1. `UserDocumentService.java` → `forwardToPartner()` → `resolveProvider()` — instant: reads `meetInfo.partnerProvider` (fallback ZOHO) ← 🔧 MODIFIED
2. `OncareGateway.java` → `forwardUserDocuments()` — one `POST /v1/partner/bookings/{bookingRef}/documents` per URL ← ➕ NEW

### Boundaries crossed
- consultation-service → GMeet service (HTTP, soft dependency), → Oncare (HTTPS, OAuth2), → OMS (HTTP); Oncare → consultation-service (webhook, async); dump → MongoDB (background executor)

### Notes
- Sync ack is 202 ASSIGNING — doctor assignment always arrives via webhook; booking sits AWAITING until then.
- Audio consults never touch GMeet (gate at step 3) and send no video_link/meet to Oncare.
- Booking failure (no booking_ref / 409 NO_DOCTOR_AVAILABLE) → `success=false` → confirm throws AbstractBadRequestException; meet link (if created) is persisted for retry.

## 2026-08-19 — Diagnostics payment-event consumption made idempotent
- **Project:** backend-wellness-diagnostics (branch `I642`)
- **Trigger:** SQS message on `diagnostics_production` queue (payment-status events from payment-service; can arrive duplicated — S2S callback + Query-API poller race)

### Call chain (in execution order)
1. `service/sqs/CartPaymentConfirmationConsumer.java` → `onMessage()` — parses PaymentStatusResponseList, loops entries
2. `OrderService.java` → `updatePaymentStatus()` → `updatePaymentStatusAndPlaceOrder()` — non-SUCCESS passes straight through; SUCCESS takes the guarded path
3. `OrderService.java` → Redis lock `setIfAbsent(payment:place:lock:{orderId})` — overlapping-duplicate mutex (unchanged, WE-1542)
4. `OrderService.java` → `ordersRepository.findById(orderId)` + `placementAlreadyProcessed(order)` — any child status outside {CREATED, PENDING, FAILED} → log + return (lock released in finally)        ← ➕ NEW
5. `OrderService.java` → `processPaymentStatusAndPlaceOrder()` — invoice (billing API), OMS update, saves paymentStatus, then:
6. `OrderService.java` → `placeOrder(orders)` — skip now uses `placementAlreadyProcessed` instead of `anyMatch(ORDER_PLACE_SUCCESS)`        ← 🔧 MODIFIED
7. → external: Healthians `freezeSlot_v1` + `createBooking_v3` (only when not already placed)
8. → external: OMS status update, notifications (WhatsApp/Teams/email), Healthians callback processing may advance child statuses within seconds — which is why step 4/6 must treat ALL post-placement statuses as processed

### Boundaries crossed
- payment-service → diagnostics (SQS, at-least-twice in practice)
- diagnostics → Healthians / OMS / billing / communication (sync HTTP)

### Notes
- The Redis lock (step 3) and the status guard (step 4) cover different duplicate shapes: concurrent vs sequential. Both are needed.
- FAILED children remain re-placeable to keep the pending→failed→late-success payment flow working.
- Multi-child orders still throw ONSLBTSESS-001 for sibling COSHOW ids diagnostics never stored (OrderService.java:215 keeps only the first id) — separate known issue, not fixed here; it aborts sibling entries but does not cause re-processing.

## 2026-08-18 — Voucher dispatch survives mobile-only users (COSHOW-1999248 fix)
- **Project:** backend-wellness-offers (branch `fix/cultpro-retry-duplicate-side-effects`, uncommitted)
- **Trigger:** SQS message on `offer-service-cart-payment-confirmation-prod` (payment-service publishes after Juspay reports a payment status)

### Call chain (in execution order)
1. `payment-service` (old stack) → publishes payment status to SQS `offer-service-cart-payment-confirmation-prod` (also async-publishes to Kafka `payments.payment-status.v1`, which currently throws on every send)
2. `sqs/CartPaymentConfirmationConsumer.java` → consumes, logs "Message Received from Cart SQS"
3. `PaymentQueryService.java:444` → on paymentStatus=SUCCESS calls `campaignService.dispatchVoucher(orderId)`
4. `CampaignService.dispatchVoucher()` — loads order/payment/offer/campaign, marks vouchers assigned (`campaignVoucherMapRepository.saveAll`)
5. `CampaignService.dispatchVoucher()` → `userService.getUserDetails(userId)` — fetch user + mobileNumber BEFORE comms  ← ➕ NEW (hoisted; was previously derived from sendVouchersToUser's return, so any comms exception nulled it)
6. `CampaignService.sendVouchersToUser()` — fetches user again, billing address; per-channel comms
7.   branch email: `dispatchVoucherViaEmail()` — now only entered when `user.getEmailId()` is non-null/non-blank, else warn+skip  ← 🔧 MODIFIED (was: unconditional → `List.of(null)` NPE for mobile-only users)
8. `OrderUtils.generatePaidInvoiceId(product, mobileNumber)` → external: GET employeesure `/api/v1/services/wellness-paid-invoice-id/{product}` — null-safe placeholder replace  ← 🔧 MODIFIED (was: `String.replace("{phone_no}", null)` NPE)
9. `OrderUtils.updateInvoiceTable()` → external: POST employeesure update-invoice — now reachable for mobile-only users
10. `CampaignService.dispatchVoucher()` — sets paidInvoiceId, order SUCCESS, saves

### Boundaries crossed
- payment-service → SQS → offer-service (async); offer-service → employeesure (HTTP, x2); offer-service → communication service (email/SMS/WA)

### Notes
- Outer catch in dispatchVoucher swallows everything — that's why prod failed silently (2 ERROR logs, order still SUCCESS in OMS via a separate path).
- The extra getUserDetails call duplicates one inside sendVouchersToUser; accepted to avoid changing that method's signature (existing tests invoke it reflectively with 4 args).
- Regression test: `CampaignServiceNullEmailRegressionTest` (RED verified against pre-fix code, GREEN after; pre-existing unrelated failures on this branch confirmed via stash-baseline).

## 2026-08-17 — Ops booking detail: member resolution gains a profile-alias second chance
- **Project:** backend-wellness-oms (branch `feature/ops-dashboard-booking-detail`)
- **Trigger:** HTTP `GET /ops/api/v1/orders/{orderId}` (master or child id)

### Call chain (in execution order)
1. `OpsDashboardController.java` → `OpsDashboardController.getOrderDetail()` — unchanged entry point
2. `OpsDashboardService.java` → `OpsDashboardService.getOrderDetail()` — resolves order + lines; member lookup now delegated   ← 🔧 MODIFIED
3. `OpsDashboardService.java` → `OpsDashboardService.resolveMembers(userId, lines)` — orchestrates the two identity views   ← ➕ NEW
4. `IdentityMemberClient.java` → `IdentityMemberClient.fetchMembersByUserId(userId)` — unchanged first attempt
5. → external: `GET {identity}/api/v1/members/{userId}` — all members on the account
6. `OpsDashboardService.java` → `resolveMembers` — collects line member_ids NOT in the returned map; if none, stop here (common case: still exactly one identity call)   ← ➕ NEW
7. `IdentityMemberClient.java` → `IdentityMemberClient.fetchProfileAliases(userId, unresolved)` — second chance, never throws   ← ➕ NEW
8. → external: `GET {identity}/api/v1/profiles/{userId}` — profile.id (Self) + dependents[].id; synthesises Member objects for any unresolved id the profile explains
9. `OpsDashboardService.java` → `resolveMembers` — merges aliases into a copy of the members map (members map may be immutable-empty)   ← ➕ NEW
10. `OpsDashboardService.java` → `buildMember(child, identityMembers)` — unchanged; now finds dental-Self ids in the merged map

### Boundaries crossed
- OMS → identity-service, now up to twice per detail read (second hop only when the first misses an id)

### Notes
- Root cause this serves (QA-verified): identity's two endpoints give the ACCOUNT HOLDER different ids
  (profiles: b4537825…, members: 9e248623… for the same person) and dental-service books with profile ids —
  so dental Self orders never resolved via step 4/5 alone. Dependent ids matched on every account checked.
- Step 7 is fail-open end to end: timeout, non-2xx, isSuccess=false, or unknown id all yield an empty map
  and the page renders with a blank name — identical to pre-change behaviour.
- Queue path (`OpsQueueService`) is untouched: it resolves names by userId, not memberId, so it never had
  this defect.


## 2026-08-17 — HC booking-summary: cartV2 404 (no active cart) → null instead of 502
- **Project:** healthcheck-backend-service (branch `fix/healthians-token-ttl-1h`)
- **Trigger:** HTTP — `GET /hc/api/v1/cart/booking-summary?lite=false` (gateway strips `/hc`)

### Call chain (in execution order)
1. `CartController.java:46` → `CartController.getBookingSummary(userId, lite)` — `@AuthUserId` from JWT; `lite=false` → full path.
2. `CartService.java:119` → `getBookingSummary(userId)` — builds URL from `cart.service.base-url` + get-all-items path.
3. → external: `GET https://cart.qa.onsurity.org/cart/api/v2/user/{userId}/product/HEALTH_CHECK` (no auth headers; plain Accept/Content-Type).
4. `RestClientUtil` — throws `ExternalApiException` on any 4xx/5xx (unlike DC's client, which nulls errors).
5. `CartService.java:~131` catch — ← 🔧 MODIFIED: `ExternalApiException` handled first; client error with body containing `OSCRT_V2_4001` → log + `return null` (empty cart). Other `ExternalApiException`/`Exception` → `CartApiException(CART_SERVICE_UNAVAILABLE)` → 502, unchanged.
6. `CartService.java:137` — null/`data==null` response → return null (pre-existing empty path; previously unreachable for the 404 case).
7. Non-empty: `validateItemSlots` → `providerService.getPackageNamesBySkuIds` → `buildBookingSummaryView(...)` with `fetchMemberInfo(userId)`.
8. `ResponseUtil.getSuccessResponse(response)` — null renders as `200 {meta: success, data: null}` — DC-parity for empty carts.

### Boundaries crossed
- healthcheck-service → cartV2 (sync HTTP, step 3)
- healthcheck-service → provider/profile services (sync HTTP, step 7, only when cart non-empty)

### Notes
- `lite=true` path (`getBookingSummaryLite` → `getCartSummary`) already handled `OSCRT_V2_4001` → empty; only the full path was broken.
- The same `CART_SERVICE_UNAVAILABLE` mapping in `getCartSummary` (`:612/:615`) keeps its existing 4001 guard — no change there.
- Not deployed; verified via unit tests (3 new; suite delta vs baseline 0 — 4 failures pre-exist on this branch).


## 2026-08-17 — Audio consultations routed to Oncare again (revert of 2026-08-13 disable)
- **Project:** backend-wellness-consultation
- **Trigger:** HTTP booking flow — consultation order creation after payment (BookingService V2 flow)

### Call chain (in execution order)
1. `BookingService.java` → `BookingService.createConsultationOrderV2()` — creates the order, then requests partner allocation
2. `OrderService.java` → `OrderService.generateRedirectionUrl()` — resolves SKU/speciality, delegates vendor selection
3. `ProviderFactoryService.java` → `ProviderFactoryService.selectPartnerOrderNew()` — mode-based routing entry point        ← 🔧 MODIFIED
   - audio (phone) SKU → `selectAudioPartner()` — restored        ← ➕ NEW (uncommented)
4. `ProviderFactoryService.java` → `ProviderFactoryService.selectAudioPartner()` — GP-only + `isOncareEnabled()` + patient-phone + availability gates, else falls back
5. → external: Oncare availability API (`OncareService.checkAvailability`), then Oncare instant booking (`OncareService.placeOrder`) or rule-engine-selected partner on fallback

### Boundaries crossed
- consultation-service → Oncare partner API: crossed again for audio GP orders with capacity
- consultation-service → rule-engine partner API on any fallback (non-GP, Oncare disabled, no phone, no capacity)

### Notes
- Exact restore of the flow added in commit 5fb58e84; see the 2026-08-13 entry below for the disabled interim state.
- All 6 audio tests re-enabled and green on JDK 17.


## 2026-08-17 — Booking-summary member enrichment from identity profile
- **Project:** fitness-service (branch `qa`)
- **Trigger:** HTTP — `GET /api/v1/cart/booking-summary?lite={true|false}` (JWT-derived userId)

### Call chain (in execution order)
1. `FitnessCartController.java` → `FitnessCartController.getBookingSummary()` — extracts userId from JWT via `@AuthUserId`, forwards lite flag
2. `FitnessCartService.java` → `FitnessCartService.getBookingSummary(userId, lite)` — orchestrates the summary        ← 🔧 MODIFIED
3. `service/cart/CartClient.java` → `CartClient.getCartDetails(userId, productType)` — → external: GET `cart.qa.onsurity.org/cart/api/v2/user/{userId}/product/FITNESS_SUBSCRIPTION` (cartV2); null when no active cart → summary returns null
4. `FitnessCartService.java` → `FitnessCartService.toFitnessCartItem(item)` — maps cartV2 item; member name/age from metaData, relation via `relationOf` (metaData → cartV2 column)
5. `FitnessCartService.java` → `FitnessCartService.fetchProfileMembers(userId)` — builds memberId → {name, relation(Self/dep.relationship), gender, age-from-dob} map; best-effort, empty map on any failure        ← ➕ NEW (replaces `fetchGenderByMemberId` ← ❌ REMOVED)
6. `ProfileService.java` → `ProfileService.getProfile(userId)` — → external: identity profile API (self + dependents); has an internal cache (log shows "Cache hit")
7. `util/AppUtil.java` → `AppUtil.calculateAge(dob)` — dob → years; 0 for missing/unparseable, mapped to null by new `ageFromDob`        ← ➕ NEW usage
8. `FitnessCartService.java` → member build in `getBookingSummary` — per-field precedence: cart value if present, else profile map value; gender profile-only        ← 🔧 MODIFIED
9. `FitnessCartService.java` → `FitnessCartService.toBookingBillSummary()` — bill block, skipped when lite=true (unchanged)

### Boundaries crossed
- fitness-service → cartV2 (sync HTTP, step 3)
- fitness-service → identity/profile service (sync HTTP, step 6, cached)

### Notes
- Profile failure is swallowed (warn log): summary still returns with whatever the cart carries — enrichment must never fail the endpoint.
- Both lite and full paths share this chain; lite only trims response fields, it still enriches members.
- add-to-cart / update write paths untouched by this change — they still stash whatever the client sends into metaData, which is why cart values keep precedence on read.

## 2026-08-17 — Fitness cart: `relation` mirrored into metaData (write) and read metaData-first
- **Project:** fitness-service (branch `qa`)
- **Trigger:** HTTP — `POST /api/v1/cart/add-to-cart`, `PUT /api/v1/cart/update`, and `GET /api/v1/cart/booking-summary`

### Call chain — WRITE path A: add to cart
1. `FitnessCartController.java:39` → `FitnessCartController.add(AddCartItemRequest)` — `@Valid`; `relation` is optional on the DTO.
2. `FitnessCartService.java` → `addToCart(userId, request)` — duplicate-item guard against the active cart.
3. `FitnessCartService.java:411` → builds the item `metaData` map — ← 🔧 MODIFIED: now also `meta.put(UI_MEMBER_RELATION, request.getRelation())`, beside the existing memberName/memberAge puts.
4. `FitnessCartService.java:~418` → `CartAddItemInfo.builder().relation(request.getRelation())` — unchanged; still sent as the first-class field, which cartV2's ADD path does persist.
5. `CartClient.addItems()` → external: `POST https://cart.qa.onsurity.org/cart/api/v2/items`.

### Call chain — WRITE path B: update cart
1. `FitnessCartController.java:46` → `FitnessCartController.update(UpdateCartRequest)`
2. `FitnessCartService.java` → `updateCart(userId, request)` → reads current cart, then `mergeForUpdate(existingItem, request)`
3. `FitnessCartService.java:200` → `mergeForUpdate` copies existing metaData, then patches — ← 🔧 MODIFIED: added `if (request.getRelation() != null) meta.put(UI_MEMBER_RELATION, ...)`, mirroring the memberName/memberAge conditionals.
4. `CartClient.updateItems()` → external: `PUT https://cart.qa.onsurity.org/cart/api/v2/items`
   - ⚠ cartV2 accepts the first-class `relation` on this path and **silently discards it** (VERIFIED by calling cartV2 directly: success envelope, `"relation": null`). The metaData copy is what actually survives.

### Call chain — READ path: booking summary
1. `FitnessCartController.java:60` → `getBookingSummary(userId, lite)`
2. `FitnessCartService.java:~280` → `getBookingSummary` → `cartClient.getCartDetails(userId, FITNESS_SUBSCRIPTION)`
3. → external: `GET https://cart.qa.onsurity.org/cart/api/v2/user/{userId}/product/FITNESS_SUBSCRIPTION`
4. `FitnessCartService.java:~500` → `toFitnessCartItem(CartItemResponse)` — ← 🔧 MODIFIED: `.relation(src.getRelation())` replaced with `.relation(relationOf(src, meta))`.
5. `FitnessCartService.java:533` → `relationOf(src, meta)` — ← ➕ NEW: metaData `relation` wins when non-blank, else falls back to `src.getRelation()` for carts predating the mirror.
6. `FitnessCartService.java:~317` → `fetchGenderByMemberId(userId)` — external: identity/profile service; gender is NOT stored on the cart, it is enriched live per request (best-effort, WARN + null on failure).
7. `FitnessCartService.java:~310` → builds `MemberDetailDTO{memberId, name, relation, gender, age}`; DTO is `@JsonInclude(NON_NULL)` so any null member field is omitted from the JSON entirely.

### Boundaries crossed
- fitness-service → cartV2 (sync HTTP; add persists `relation`, update does not — the reason for this change)
- fitness-service → identity/profile service (sync HTTP, gender enrichment only)

### Notes
- The three write/read points must stay in sync: adding a member field to the summary means writing it in BOTH add and update paths, not just one.
- Existing carts are not migrated. A cart created before this change that has since been patched has `relation` null in both sources and will still render without it — it must be cleared and re-added.
- Not deployed to QA at time of writing; verification so far is the unit suite (692/692) plus the pre-change live evidence of the cartV2 update-path drop.


## 2026-08-16 — OPS booking queue: row selection → bulk eligibility → pre-commit preview
- **Project:** ya-cc-admin-v2 (branch `feature/ops-dashboard`)
- **Trigger:** UI action — operator ticks a row checkbox on `/ops/bookings`, then clicks a bulk verb

### Call chain (in execution order)
1. `pages/ops/OpsBookingQueue.tsx` → `OpsBookingQueue()` — page renders; `rows = list.items` from the queue fetch
2. `hooks/useOpsQueueSelection.ts` → `useOpsQueueSelection(rows)` — owns the selected-id Set   ← ➕ NEW
3. `hooks/useOpsQueueSelection.ts` → `useEffect([visibleKey])` — prunes selected ids that are no longer visible after a tab/filter/page change   ← ➕ NEW
4. `pages/ops/OpsBookingQueue.tsx` → `QueueRow` `<Checkbox onClick>` — captures `shiftKey` into a ref (Radix reports the change, not the event)   ← 🔧 MODIFIED
5. `pages/ops/OpsBookingQueue.tsx` → `QueueRow` `<Checkbox onCheckedChange>` → `selection.toggle(orderId, shiftHeld)`   ← 🔧 MODIFIED
6. `hooks/useOpsQueueSelection.ts` → `toggle()` — single toggle, or fills the range from the anchor row when shift is held   ← ➕ NEW
7. `components/ops/OpsBulkBar.tsx` → `OpsBulkBar({selectedRows})` — renders only when the selection is non-empty   ← ➕ NEW
8. `lib/ops/transitions.ts` → `planBulk(selectedRows, to)` — once per verb per render; splits the selection into eligible / skipped / warned and resolves the gate   ← ➕ NEW
9. `lib/ops/transitions.ts` → `verdictFor(row, to)` — per-row verdict from `MASTER_TRANSITIONS`, with the refusal reason as text   ← ➕ NEW
10. `pages/ops/OpsBookingQueue.tsx` → `onPreview(to)` — sets `previewTarget` + opens the dialog   ← 🔧 MODIFIED
11. `components/ops/OpsBulkPreviewDialog.tsx` → `OpsBulkPreviewDialog()` — re-plans for the chosen target   ← ➕ NEW
12. `lib/ops/transitions.ts` → `bulkTargets(selectedRows)` — union of reachable statuses, ranked by coverage, for the target picker   ← ➕ NEW
13. → external: **none.** The chain terminates at a disabled commit button — no HTTP call is made.

### Boundaries crossed
- None. Everything is in-browser: no network hop, no new API call. The existing queue fetch
  (`getOpsQueue` → `https://orders.qa.onsurity.org/ops/api/v1/orders`) is untouched.

### Notes
- Step 13 is the point of the entry: the flow deliberately dead-ends. `OpsDashboardController`
  exposes 5 `@GetMapping`s and zero write mappings, so an apply call would 404. The button says so
  rather than calling anything.
- Step 8 runs `planBulk` once per verb (3) on every render of the bar. Selections are page-bounded
  (max 20 rows), so this is ~60 pure comparisons — cheap enough not to memoise, and memoising would
  hide staleness bugs when the row set changes underneath.
- Step 3 is the safety property worth preserving: without it, selecting rows and then switching tab
  leaves a bulk action pointed at bookings the operator can no longer see.

## 2026-08-16 — Fitness order create: request validation narrowed to cartId + billingAddressId
- **Project:** fitness-service (branch `qa`)
- **Trigger:** HTTP — `POST /api/v1/order/create` (via gateway: `https://gateway.qa.onsurity.org/fitness/api/v1/order/create`)

### Call chain (in execution order)
1. gateway `https://gateway.qa.onsurity.org/fitness/**` — strips exactly one leading `/fitness`, forwards the remainder to the service. A client path of `/fitness/api/v1/fitness/order/create` arrives as `/api/v1/fitness/order/create`, matches no mapping, and dies at Spring's static-resource handler (`NoResourceFoundException`) → caught by `GlobalExceptionHandler.java:221` fallback → **500**, not 404.
2. `CreateOrderRequest.java` → jakarta bean validation on `@Valid @RequestBody` — ← 🔧 MODIFIED: `@NotBlank` removed from `skuId`/`providerId`/`serviceMode`; `city` field ← ❌ REMOVED. Now only `cartId` (`@NotNull`) and `billingAddressId` (`@NotBlank`) can fail here. Violations → `MethodArgumentNotValidException` → `GlobalExceptionHandler.java:62` → 400 `{field, message}`.
3. `OrderController.java:46` → `OrderController.createOrder(request, userId)` — `userId` injected from JWT via `@AuthUserId` AFTER deserialization, so it can't be spoofed by the body.
4. `FitnessOrderService.java:46` → `createOrder()` — null-guards userId/cartId, sets `request.userId`, builds idempotency key `fitness:order:create:{userId}:{cartId}`.
5. `IdempotentExecutor.execute(key, ...)` — replay returns the cached `OmsData`; a concurrent duplicate is rejected.
6. `FitnessOrderService.java:61` → `CartClient.getCartDetails(userId, "FITNESS_SUBSCRIPTION")`
7. → external: `GET https://cart.qa.onsurity.org/cart/api/v2/user/{userId}/product/FITNESS_SUBSCRIPTION` — cart is the source of truth for item, pricing, contact, totals.
8. `FitnessOrderService.java:63-72` → empty-cart guard, then cartId-mismatch guard (active cart must equal `request.cartId`).
9. `FitnessOrderService.java:75` → skuId-mismatch guard — only fires when the client SUPPLIED a skuId; absent skuId now simply falls through to the cart's. This is the guard that absorbs the validation dropped in step 2.
10. `FitnessOrderService.java:87` → `buildOmsRequest()` → `toOmsItem()` / `toOmsAddress()` / `toTotals()` — each client override resolved via `firstNonBlank(request, cart)`; totals read only from `cart.billSummary` so they can't be spoofed.
11. `FitnessOrderService.java:81` → `OmsClient.createOrder(omsRequest, idempotencyKey)`
12. → external: OMS create-order (same idempotency key forwarded) → returns `orderId` (e.g. `MOSHOW-1068409`).

### Boundaries crossed
- gateway → fitness-service (path-prefix rewrite; the source of the reported 500)
- fitness-service → cart service (sync HTTP, step 7)
- fitness-service → OMS (sync HTTP, step 12)

### Notes
- Steps 1–2 are the only ones the change touches; 3–12 are unchanged and are recorded because the dropped validation is only safe *because* of the guards at steps 8–10.
- Idempotency is on `{userId}:{cartId}` — replaying the same cart returns the original order rather than creating a new one. A new cart is needed for a fresh order.
- Known gap, NOT fixed here: `GlobalExceptionHandler` has no `NoResourceFoundException` handler, so any unmatched route returns 500 instead of 404 (step 1).


## 2026-08-13 — Diagnostics inventory search: ES 8 client → OpenSearch client
- **Project:** backend-wellness-diagnostics (branch `preprod-baremetal`)
- **Trigger:** HTTP — inventory search/browse endpoints in `InventoryController` (`searchTestByName`, `searchAll`, `getTestsGivenCategory`), `InventoryControllerV2` (`searchTestByNameV2`, `getTestsGivenCategoryV2`), `InventoryControllerV3` (`searchTestByNameV3`, `getTestsGivenCategoryV3`)

### Call chain (in execution order)
1. `InventoryController*.java` → `InventoryController*.search*/getTestsGivenCategory*()` — HTTP entry, passes sessionId/search/category — unchanged
2. `InventorySearchService.java` → `InventorySearchService.searchTestByName*/searchAll/getTestsGivenCategory*()` — builds the query: was Elastic `elc.NativeQuery` + `co.elastic` DSL, now `osc.NativeQuery` + `org.opensearch.client.opensearch` DSL; `match.query()`/`term.value()` args wrapped in `FieldValue.of(...)`        ← 🔧 MODIFIED
3. `InventorySearchService.java` → `InventorySearchService.executeSearchQuery/V2/V3()` — runs `elasticsearchOperations.search(query, entity)`; the injected `ElasticsearchOperations` bean is now spring-data-opensearch's `OpenSearchTemplate` (wired by `OpenSearchDataAutoConfiguration` from `opensearch.*` properties) instead of Boot's ES 8 `ElasticsearchTemplate`        ← 🔧 MODIFIED (bean implementation swapped via dependency change, call site unchanged)
4. → external: OpenSearch indices `lab_test_v1` / `lab_test_v2` (was Elastic Cloud); nested queries on `providers` / `testsIncluded`
5. `UserSessionService.getUserSession()` (Redis session) and `transactionDataService` (Redis cart flags) — unchanged

### Boundaries crossed
- service → search cluster: HTTP 9200, client changed from elasticsearch-java 8.11 (product-check, refuses OpenSearch) to opensearch-java 2.15
- `LabTestElasticSearchRepository`/V2 (Spring Data repositories) ride the same swapped client; interfaces unchanged

### Notes
- Query semantics intended 1:1; the DSL builders mirror each other. Risk: indices created with dynamic mappings type `providers`/`testsIncluded` as `object`, not `nested` — nested queries then silently return nothing; mappings must be created explicitly before cutover.
- `application.properties` now excludes Boot's non-reactive ES auto-configs so only the OpenSearch auto-config wires the bean.
- **Project:** backend-wellness-consultation
- **Trigger:** HTTP booking flow — consultation order creation after payment (BookingService V2 flow)

### Call chain (in execution order)
1. `BookingService.java` → `BookingService.createConsultationOrderV2()` — creates the order, then requests partner allocation
2. `OrderService.java` → `OrderService.generateRedirectionUrl()` — resolves SKU/speciality, delegates vendor selection
3. `ProviderFactoryService.java` → `ProviderFactoryService.selectPartnerOrderNew()` — mode-based routing entry point        ← 🔧 MODIFIED
   - video SKU → `selectVideoPartner()` (Oncare-first for GP, else LetsDoc) — unchanged
   - audio (phone) SKU → ~~`selectAudioPartner()` (Oncare availability check → Oncare or fallback)~~ — commented out        ← ❌ REMOVED (commented, code retained)
   - all non-video SKUs (audio, chat, …) → `selectByRuleEngine()` — audio now always takes this path
4. `ProviderFactoryService.java` → `ProviderFactoryService.selectByRuleEngine()` — RuleEngine picks eligible vendor by weightage
5. → external: partner API (`<vendor>Service.placeOrder`) for the selected vendor; Redis weightage counters via `WeightageBasedAssignment`

### Boundaries crossed
- consultation-service → Oncare partner API: **no longer crossed for audio**; only crossed for video GP flow
- consultation-service → rule-engine-selected partner API (Medibuddy/etc.) for all audio orders

### Notes
- `selectAudioPartner`, `isAudioMode`, and OncareService audio methods (`resolvePatientPhone`, `checkAvailability`, instant-booking DTOs) remain compiled but unreachable from the audio path — re-enabling is a 3-line uncomment.
- Video routing and `isOncareEnabled()` DB gating untouched.
- 4 audio-Oncare tests in `ProviderFactoryServiceTest` are `@Disabled`; suite verified green on JDK 17.


<!-- Entries below this line, newest first -->

## 2026-09-05 — Dedicated chief-complaint update on OMS (backend-wellness-oms)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `POST /order/api/v3/order/{orderId}/chief-complaint` body `{chiefComplaint}`

### Call chain (in execution order)
1. `OrderControllerV3.updateChiefComplaint()` — path orderId + body chiefComplaint   ← ➕ NEW
2. `OrderServiceV3.updateChiefComplaint(orderId, chiefComplaint)`   ← ➕ NEW
3. `loadOrder()` → `ordersEntityV2Repository.findAllByMasterOrderId()` — load order (404 if missing)
4. `parseJson(order.getMetadata())` → merge `consultationDetails.chiefComplaint` (preserve link/pin + other keys)
5. `order.setMetadata(...)` → `ordersEntityV2Repository.save(order)` — persist
6. (read path) `GET /order/api/v3/order/{id}/details` → `buildConsultationDetails` returns `chiefComplaint`

### Notes
- No status required (vs /update/status). Read-modify-write merge, so meeting link/pin and other metadata survive. Single-purpose endpoint, so no wholesale consultationDetails overwrite.

## 2026-09-04 — Oncare cancellation API integration (doctor-consultation-service)
- **Project:** doctor-consultation-service
- **Trigger:** user cancel of an instant Oncare consult → `POST /dc/api/v1/order/cancel`

### Call chain (in execution order)
1. `BookingCancellationService.doCancelBooking()` → `resolveBookingProvider(booking)` = ONCARE (routing fix)
2. `partnerFacade.cancelByType(ONCARE, cancelRequest)`
3. `ResilientGatewayDecorator.cancel()` → `delegate.cancel()`   (resilience wrapper)
4. `OncareGateway.cancel(CancelConsultationRequest)`   ← ➕ NEW (was AbstractPartnerGateway.cancel → adapter throws UnsupportedOperationException)
5. `OncareAdapter.getCancelUrl(bookingRef)` — builds `{baseUrl}/v1/partner/bookings/{bookingRef}/cancel`   ← ➕ NEW
6. → external: `POST .../{bookingRef}/cancel` body `{cancellation_reason_key, cancellation_reason_text}` → `OncareCancelResponse`
7. returns `ConsultationBookingResponse(success=true)` → cancel flow proceeds to `omsClient.updateOrderStatus()` (CANCELLED)

### Notes
- Path-based URL, so it overrides cancel() like forwardUserDocuments rather than using the static-URL adapter template. reason_key is a fixed default ("OTHER") pending confirmation of Oncare's enum.

## 2026-09-04 — Cancel routes to booking's actual partner (doctor-consultation-service)
- **Project:** doctor-consultation-service
- **Trigger:** HTTP `POST /dc/api/v1/order/cancel` (gateway) → `/api/v1/order/cancel`

### Call chain (in execution order)
1. `OrderController.cancelBooking()` → `BookingCancellationService.cancelBooking()` → `doCancelBooking()`
2. `omsClient.fetchOrderDetails()` — load OMS order (business-rule state)
3. `bookingService.findByOrderId()` — load DC booking (holds meetInfo.partnerProvider)
4. `DoctorIntegrationResolver.resolveBookingProvider(booking)` — instant → meetInfo.partnerProvider; else doctor-listing routing   ← 🔧 MODIFIED (was `integrationResolver.resolve(doctorId, providerId)` → ZOHO for instant)
5. `partnerFacade.cancelByType(providerName, req)` → e.g. `OncareGateway`/`AbstractPartnerGateway.cancel` → partner cancel API (now the correct partner)
6. `omsClient.updateOrderStatus()` — mark OMS order/children CANCELLED
7. `releaseSlotOnImmediateCancel()` — set booking slotState RELEASED (immediate cancel)

### Notes
- Same `resolveBookingProvider` now used by `UserDocumentService` document-forward (dedup). Root cause of the 500: step 4 defaulted to ZOHO for instant, so step 5 called Zoho with an Oncare booking → Zoho 200 for an unknown booking → parse throws → 500, and step 6 never ran.

## 2026-08-16 — OPS Dashboard booking detail (admin-v2 FE to OMS)
- **Project:** ya-cc-admin-v2
- **Trigger:** Ops opens `/ops/bookings/:orderId` (from the sidebar lookup, a child-line link, or a pasted deep link)

### Call chain (in execution order)
1. `App.tsx` -> route `/ops/bookings/:orderId` -> lazy `OpsBookingDetail`  <- ➕ NEW
2. `pages/ops/OpsBookingDetail.tsx` -> `useParams()` -> `orderId`  <- ➕ NEW
3. `hooks/useAsyncFetch.ts` -> `useAsyncFetch(getOpsOrderDetail)` — existing hook, unchanged
4. `api/services/ops.api.ts` -> `getOpsOrderDetail(orderId)`  <- ➕ NEW
5. `api/ops-client.ts` -> `opsHttp.get()` — request interceptor attaches `Authorization: Bearer`; unwraps `{meta,data}` and REJECTS when `meta.isSuccess === false` (OMS returns HTTP 200 on handled failures)  <- ➕ NEW
6. -> external: `GET https://orders.qa.onsurity.org/ops/api/v1/orders/{orderId}` (host from `OPS_BASE_URL` in `api/gateway.ts`)  <- ➕ NEW
7. *(in parallel, step 3 repeated)* `getOpsOrderTimeline` -> `GET /ops/api/v1/orders/{orderId}/timeline` — a separate fetch so a slow or failing audit query never blocks the detail
8. render -> `components/ops/OpsOrderLines.tsx` / `OpsPaymentSplit.tsx` / `OpsTimeline.tsx`  <- ➕ NEW

### Boundaries crossed
- Browser -> **OMS directly** (NOT via `backend-platform-apigateway`; no `/oms/**` gateway route exists). Cross-origin; `withCredentials` off.
- Backend chain continues in backend-wellness-oms — see its flow entry of the same date.

### Notes
- Read-only: no mutation endpoint is called or rendered. Action buttons are deliberately absent until WE-1939.
- Timeline actors display as "system" because the backend reports `SYSTEM` for every event until `ops_action_log` exists.
- Sidebar: the item was added to the EXISTING "Operations" group — creating a second group with that label broke `Sidebar.test.tsx`, which pins the documented section list.
## 2026-08-16 — OPS Dashboard booking detail + timeline (read path)
- **Project:** backend-wellness-oms
- **Trigger:** HTTP `GET /ops/api/v1/orders/{orderId}` and `GET /ops/api/v1/orders/{orderId}/timeline` (called by the OPS Dashboard FE through the API gateway)

### Call chain (in execution order) — detail
1. `controller/OpsDashboardController.java` → `OpsDashboardController.getOrderDetail(orderId)` — logs + delegates  ← ➕ NEW
2. `service/ops/OpsDashboardService.java` → `OpsDashboardService.getOrderDetail(id)` — `@Transactional(readOnly = true)`  ← ➕ NEW
3. `repository/OrdersEntityV2Repository` → `findAllByMasterOrderId(id)` — → external: DB `oms.orders`
4. *(only if step 3 returns null)* `repository/ChildOrdersEntityV2Repository` → `findByChildOrderIdIn([id])` — → external: DB `oms.child_orders`; then `child.getOrdersByMasterOrderId()` lazily loads the parent
5. `repository/ChildOrdersEntityV2Repository` → `findByOrdersByMasterOrderId_MasterOrderId(masterOrderId)` — all lines; narrowed to the one requested child when step 4 fired
6. `repository/OrderPaymentDetailsRepository` → `findByOrderId(masterOrderId)` — → external: DB `oms.order_payment_details`; filtered to the shown lines
7. `repository/OrderDocumentRepository` → `findByOrderId(masterOrderId)` — → external: DB `oms.order_documents`; active only, member-scoped on a child view
8. `OpsDashboardService.buildMember()` — parses child `metadata` JSON (`patientDetails` → `memberDetails` → `testDetails.members[]` → top level); unparseable JSON logs a warning and yields null, never throws
9. `utils/ResponseUtilV2` → `getSuccessResponse(dto)` — wraps in the standard `APIResponse{meta,data}`

### Call chain (in execution order) — timeline
1. `controller/OpsDashboardController.java` → `getTimeline(orderId)`  ← ➕ NEW
2. `service/ops/OpsDashboardService.java` → `getTimeline(id)` — same master-or-child resolution as steps 3–4 above  ← ➕ NEW
3. `repository/OrdersAuditRepository` → `findByMasterOrderIdOrderByAuditTimestampDesc` — → external: DB `oms.orders_audit`
4. `repository/ChildOrdersAuditRepository` → `findByChildOrderIdOrderByAuditTimestampDesc` — per child — → external: DB `oms.child_orders_audit`
5. `repository/OrderPaymentDetailsAuditRepository` → `findByOrderIdOrderByAuditTimestampDesc` — → external: DB `oms.order_payment_details_audit`
6. `OpsDashboardService.orderEvents/childEvents/paymentEvents()` — rows are reversed to oldest-first, then consecutive snapshots are diffed; an event is emitted only where a watched field actually changed (payment legs are grouped by `childOrderId|paymentType` so each leg diffs independently)
7. merge + sort ascending by timestamp → `ResponseUtilV2.getSuccessResponse`

### Boundaries crossed
- API gateway → OMS (`/ops/**` is NOT user-scoped, unlike `/order/api/v2|v3`)
- OMS → PostgreSQL schema `oms` only. No downstream service calls, no queue publishes, no writes.

### Notes
- Read-only by design: all mutations (confirm / reschedule / cancel / override / manual order) stay in the separate audited state-machine endpoints (WE-1939, WE-1949).
- No `SecurityFilterChain` exists in `omsV2`, so nothing yet distinguishes an ops caller — `/ops/**` must not be publicly exposed until WE-1938 adds it. Called out in the controller javadoc.
- Timeline actor is always `SYSTEM`: the audit tables carry no actor/reason columns.

## 2026-08-14 — treatment sync keys children by appointment + procedure
- **Project:** dental-service (branch `feat/treatment-plan-children`)
- **Trigger:** HTTP `POST /api/v1/callbacks/mdp` — `treatment/sent_for_auth` | `treatment/new_procedure_added`

### Call chain (in execution order)
1. `CallbackController.java` → `mdpCallback()` — binds `MdpCallback`
2. `CallbackServiceImpl.java` → `handleCallback()` — `by-partner-booking(appointmentid)`; **fails 503 for an appointment id no child carries** (known gap)
3. → external: OMS `POST /order/api/v2/partner/by-partner-booking`
4. `CallbackServiceImpl.java` → `handleTreatment()` — latch when absent, then delegates
5. → external: OMS `GET /order/api/v2/details/{orderId}`
6. `TreatmentPlanChildSync.java` → `sync()` — indexes procedure children by `metadata.treatmentProcedureId`; per plan procedure: known → `refreshOf()` (update in place, or null = no write), unclaimed tentative pick → claim, otherwise → new row   ← 🔧 MODIFIED
7. `TreatmentPlanChildSync.java` → `refreshOf()` — partner_booking_id when the visit changed + metadata when the detail changed; NO status/partner_status   ← ➕ NEW
8. → external: OMS `POST /order/api/v2/update/status` — claims/refreshes/drops, each carrying `partnerBookingId = callback.appointmentid`
9. → external: OMS `POST /order/api/v2/child/add` — new procedure rows, now stamped with the appointment id   ← 🔧 MODIFIED

### Knock-on path (why a guard was needed)
1. `POST /api/v1/callbacks/mdp` — `appointment/confirmed` (and rescheduled / clinic_update / patient_shown)
2. `CallbackServiceImpl.java` → `handleAppointment()` → `sameForEveryChild()` — now filters the by-partner-booking items to the CONSULTATION SKU   ← 🔧 MODIFIED
3. → external: OMS `POST /order/api/v2/update/status` — consultation line only; treatment lines omitted → untouched

### Notes
- Step 2 is the routing bottleneck: order resolution happens before any handler, so a brand-new appointment id fails the whole callback (no row is created, MDP retries forever).
- Without the step-2-of-the-knock-on-path guard, procedure children (which now share the appointment's partner_booking_id) would be flattened to CONFIRMED/RESCHEDULED by appointment events, wiping AWAITING_APPROVAL and the partner_status the cancel gate reads.
- Replay safety is now two-layered: unchanged procedure → `refreshOf` returns null (no item); no items and no adds → no OMS call at all.


## 2026-08-14 — prescription webhook appends to a per-member document list
- **Project:** dental-service (branch `feat/treatment-plan-children`)
- **Trigger:** HTTP `POST /api/v1/callbacks/mdp` with `event=prescription`, `type=new_prescription_uploaded` (MDP webhook, one per uploaded file)

### Call chain (in execution order)
1. `CallbackController.java` → `mdpCallback()` — binds `MdpCallback` (`prescription_url`)
2. `CallbackServiceImpl.java` → `handleCallback()` — resolves the order via OMS by-partner-booking (appointmentid → partner_booking_id)
3. → external: OMS `POST /order/api/v2/partner/by-partner-booking`
4. `CallbackServiceImpl.java` → `handlePrescription()` — url-present guard, fetches details, delegates   ← 🔧 MODIFIED (was the single-url writer)
5. → external: OMS `GET /order/api/v2/details/{orderId}` — child metadata + order metadata read
6. `PrescriptionRecorder.java` → `record()` — matches the attending child on partner_booking_id, dedupes by url, appends `{url, treatmentId, uploadedAt}`, sums the order-wide count, builds the order roll-up   ← ➕ NEW
7. → external: OMS `POST /order/api/v2/update/status` — per-child `metadata` (whole merged map) + `reportUrl` (newest url); order `metadata.prescriptionStatus/lastPrescriptionAt/prescriptionCount`; master status echoed unchanged

### Boundaries crossed
- MDP → dental (public webhook path); dental → OMS (by-partner-booking, details, update/status)

### Notes
- Children whose `partner_booking_id` differs are OMITTED from `items` → untouched, so one member's prescription never lands on another's line.
- Replay path: url already present on the child (or in `unmatchedPrescriptions`) → returns BEFORE step 7, zero writes.
- No status transitions on this path; `report_url` is the newest document, `metadata.prescriptions` is the full history.
- Metadata serialization failure propagates (throws) → 5xx → MDP retries, rather than writing a map without the list and erasing history.


## 2026-08-13 — provider-list gains `search` param (provider-name prefix filter)
- **Project:** healthcheck-backend-service (branch `fix/healthians-token-ttl-1h`)
- **Trigger:** HTTP `GET /api/v1/providers/provider-list?serviceMode=...&search=<text>` (Android app search box)

### Call chain (in execution order)
1. `ProviderController.java` → `ProviderController.listProviders()` — validates params, builds filter request; now also reads optional `search` param onto it        ← 🔧 MODIFIED
2. `ProviderController.java` → `ProviderController.resolvePackageCodesFromCart()` — cart skuIds become the package filter
3. → external: cart service API (`CartService.getCartSummary`) — user's cart items
4. `ProviderListingFilterRequest.java` — DTO carrying filters; new `search` field        ← 🔧 MODIFIED
5. `ProviderListingSearchService.java` → `filterProviders()` — builds ES NativeQuery (sorts by geo/price, paginates)
6. `ProviderListingSearchService.java` → `applyFilters()` — bool query; now adds `match_phrase_prefix` on `providerName` when `search` non-blank, before city/geo/package/price filters        ← 🔧 MODIFIED
7. → external: Elasticsearch index `global_catalog_hc_providers` (QA: 192.168.1.119:9200)
8. `ProviderListingSearchService.java` → `applyPricing()` — enriches hits with catalog pricing
9. → external: catalog service pricing API (`ProviderService.fetchPricing`)

### Notes
- Blank/absent `search` leaves the query identical to before — purely additive.
- Prefix matches any word in the name ("health" → "Orange Health Bengaluru"); verified live on QA ES.

## 2026-08-12 — prescription webhook stores report link on the child
- **Project:** dental-service (branch `feat/treatment-plan-children`)
- **Trigger:** HTTP `POST /api/v1/callbacks/mdp` with `event=prescription` (MDP webhook, e.g. `new_prescription_uploaded`)

### Call chain (in execution order)
1. `CallbackController.java` → `mdpCallback()` — binds `MdpCallback` (`prescription_url` alias added)   ← 🔧 MODIFIED (DTO only)
2. `CallbackServiceImpl.java` → `handleCallback()` — resolves order via OMS by-partner-booking
3. → external: OMS `POST /order/api/v2/partner/by-partner-booking`
4. `CallbackServiceImpl.java` → `handlePrescription()` — url-present guard; fetches details; children with `partnerBookingId == appointmentid` → items with `reportUrl`; none matched → order metadata `prescriptionUrl` fallback   ← 🔧 MODIFIED (was TODO no-op)
5. → external: OMS `GET /order/api/v2/details/{orderId}`
6. → external: OMS `POST /order/api/v2/update/status` — `child_orders.report_url` written (status echoed, no move)

### Boundaries crossed
- MDP → dental (webhook, public path); dental → OMS (by-partner-booking, details, update/status)

### Notes
- No status transitions anywhere on this path; re-delivery rewrites the same URL (idempotent).
- Callback with no/blank URL → logged and ignored, zero OMS writes.


## 2026-08-12 — treatment webhook now syncs plan → child orders
- **Project:** dental-service (branch `feat/treatment-plan-children`)
- **Trigger:** HTTP `POST /api/v1/callbacks/mdp` with `event=treatment`, `type=sent_for_auth|new_procedure_added` (MDP webhook)

### Call chain (in execution order)
1. `CallbackController.java` → `CallbackController.mdpCallback()` — binds `MdpCallback` (proclist now actually binds — `@JsonAlias` fix)   ← 🔧 MODIFIED (DTO only)
2. `CallbackServiceImpl.java` → `handleCallback()` — resolves order via OMS by-partner-booking (appointmentid → partner_booking_id)
3. → external: OMS `POST /order/api/v2/partner/by-partner-booking`
4. `CallbackServiceImpl.java` → `handleTreatment()` — fetches details; stamps `treatmentPlanReceivedAt` latch only when absent; NO LONGER early-returns when latched   ← 🔧 MODIFIED
5. → external: OMS `GET /order/api/v2/details/{orderId}` (child metadata now read too)
6. `TreatmentPlanChildSync.java` → `sync()` — partitions children (tracked / tentative), walks proclist: claim (a), add (b), drop (c on sent_for_auth only)   ← ➕ NEW
7. → external: OMS `POST /order/api/v2/update/status` — claimed picks → AWAITING_APPROVAL + merged child metadata JSON; dropped picks → CANCEL_REQUESTED (master status echoed back unchanged)
8. → external: OMS `POST /order/api/v2/child/add` — doctor-added procedures → new AWAITING_APPROVAL child rows (₹0-collected)

### Boundaries crossed
- MDP → dental (webhook, public path); dental → OMS (three S2S calls: by-partner-booking, details, update/status + child/add)

### Notes
- Idempotent on replay: children already carrying `metadata.treatmentProcedureId` are skipped, so a re-delivered webhook makes zero OMS writes.
- OMS `update/status` item.metadata REPLACES `child_orders.metadata` verbatim (OrderServiceV2:4732) — the sync serializes existing-child-metadata + new keys merged.
- Latch write and plan sync are separate OMS writes; a failure between them leaves the latch set and the plan unsynced — the next webhook replays the sync (latch block no longer returns early).
- Error path: sync exceptions propagate → controller 5xx → MDP retries; replays are safe (see idempotency).


## 2026-08-12 — Partner audio number added to doctor_assigned WhatsApp comms
- **Project:** backend-wellness-consultation
- **Trigger:** HTTP `POST /callback/v2/practo` — Practo partner callback with status ALLOCATED (audio doctor assigned)

### Call chain (in execution order)
1. `CallbackV2Controller.java` → `CallbackV2Controller.handlePractoCallback()` — receives Practo callback payload
2. `CallbackV2Service.java` → `CallbackV2Service.processPractoCallback()` — resolves order, maps Practo status
3. `CallbackV2Service.java` → `CallbackV2Service.handleOrderUpdatesAndNotifications()` — `case ALLOCATED`: saves doctor details; audio path (no video allocation) picks the Practo-assigned WhatsApp branch
4. `OrderUtils.java` → `OrderUtils.sendWhatsAppPractoDoctorAssigned()` — builds positional params `{{1..6}}` for template `doctor_consult_practo_assigned`        ← 🔧 MODIFIED (added param `"6"`)
5. `OrderUtils.java` → `OrderUtils.resolvePartnerAudioNumber()` — reads `ordersEntity.partnerByPartnerId.providerId`; PD8 (Oncare) → `oncare-audio-number`, else `practo-audio-number` from `ApplicationProperties`        ← ➕ NEW
6. `CommunicationService.java` → `CommunicationService.sendWhatsApp()` — publishes the WhatsApp comms request (unchanged)
7. → external: `partner_details` table via lazy `orders.partner_id` join; WhatsApp template `doctor_consult_practo_assigned` now expects `${6}`

### Boundaries crossed
- Partner (Practo) → consultation-service HTTP callback; consultation-service → communication pipeline via `CommunicationService.sendWhatsApp`

### Notes
- Method is only invoked from the Practo callback ALLOCATED branch today; Oncare audio orders (GP audio routed to Oncare since commit 5fb58e84) reach doctor-assigned comms via `handleOncareBookingConfirmed`, which currently sends only `sendWhatsAppVideoDoctorAssigned` — the partner-aware `{{6}}` makes this method correct if/when Oncare audio callbacks are wired to it.
- The WhatsApp template on Karix must be updated to the 6-variable version before/with this deploy, else sends with 6 params against a 5-var template may be rejected.
