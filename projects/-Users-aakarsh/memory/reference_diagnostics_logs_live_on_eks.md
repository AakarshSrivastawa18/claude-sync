---
name: reference-diagnostics-logs-live-on-eks
description: "diagnostics-service prod logs are on prod-EKS Kibana, NOT elk.prod.onsurity.com — the old ELK is a stale/partial view that silently returns wrong answers"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 52ca3a3a-6b87-4b04-b883-3a0d75b28a0c
  modified: 2026-08-24T05:56:20.961Z
---

For **diagnostics-service (backend-wellness-diagnostics)**, the live production logs are on
**prod-EKS Kibana** (`kibana-prod.onsurity.tech`, index `logs-*-default`, `service.name:
backend-wellness-diagnostics`). The old ELK (`elk.prod.onsurity.com`, `prod-service-java-*`,
`service: diagnostics-service`) still receives *some* diagnostics traffic but is **stale and
partial** — it does not contain the full picture and will silently return zero hits for real events.

Evidence (Aug 2026, WE-1961 investigation):
- Old ELK: `"redcliffelabs.com" AND "Connection reset by peer"` → **0 hits** over 7 days.
  Prod-EKS, same window: **1,354 hits**. The old stack made a real, high-volume failure invisible.
- Old ELK had a full-day logging blackout for diagnostics-service on 2026-08-20
  (last doc 08-19T18:58:28Z → next 08-21T02:03:26Z) and volume dropped ~4x after Aug 21
  (~500k–1.2M/day → ~130k/day). Prod-EKS had ~3.5M docs / 3 days throughout.
- Five order IDs that appeared to have "zero diagnostics logs" in old ELK had complete
  end-to-end traces on prod-EKS.

Also on prod-EKS but **absent from old ELK entirely**: `oms-service`, `backend-oms-aggregator`,
`document-management-system`, `cakrin`, `orders`.

**Why:** an entire RCA was built on the old stack and reached two wrong conclusions before
prod-EKS contradicted them. **How to apply:** for diagnostics / OMS / oms-aggregator, query
prod-EKS **first** (`/Prod-EKS` skill); treat old-ELK zero-hit results as "not proof of absence"
and always confirm on EKS before concluding a call never happened.
Related: [[reference_prod_eks_kibana]], [[reference_elk_console_proxy_endpoint]],
[[project_we1961_redcliffe_booking_resets]].
