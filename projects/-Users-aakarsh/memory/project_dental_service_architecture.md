---
name: Dental Service Architecture & Roadmap
description: Onsurity Dental (MDP partner) — state-ownership decision (OMS owns orders/money, dental owns treatment/authorization), top-ups as linked OMS orders, master roadmap location
type: project
originSessionId: 3557da55-60eb-4ed1-a011-15b5cc1b917f
---
# Onsurity Dental — dental-service architecture (decided 2026-08-04)

**Context:** `~/Desktop/dental-service` implements the Onsurity Dental PRD
(https://onsurity.atlassian.net/wiki/x/AYDhPw, owner Ananya Prabhu, eng Vikas Kumar Gupta).
Partner = MyDentalPlan (MDP); API doc = Google Doc `1gCzDm_D6-LMrjAC0FW_nmXNe1dZJ6w5u`; Postman
collection in ~/Downloads. Master roadmap:
`dental-service/docs/superpowers/plans/2026-08-04-dental-phase1-master-roadmap.md` (9 phases P0–P8).

**Key decision — state ownership (follows doctor-consultation-service pattern):**
- OMS (`backend-wellness-oms`) owns orders, payments, wallet (Kafka hold/consume/release/refund), refunds.
- dental-service gets a SLIM local MySQL DB (Flyway) owning only what OMS can't:
  `dental_booking` (partner refs, slot, reschedule sub-state, tentative_procedures ₹0 JSON snapshot),
  `treatment` + `treatment_procedure` (per-procedure approve/reject, **locked_price**, batch_no),
  `top_up_order_link`, `webhook_event_log`, `booking_audit_log`.
- PRD states PENDING_AUTH/TOP_UP_DUE/IN_TREATMENT are dental-local booking states; coarse mirror to
  OMS MasterOrderStatusV2 (CONFIRMED/PARTIALLY_COMPLETED/FULFILLED/CANCELLED/NO_SHOW).
- **D1a (preferred enhancement):** ask OMS team to APPEND PENDING_AUTH/TOP_UP_DUE/IN_TREATMENT to
  MasterOrderStatusV2 (Java enum + MySQL native-enum column `OrdersV2Entity:100`; append = metadata-only
  ALTER). Verified feasible: PRESCRIPTION_VALIDATION precedent; OMS does NO transition validation
  (`validateOrderStatus` only checks valueOf, OrderServiceV2:4194) so the guard stays in dental;
  getActiveOrders/redemption/invoice logic unaffected. Non-blocking — mirror-skip is the fallback;
  when it lands, only OmsStatusMapper grows 3 identity entries. Do NOT send the values before OMS
  adds them (validateOrderStatus 400s unknown names).
- **Top-ups:** OMS supports only ONE collection per order and no post-creation line items (verified
  2026-08-04), so each approved procedure batch = a NEW OMS order linked via metadata
  (parentOrderId, treatmentId, batchNo). Needs OMS-team confirmation; zero OMS code change.

**Why:** doctor-consultation-service verified to keep only `BookingEntity` locally and delegate all
order/payment lifecycle to OMS; duplicating money movement in dental would violate the established
platform pattern and re-build what OMS already does.

**How to apply:** any dental-service implementation work should follow the master roadmap phases;
never add PG/wallet calls to dental-service; new MDP wire calls go in `service/partner/mdp/*` behind
`PartnerAdapter`.

**Base branch (updated 2026-08-04):** all work builds on `origin/task/WE-1807-PP` (tip 04cfa95,
pushkaraj7445, Jul 20) — it already has CallbackController (`POST /api/v1/callbacks/mdp`) with the
MDP appointment family handled statelessly via OMS `getByPartnerBooking` (that OMS endpoint EXISTS —
earlier claim it didn't was wrong), plus `enums/OrderStatus` (PENDING_CONFIRMATION/CONFIRMED/...)
replacing SUCCESS/FAILED; book success posts PENDING_CONFIRMATION + child ENROLLED. Branch is
1 ahead / 4 behind qa. Known branch defects: AuthFilter hardcodes authEnabled=false (P0 Task 0
reverts); MdpCallback DTOs are flat camelCase vs MDP's lowercase+nested t_detail wire format
(HYPOTHESIS of binding failure — P2 fixes with @JsonProperty; kill test = replay Postman payload).
Treatment/prescription handlers are TODO stubs; invoice event missing; patient_noshow TODO.

**E2E PASSED 2026-08-06 (local dental + local OMS feature branch + QA infra):** full chain
cart 1283 → order MOSHOW-1068040 → payment OS-PAY-0508261n17r2BKxW171L confirmed → MDP appointment
48056 CONFIRMED (then cleanup-cancelled). Test fixtures: user 6687e28674ecbb001d51a947 (DC-E2E-Flow
skill JWT), member self b4537825-…, sku 6a466d6df6aecdda1ecb9d72, ES provider 6a54e421… (clinic
3514/doctor 3355), MDP member 58236/patient 78086 (mobile 9988770147). DENTAL payment onboarding:
OMS branch feature/dental-payment-salt-key + config_props row 43 + payments client_info row 94 +
access_control row 37 (INITIATE_PAYMENT) — access_control row was the OS_PAY_4102 fix. Bugs fixed in
dental: MDP memberid must be NUMERIC id not TPATPA… code (MdpCustomer.id); enrichPricing null-safe
vendor-id merge (catalog pricing API returns NO vendorProviderId/vendorDoctorId — catalog contract
gap, ask 3b); MDP book needs >3s read timeout (3c).

**TEAM STATUS SCHEME (Aakarsh, 2026-08-06 — TO IMPLEMENT):** member-facing statuses:
CONSULTATION_BOOKED (after /orders/book; unchanged by ALL appointment callbacks incl. confirmed —
only partner_status detail updates) → member accepts plan = APPOINTMENT_BOOKED / rejects =
APPOINTMENT_REJECTED (NOT cancelled — consultation retained per PRD §11.7).
**Procedure-webhook handling (procedures AS OMS CHILD ORDERS, not only dental-local):** on MDP
treatment webhook (sent_for_auth/new_procedure_added): fetch order details, match procedures by SKU:
(a) procedure matches existing child (user's tentative pick) → child status AWAITING_APPROVAL;
(b) NEW procedure not in order → INSERT new child_order row, status AWAITING_APPROVAL;
(c) user-picked procedure absent from webhook → child PENDING → CANCEL_REQUESTED;
(d) master order stays CONFIRMED throughout.
**OMS changes this needs:** AWAITING_APPROVAL added to ChildOrderStatus enum (CANCEL_REQUESTED
already exists); an API/path to ADD child orders post-creation (OMS today has none — verified);
child rows for ₹0-pending procedures priced only on approval.

**AUTO-BOOKING TRIGGER (implemented + E2E-verified 2026-08-06, both repos branch WE-1824):** on
payment SUCCESS, OMS PaymentConfirmationMessageListener posts DownstreamServiceEvent to dental
`POST /api/v1/orders/confirm` (public S2S path, no JWT) with items filtered to ONLY the consultation
SKU (`dental-consultation-sku-id` = dental's `app.cart.consultation-sku-id` =
6a72e302aa9e53c86cb27ca6; fails closed). OMS: dental-service-base-url (env-gated, empty on QA until
dental deploys) + dental-booking-api + DENTAL case in getDownStreamServiceUrl +
CartMetaData.providerId persisted to orders.metadata and forwarded as event.providerId (OMS create
DTO metaData is a TYPED POJO — unknown keys are dropped, that's why providerId was missing before).
Dental: OrderService.confirm maps event→BookAppointmentRequest, resolves vendorProviderId +
vendorDoctorId from the ES provider doc (findById; vendorDoctorId=3355 added MANUALLY to QA doc —
catalog must populate it, extends ask 3b), converts slot UTC-ISO → IST dd/MM/yyyy HH:mm for MDP.
Proof: MOSHOW-1068048 (children: procedure COSHOW-1068049 + consultation COSHOW-1068050) → OMS log
"filtered 2 child item(s) to 1" → MDP appt 48066 CONFIRMED 12/08/2026 16:45 → cleanup-cancelled.
Consultation auto-attach happens on cart UPDATE only (not add). salt-key branch merged into WE-1824
(fast-forward). HARDENED to DC-parity same day (duplicate payment-confirm double-booking reproduced
live as appt 48067 first): (1) dental Redis IdempotentExecutor around confirm (key
order:confirm:{orderId}, fail-open) + OMS skips DENTAL trigger when vendor_booking_id set; (2) child
success status ENROLLED→PENDING + partner_status CONSULTATION_BOOKED (ENROLLED silently no-oped —
not in OMS enum); (3) OMS marked FAILED only on definitive UNPROCESSABLE rejection (never on
timeout/transport/"Duplicate appointment"). All three verified live: MOSHOW-1068051→appt 48069,
duplicate confirms replayed/skipped, child PENDING/CONSULTATION_BOOKED. Pre-existing OMS test debt found: PaymentConfirmationMessageListenerTest was missing
a ZohoDeskClient @Mock (31 failures on base — fixed); AppUtilTest labtest/offers 2 failures remain
pre-existing. Child rows still stay CREATED after book (dental sends ENROLLED which OMS enum lacks —
open).

**TWO-PURCHASE MODEL (corrected + implemented 2026-08-07, docs/dental-status-mapping.md §2):**
consultation and appointment are separate purchases. O1 checkout charges ONLY the consultation
(dental sends consultation-only `totals.payable`; OMS charges exactly payable — OrderServiceV2:4004;
before fix members were charged ₹3500 incl. tentative procedure). Doctor-created appointment A2 →
paid via linked order O2 (`metaData.appointmentId`) → OMS trigger skips the consultation filter →
dental calls MDP **updateappointment** (ACTION_RESCHEDULE wire) to confirm A2, NOT new_appointment.
E2E-proven: O1 MOSHOW-1068057 ₹500 → appt 48071 stamped as child partner_booking_id; O2
MOSHOW-1068060 ₹3000 → updateappointment(48071) → CONFIRMED/APPOINTMENT_BOOKED, no new appointment.
Key verified facts: OMS S2S create REQUIRES cartId + cartItemId (reuse O1's); child_orders.
partner_booking_id is the webhook join key (by-partner-booking joins on it); update/status can
stamp it per child; MdpCallback wire format is lowercase + nested t_detail (samples are the spec —
old camelCase DTO never bound, fixed with @JsonAlias); /api/v1/callbacks now in public-paths;
AWAITING_APPROVAL added to OMS Java enum (DB enum already had it). NEXT: webhook treatment handler
auto-creating O2 + O1 child transitions (AWAITING_APPROVAL/CANCEL_REQUESTED) + member accept/reject
APIs; open with MDP: proclist price fields, updateappointment confirm-status value (configurable
`app.partner.mdp.confirm-appointment-status`, default "Confirmed", UNVERIFIED).

**SAME-ORDER CHILD MODEL (revised per Aakarsh 2026-08-07, E2E-proven):** doctor-created appointment
A2 becomes a NEW CHILD ROW under the ORIGINAL order (not a separate member-facing order) via the
NEW OMS API `POST /order/api/v2/child/add` (built: OrderServiceV2.addChildOrders — validates
order+user, "C"+generateUniqueOrderId, quoted price on child, ₹0-collected, order totals/payment
untouched, default status AWAITING_APPROVAL, stamps partner_booking_id). Money still rides a hidden
payment-vehicle order (OMS one-collection-per-order verified: initiatePayment private to create,
single payment_txn_id — child-level collection is the OMS-team ask). Dental confirm follow-up now
also FINALIZES the original order's appointment child via by-partner-booking(A2) → CONFIRMED/
APPOINTMENT_BOOKED; payment-order children are NOT stamped with partner_booking_id (join must
resolve to O1's child). E2E: O1 MOSHOW-1068067 (₹500, A1=48073) + child COSHOW-1068070
AWAITING_APPROVAL/48074 added under O1 → payment order MOSHOW-1068071 ₹3000 → updateappointment
(48074) → O1 child CONFIRMED/APPOINTMENT_BOOKED, O1 master CONFIRMED. by-partner-booking returns
only the matching child (findByMasterOrderIdAndPartnerBookingId) — precise join.

**Open items:** deploy OMS salt-key branch to QA; catalog vendor-id gap (3b); MDP read timeout (3c);
MDP webhooks have NO signature mechanism (PRD mandates one) and no reschedule_confirmed/denied
events — raised-with-MDP pending (contact Manjunath Shidling, manjunathshidling@mydentalplan.in);
D4 notifications channel undecided; OMS expired-wallet-refund behaviour (PRD FR-PAY-8) unverified.
