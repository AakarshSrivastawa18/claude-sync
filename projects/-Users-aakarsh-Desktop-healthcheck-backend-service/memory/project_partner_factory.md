---
name: Partner factory pattern in consultation flow
description: How confirmBooking routes through PartnerServiceFactory to partner-specific implementations.
type: project
originSessionId: 31fa56b1-c69a-4c9d-ad52-41f76d656281
---
The consultation `POST /api/v1/healthcheck/confirm` flow:

1. `ConsultationController` validates the `ConfirmBookingRequest` (rich DTO: cartId, items[], slotDetails, address, phoneNumber, etc.).
2. `OrderService.confirmBooking` resolves a partner via `PartnerServiceFactory.getService(partnerId)` — keys: `BETACURA`, `REDCLIFFE`/`REDCLIFF`, `HEALTHIANS`, `ZOHO`. Default falls back to BetaCura with a warn log.
3. `OrderService.toBookingRequestDTO` maps `ConfirmBookingRequest` → the partner-agnostic `BookingRequestDTO` (which now carries phone/email/address/packageCodes/additionalMembers as inner classes).
4. `partnerService.confirmBooking(BookingRequestDTO)` returns `BookingResponseDTO`.
5. If the partner status is `CONFIRMED` / `SUCCESS` / `BOOKED`, `OrderService.updateOmsOnConfirm` POSTs to OMS.

**Why:** The factory unifies multiple partners behind one contract. ZohoService also implements `PartnerService` rather than being a separate sidecar call — that was an explicit refactor decision in May 2026.

**How to apply:** When adding a new partner, implement `PartnerService`, register it in `PartnerServiceFactory` with a key, and ensure `BookingResponseDTO.status` returns one of the success tokens for the OMS update gate to fire. New fields needed across partners belong on `BookingRequestDTO`, not on individual partner DTOs.

Known soft spots (not bugs, design choices the user hasn't decided on yet): `RedCliffProviderService.updatePaymentMode` failures are silent; partner FAILED status returns HTTP 200 with `data.status: "FAILED"`; same-day RedCliff bookings keep `is_credit:false` because `updatePaymentMode` is gated on `collectionDate != today`.
