---
name: healthians-html-content-type
description: "Healthians t25crm serves JSON with Content-Type text/html — HC-service freeze/book died on 'no suitable HttpMessageConverter' before reading the real answer; fixed via converter media-type widening (fix/healthians-html-content-type)"
metadata:
  type: project
---

Live-verified Sep 7 2026 (QA order MOSHOW-1069579, Healthians E2E): `t25crm.healthians.co.in`
(CodeIgniter CRM, server "Operation Theatre v1.0") returns **JSON bodies labeled
`Content-Type: text/html`** on `freezeSlot_v1` (raw replay: 200 text/html, body
`{"status":false,"message":"Slot not available.","resCode":"RES0011"}`). healthcheck-service's
RestClient refused the label → every Healthians freeze/book failed with "no suitable
HttpMessageConverter" regardless of the partner's actual answer. backend-wellness-diagnostics is
unaffected (uses hbridge.healthians.com, which content-types correctly).

Fix: `RestTemplateConfig.tolerateMislabeledJson` widens the JSON converter to text/html +
text/plain — matched version-agnostically (Boot 4/Spring 7 registers JacksonJsonHttpMessageConverter;
an instanceof on MappingJackson2 silently matches nothing). Branch `fix/healthians-html-content-type`.

Gotchas from the same E2E:
- Healthians raw API: getAccessToken via Basic (env `HEALTHIANS_BASIC_AUTH` on the QA service spec);
  slots need zone_id from `checkServiceabilityByLocation_v2` (Gurugram 122016 → zone 53); slot ids
  go stale fast (freeze a freshly fetched slot or RES0011).
- `t25crm` sandbox went **fully 503** (root incl.) evening Sep 7 → Sep 8 — outage, not our bug.
- HC callback endpoints only reachable via gateway (`gateway.qa.onsurity.org/hc/...`);
  `healthcheck.qa.onsurity.org` direct → nginx 502. Callbacks are JWT-exempt end-to-end.
- Leftover QA data: MOSHOW-1069579 paid, hc_booking HOLD (freeze failed post-payment) — same class
  as [[hc-no-refund-on-cancel]]'s MOSHOW-1069493.
