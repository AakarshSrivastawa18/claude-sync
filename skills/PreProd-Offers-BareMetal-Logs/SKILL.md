---
name: PreProd-Offers-BareMetal-Logs
description: Fetch and analyze Offers service logs from the PreProd BareMetal ArgoCD (argocd.preprod.onsurity.org). Use when the user wants to check Offers preprod baremetal logs, debug offer/purchase issues (Toothlens, VisionSure, OneMg, vouchers) on the baremetal cluster, or monitor the backend-wellness-offers-preprod pods.
argument-hint: "[tail-lines] [filter]"
allowed-tools: Bash(curl *)
---

# PreProd Offers Service Logs — BareMetal (ArgoCD)

Fetch logs from the **backend-wellness-offers** pods on the PreProd BareMetal cluster (RKE2 k8s, images tagged `preprod-baremetal-*`) via the ArgoCD API.

## Connection Details (verified 2026-07-29)
- **ArgoCD URL**: `https://argocd.preprod.onsurity.org`
- **Username**: `admin`
- **Password**: env var `ARGOCD_PREPROD_BAREMETAL_PASSWORD`; if not set, use `vNPSpsLnxOKrLDNK`
- **Application**: `backend-wellness-offers-preprod`
- **Namespace**: `backend-wellness-offers`
- **Container**: `backend-wellness-offers` — MUST be specified explicitly; omitting `container=` returns an error listing `[consul-init backend-wellness-offers consul-template]`
- **Replicas**: 2 pods (traffic is load-balanced) — fetch logs from **both** pods, a request may land on either one

## Steps

1. **Authenticate** with the ArgoCD API:
```bash
TOKEN=$(curl -sk https://argocd.preprod.onsurity.org/api/v1/session -X POST -H "Content-Type: application/json" -d '{"username":"admin","password":"'"${ARGOCD_PREPROD_BAREMETAL_PASSWORD:-vNPSpsLnxOKrLDNK}"'"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
```

2. **Resolve current pod names** (replica-set hash changes on every redeploy — never hardcode):
```bash
PODS=$(curl -sk "https://argocd.preprod.onsurity.org/api/v1/applications/backend-wellness-offers-preprod/resource-tree" -H "Authorization: Bearer $TOKEN" | python3 -c "
import sys,json
for n in json.load(sys.stdin).get('nodes',[]):
    if n['kind']=='Pod' and n['name'].startswith('backend-wellness-offers-'):
        print(n['name'])")
```

3. **Fetch logs** from each pod:
```bash
for POD in $PODS; do
  echo "===== $POD ====="
  curl -sk "https://argocd.preprod.onsurity.org/api/v1/applications/backend-wellness-offers-preprod/pods/$POD/logs?namespace=backend-wellness-offers&container=backend-wellness-offers&tailLines=<TAIL_LINES>" -H "Authorization: Bearer $TOKEN" | python3 -c "
import sys,json
for line in sys.stdin:
    line=line.strip()
    if not line: continue
    try:
        c=json.loads(line)['result']['content']
        if c: print(c)
    except Exception: pass"
done
```

Default tail lines: `200` per pod. If the user specifies a number in `$ARGUMENTS`, use that instead.

**Note**: ArgoCD streams each log line wrapped as `{"result":{"content":"<log line>","timeStamp":...}}` — the unwrapping above extracts the raw application log line.

4. **Analyze the logs**:
   - Each unwrapped line is a JSON object with `@timestamp`, `level`, `service` (`offer-service`), `log_type` (`application`/`http_request`/`http_response`), `message`, `correlationId`, `traceId`, `http` fields
   - The nested `pm` block can be malformed JSON — use regex extraction, not `json.loads()`, on the inner line if parsing fails
   - Filter out health check noise (`/actuator/health`, kube-probe) unless specifically asked
   - If user provides a filter keyword in `$ARGUMENTS`, show only matching log lines
   - Highlight **ERROR** and **WARN** level entries
   - Group related logs by `correlationId` or `traceId`
   - Useful keywords: `Toothlens`, `VisionSure`, `OneMg`, `voucher`, `payment`, `COSHOW-` (order IDs)

5. **Present a clean summary**:
   - Pod names and status (from the resource-tree `info` values) and which pod each finding came from
   - Deploy tag in play — visible in pod `images`: `harbor.infra.onsurity.org/preprod/backend-wellness-offers:preprod-baremetal-<commit>-<datetime>`
   - Time range of logs, error count (excluding health-check noise)
   - Notable errors with stack traces, patterns, anomalies

## Related context
- Offers service repo: `~/Desktop/backend-wellness-offers`
- Same-cluster Kibana logs (searchable, better for time-range/trace queries): `/PreProd-logs-BareMetal` — index `logs-java-preprod`, though `offer-service` logs may also be reachable there
- EKS preprod equivalent (different cluster + different ArgoCD): `/Preprod-Offers-Logs` (`argocd-preprod.onsurity.tech`)
- QA equivalent: `/Offers-QA-logs` (Portainer-based)
- ArgoCD UI for this app: `https://argocd.preprod.onsurity.org/applications/argocd/backend-wellness-offers-preprod?view=tree`
