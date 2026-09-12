---
name: project_dc_doctor_snapshot
description: "DC doctor snapshot in cart+order metadata (Sep 2026): specialities-not-speciality key hazard, the legacy {doctorName,speciality} blob that must not suppress the catalog avatar lookup, and OMS's broken mainline compileTestJava"
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c7489c8-8480-4781-8f89-eafa311edd34
  modified: 2026-09-10T06:23:06.809Z
---

Booking-time doctor snapshot, built Sep 10 2026 on two branches (unmerged, unpushed):
`doctor-consultation-service` → `feature/dc-doctor-snapshot-cart-order-metadata`;
`backend-wellness-oms` → `feature/oms-doctor-snapshot-order-details`.

Flow: `CartService.resolvePrices` already reads the doctor's listing document to price the cart, so
`DoctorSnapshotService.from(doc,…)` builds the snapshot off that same read (no extra ES query) into
cart `metaData.doctorDetails` → `CreateOrderRequest.OrderMetaData.doctorDetails` →
`oms.orders.metadata.doctorDetails` → read back snapshot-first by `OrderServiceV3.getDoctorOrderDetails`.
`OrderService.stampDoctorSnapshot` fills the gap for app-supplied metaData and never overwrites the
cart's copy.

**Two traps worth remembering:**

1. **The key must be `specialities` (list), never `speciality`.** OMS's
   `PlaceOrderV2RequestDto.CartMetaData.DoctorDetails.speciality` is a **String**, and `CartMetaData`
   is a typed allowlist consumed by `objectMapper.convertValue(...)`. A JSON array on that String
   field throws `MismatchedInputException` and fails the **whole create-order request** — it does not
   merely drop the field. Asserted in OMS `DoctorSnapshotMetadataContractTest`.

2. **66 of 756 QA DOCTOR orders already have a legacy `doctorDetails` = `{doctorName, speciality}`**
   (written by the existing instant-consult path; `speciality` there is already a display name, not a
   code). Accepting that as a snapshot skips `globalSkuService.fetchDoctorProfile` and **silently
   loses the avatar** — reproduced on MOSHOW-1070179, whose image is a real
   `dms-qa.onsurity.com` URL. `OrderServiceV3.isBookingTimeCapture` therefore requires a key only the
   new capture writes (skuId/providerId/image/experience/language/location/rating/specialities).

`humanizeSpeciality` only rewrites strings containing `_`, so it is a no-op on DC's already-humanised
names and still fixes a raw `GENERAL_PHYSICIAN`. Rating goes through `Float.toString`, since
`BigDecimal.valueOf((double) 4.2f)` serialises as `4.199999809265137`.

**Test baselines measured Sep 10 2026 (both mainlines):** OMS `:test` 1506 tests, with
`UniqueIdGeneratorServiceTest.nextId_generateManyIdsRapidly_allUnique` failing pre-existing (91 unique
ids of 100). DC 1689 tests / 65 failures, concentrated in SpecialityDTOServiceTest,
GlobalSkuCacheServiceTest, BookingCancellationServiceTest, UserDocument*.

**OMS `compileTestJava` is broken on `on-prem-qa`:** `PaymentStatusNotificationControllerTest` (added
by `e080c44` "added test cases") references `PaymentStatusNotificationController`, which has never
existed on any ref. No OMS test can run until it is deleted or the class is written. Related:
[[reference_oms_build_jdk17]], [[project_dc_consultation_count_logic]].
