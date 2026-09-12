---
name: oncare-is-this-service
description: "doctor-consultation-service IS the \"Oncare\" partner that backend-wellness-consultation integrates (ONCARE=PD8); contract lives on both sides"
metadata: 
  node_type: memory
  type: project
  originSessionId: 8182f43c-7065-402e-b52c-a7ddbd56c7d6
  modified: 2026-07-24T10:21:46.351Z
---

"Oncare" is NOT an external vendor — it is this repo (doctor-consultation-service, the in-house doctor platform, QA host dc.qa.onsurity.org / oncare.staging.onsurity.org). backend-wellness-consultation's `OncareService` (partner id `PD8`, display name "Onsurity") is the CLIENT side of the contract:

- `POST /v1/auth/token` (OAuth2 client_credentials, QA creds pk_postman_test / 5b15a7…)
- `GET /v1/partner/instant/availability?specialty=` (route only if doctors non-empty AND instant_slots_available > 0)
- `POST /v1/partner/instant/request` → 202 `{status: ASSIGNING, booking_ref}` / 409 `{reason_code: NO_DOCTOR_AVAILABLE | ALL_DOCTORS_BUSY}`; `booking_id` = wellness orderId, stored as `providerBookingId`; wellness stores `booking_ref` as the order's transactionId
- `POST /v1/partner/bookings/{bookingRef}/documents` (one doc URL per call)
- Webhooks back to wellness `POST /api/v2/callback/oncare` in the Oncare envelope (`event_type` booking.confirmed/completed/rejected/cancelled/no_show, prescription.uploaded; data keyed on `partner_booking_id`)

Server side implemented Jul 24 2026 (branch WE-1869): `service/oncare/` + `OncarePartnerController`, backed by `InstantPoolService` broadcast-and-claim. Wellness mints the Google Meet and sends `video_link`; the claim reuses it (no new meet). Two outbound callback formats coexist in `WellnessCallbackClient`: the generic `/consultation/callback` shape (postman folder 11) and the Oncare envelope (fires only for instant bookings when `wellness.callback.oncare-url` is set).

Note: `service/partner/` in this repo is the OTHER direction — this service consuming Apollo/LetsDoc/Zoho as a client. Don't confuse the two.

Pre-existing test failures on the WE-1869 base (not regressions): 17 tests in CartServiceCoverageTest, BookingCancellationServiceTest, UserDocumentControllerTest (NPE on CartMetaData.getConsultMode).
