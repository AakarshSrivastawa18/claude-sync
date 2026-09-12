---
name: consultation-413-upload-nginx
description: "Report-upload 413 RCA (Aug 2026): consultation EB nginx lacked client_max_body_size (1MB default); fixed via .platform conf with 50M, commit c5460b6a"
metadata: 
  node_type: memory
  type: project
  originSessionId: ccfde1d9-321a-4feb-923a-4de0c1875620
  modified: 2026-08-11T12:05:15.845Z
---

Zoho Desk ticket 194474000172142212 (raised by Unnikrishnan Nair, Aug 2026): report upload screen failed with **413** for a Practo-flow user uploading a <20MB document (CS ticket 194474000172174698); an earlier OnCare report had the same symptom.

**RCA (per ticket, config verified in repo):** the consultation Elastic Beanstalk environment's nginx had no `client_max_body_size` configured → nginx default **1MB**. The api-gateway EB and shared nginx-proxy already had a 50M override — consultation was the only layer missing it. Path: Client → gateway.onsurity.com → api-gateway EB (50M ✓) → consultation EB nginx (1M ✗) → 413.

**Fix:** `.platform/nginx/conf.d/increase_document_size_limit.conf` with `client_max_body_size 50M;` in backend-wellness-consultation, commit `c5460b6a` — takes effect on next EB deploy.

**Why:** EB nginx config is per-service; a gateway-level limit does not propagate. Any new EB service accepting uploads needs its own `.platform/nginx/conf.d` override.

**How to apply:** when a 413 appears on any EB-hosted service despite gateway limits being fine, check that service's own `.platform/nginx/conf.d` for `client_max_body_size` before blaming the gateway.
