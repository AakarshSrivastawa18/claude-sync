---
name: hc-partner-dual-routing
description: "HC has TWO partner-routing systems: confirm/book/slots via partnerFacade→PartnerGatewayRegistry→*Gateway (new); reschedule+cancel via partnerServiceFactory→*ProviderService (legacy). Fix the right one."
metadata: 
  node_type: memory
  type: reference
  originSessionId: 9561e692-1b09-4239-a3b8-1966d99149d7
  modified: 2026-09-09T10:10:15.316Z
---

healthcheck-backend-service routes partner calls through **two parallel systems** — a
class that looks like the path may not be the one that runs.

- **confirm / book / getSlots** → `OrderService` uses `HealthCheckPartnerFacade`
  (`partnerFacade.book/getSlots`) → `PartnerGatewayRegistry.getByPartnerId` → the **new
  gateway** classes: `RedCliffGateway` / `BetaCuraGateway` / `HealthianGateway` (extend
  `AbstractPartnerGateway`, use `*Adapter` + `*RequestBuilder`).
- **reschedule / cancel** → `OrderService` uses `partnerServiceFactory.getService(partnerId)`
  (lines ~533/546 reschedule, ~703 cancel) → the **legacy** `PartnerService` impls:
  `RedCliffProviderService` / `BetaCuraService` / `HealthianService` / `ThyroCareProviderService`.

Consequence (Sep 9 2026): the Redcliffe reschedule composite-slotId bug lived in
`RedCliffProviderService.reschedule` (legacy), NOT `RedCliffAdapter.buildRescheduleRequest`
(gateway). Fixing the adapter did nothing — live log `RedCliffProviderService.reschedule -
request: ...` proved the legacy path runs. ALWAYS confirm which class executes from the
runtime log (`<Class>.<method> - ...`) before editing. See [[project_redcliffe_thyrocare_callback_flow]].

Redcliffe slot ids: `/slots` emits RAW ids (e.g. "36"); create (`parseSlotDetails`) accepts
raw id + datetime; both reschedule paths now accept raw id + `newSlotStartDateTime` OR the
legacy composite `{skuId}__{yyyy-MM-dd}__{slotId}` (skuId is discarded — only date+slot used).
