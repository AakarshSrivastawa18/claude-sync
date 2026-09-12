---
name: dental-qa-argocd-baremetal
description: "Dental service QA logs live on the baremetal ArgoCD (argocd.preprod.onsurity.org), app dental-service-qa — same admin creds as the offers baremetal skill"
metadata: 
  node_type: memory
  type: reference
  originSessionId: e45e9d4d-6970-489b-a362-ce3dfb47a223
  modified: 2026-08-31T09:42:32.356Z
---

Dental-service QA runs on the PreProd **BareMetal** ArgoCD, not the .tech one:

- URL: `https://argocd.preprod.onsurity.org` (same host/creds as [[PreProd-Offers-BareMetal-Logs]] skill: admin / `$ARGOCD_PREPROD_BAREMETAL_PASSWORD`, fallback `vNPSpsLnxOKrLDNK`)
- Application: `dental-service-qa`
- Namespace: `dental-service`
- Container: `dental-service` (pod has 2 containers — specify `container=` explicitly)
- Pod name pattern: `dental-service-<rs-hash>-<id>` — resolve via `/api/v1/applications/dental-service-qa/resource-tree`, never hardcode
- Logs endpoint: `/api/v1/applications/dental-service-qa/pods/$POD/logs?namespace=dental-service&container=dental-service&tailLines=N`, each line wrapped as `{"result":{"content":...}}`
- Log lines are JSON with `@timestamp`, `level`, `service:"dental-service"`, `log_type` (http_request/http_response/application), `correlationId`, `traceId`

Verified working 2026-08-31.
