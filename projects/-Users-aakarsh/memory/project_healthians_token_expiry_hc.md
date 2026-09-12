---
name: project-healthians-token-expiry-hc
description: "healthcheck-backend-service Healthians 403 \"Token Expired\" — local 23h token cache outlives Healthians' server-side expiry; no invalidate-on-403; slots API returns 200/data:null"
metadata: 
  node_type: memory
  type: project
  originSessionId: 62ca9cb9-3523-47ec-89e6-b33c77a7742e
  modified: 2026-08-13T10:25:04.611Z
---

Found Aug 13, 2026 while debugging POST /hc/api/v1/slots (HEALTHIAN partner, HOME_COLLECTION) returning HTTP 200 with `data: null` on QA.

- `HealthianAuthHandler` (healthcheck-backend-service) caches the Healthians access token for `healthians.token-ttl-seconds` (82800s = 23h, minus 60s buffer) based on the **local clock**; the token response carries no expiry field.
- Healthians expired a token server-side ~17h after issue (JWT `timestamp` 1786535671 = Aug 12 11:54 UTC; rejected with `{"error":"Token Expired","code":403}` from Aug 13 05:08 UTC).
- `AuthHandler.invalidate()` exists but is **never called anywhere** — a 403 does not trigger a token refresh; the service keeps sending the dead token until the local 23h timer lapses.
- `HealthianGateway.getSlots` always calls `checkServiceabilityByLocation_v2` first (ignores the passed providerId, despite the comment saying "if not supplied"); when that call fails it returns `null`, which the controller wraps as HTTP 200 / `isSuccess:true` / `data:null` — the partner failure is invisible to callers.
- QA runs the dynamic-fetch path: `HEALTHIANS_BASIC_AUTH` set, `HEALTHIANS_AUTH_TOKEN` unset (checked via Portainer service spec).

Fix directions discussed: invalidate+retry-once on 401/403, lower assumed TTL, stop swallowing partner failure as 200/null. Related: [[reference-healthian-rescode-mapping]], [[project-we1915-healthians-failures]].
