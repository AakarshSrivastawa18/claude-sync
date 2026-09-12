---
name: Fitness Booking Summary DC-Parity
description: fitness-service booking-summary rewritten to DC-parity object — PR #27 merged to qa on 2026-07-30 (merge 4f84a44); pending QA deploy + FE parser switch
type: project
originSessionId: 76cfcc62-9a9f-407f-8e2b-e717268dd36b
---
`GET /api/v1/cart/booking-summary` in fitness-service was a raw cartV2 summary-list passthrough that ignored `lite`. Rewritten (2026-07-30) to a DC-parity single object `FitnessBookingSummaryDTO` (fitnessDetails block instead of doctor fields; lite=true omits mobile/priceChanged/priceChangeMessage/billSummary/appliedPromo; empty cart → data:null; no eligibleWallets; gender enriched best-effort from ProfileService).

**Why:** Anoop (FE) asked for the fitness contract to match doctor-consultation's booking-summary for both lite values. BREAKING change: `data` array → object.

**How to apply:** OnsurityTechnologies/fitness-service#27 merged into `qa` on 2026-07-30 (merge commit 4f84a44), implementation verified on merged HEAD. Spec + plan in docs/superpowers/{specs,plans}/2026-07-30-fitness-booking-summary*. Remaining: QA redeploy of fitness-service, curl smoke check (lite=true/false + empty cart), and FE must switch its parser (array → object) before/with the deploy.

Side note from the same investigation: the DC-shaped response the user originally attributed to the /fitness/ endpoint was actually DC's lite response (fitness QA logs never emitted it) — fitness QA logs capture full response bodies in `http_response` docs, useful for contract verification.
