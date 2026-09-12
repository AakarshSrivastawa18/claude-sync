---
name: reference-healthian-rescode-mapping
description: "Healthian lab-partner placeOrder resCode meanings in diagnostics-service (RES0001 success, RES0002/0003/0031 = partner-side booking failure)"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 4d33854d-acc5-4733-a6da-c078934d263d
  modified: 2026-08-24T06:44:21.040Z
originSessionId: 37e21a66-67fe-4395-844f-2843c3d1d780
---
When a LetsDoc/lab-test order (COSHOW-*) fails for partner **Healthian**, diagnostics-service logs:
`Healthian response - vendorBookingId: <base64>, resCode: <CODE>, bookingId: <id|null>`

- `RES0001` = success (a real `bookingId` is returned). By far the most common code.
- `RES0002` = test-combination not allowed ("X || Y Can't Be Combined Together In This Booking").
- `RES0003` = "This slot has been allocated to another booking" (createBooking_v3).
- `RES0011` = freezeSlot_v1 failure: `{"status":false,"message":"Slot not available.","data":null}`.
- `RES0031` = partner-side booking failure (other).
- `RES0033` = "Vendor billing user id mapped with other user" (createBooking_v3). First seen 2026-07-30; see [[WE-1962 Healthians RES0033 vendor-billing-user-id]] — identical payloads succeeded earlier, so the trigger is Healthians-side.
- `RES0013` = seen in prod createBooking responses (meaning not yet confirmed).
- `RES0034` = "Customer's details cannot be edited as valid reports are already generated on previous bookings" (createBooking_v3). Healthians locks profile edits per `customer_id` once reports exist; re-booking the same customer_id with changed demographics (gender/dob/name) is treated as a profile edit and rejected. Seen on COSHOW-1974876 (Aug 2026, member Lakshmi Bai P booking for father-in-law "Mukunda rao" with gender=F — user-entered wrong gender in dependent profile). Healthians inconsistency: returns RES0034 + bookingId:null yet still processed the booking in their backend (BS005→BS008 callbacks followed).

CORRECTION (verified Aug 2026, WE-1915): diagnostics-service DOES log full Healthians request+response bodies — the HTTP logger entries for `hbridge.healthians.com` URIs (`freezeSlot_v1`, `createBooking_v3`, `getSlotsByLocation`, `checkServiceabilityByLocation_v2`) contain `Request body` and `Response body` with the human-readable failure message. Search diagnostics-service logs with query_string `healthians` in a time window around the failure (the COSHOW id is NOT in those entries — correlate by timestamp).

The base64 `vendorBookingId` decodes to `<slotDateTime>-<orderId>-<onBehalfOfId>`.

On failure the service notifies care@onsurity.com + CSM (email via cakrin), WhatsApp, and an internal Teams webhook. Note: the Teams webhook (onsuritytech.webhook.office.com) currently returns **403 FORBIDDEN** — failure alerts to that Teams channel are silently broken.

Trace a specific order in prod ELK via [[reference-elk-console-proxy-endpoint]]: query the orderId, grab its `traceId`, then query the traceId to get the full booking flow.
