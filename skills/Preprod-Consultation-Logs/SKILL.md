---
name: Preprod-Consultation-Logs
description: Fetch and analyze Consultation service logs from the Preprod ArgoCD environment. Use when the user wants to check Consultation preprod logs, debug doctor-consultation issues (cart, order, payment, partner booking) on preprod, or monitor the backend-wellness-consultation preprod pod.
argument-hint: "[tail-lines] [filter]"
allowed-tools: Bash(curl *)
---

# Preprod Consultation Service Logs (ArgoCD)

Fetch logs from the **backend-wellness-consultation** pod on Preprod via the ArgoCD API.

## Connection Details
- **ArgoCD URL**: `https://argocd-preprod.onsurity.tech`
- **Application**: `backend-wellness-consultation-preprod`
- **Namespace**: `backend-wellness-consultation`
- **Container**: `backend-wellness-consultation`

## Steps

1. **Authenticate** with the ArgoCD API:
```bash
TOKEN=$(curl -sk https://argocd-preprod.onsurity.tech/api/v1/session -X POST -H "Content-Type: application/json" -d '{"username":"admin","password":"'"$ARGOCD_PREPROD_PASSWORD"'"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
```

Use env var `ARGOCD_PREPROD_PASSWORD` for the password. If not set, use: `TYzVJiiFajuFCBu-`

2. **Resolve the current pod name** (the replica-set hash changes on every redeploy — never hardcode it):
```bash
POD=$(curl -sk "https://argocd-preprod.onsurity.tech/api/v1/applications/backend-wellness-consultation-preprod/resource-tree" -H "Authorization: Bearer $TOKEN" | python3 -c "
import sys,json
for n in json.load(sys.stdin).get('nodes',[]):
    if n['kind']=='Pod' and n['name'].startswith('backend-wellness-consultation-') and 'consul-watcher' not in n['name']:
        print(n['name']); break")
```

3. **Fetch logs** from the pod:
```bash
curl -sk "https://argocd-preprod.onsurity.tech/api/v1/applications/backend-wellness-consultation-preprod/pods/$POD/logs?namespace=backend-wellness-consultation&container=backend-wellness-consultation&tailLines=<TAIL_LINES>" -H "Authorization: Bearer $TOKEN" | python3 -c "
import sys,json
for line in sys.stdin:
    line=line.strip()
    if not line: continue
    try: print(json.loads(line)['result']['content'])
    except Exception: pass"
```

Default tail lines: `200`. If the user specifies a number in `$ARGUMENTS`, use that instead.

**Note**: ArgoCD streams each log line wrapped as `{"result":{"content":"<log line>","timeStamp":...,"podName":...}}` — the unwrapping above extracts the raw application log line.

4. **Analyze the logs**:
   - Each unwrapped line is a JSON object with `@timestamp`, `level`, `service` (`dc-consultation-service`), `log_type`, `message`, `correlationId`, `traceId`, `http` fields
   - The nested `pm` block is often malformed JSON (empty values like `"uptime":,`) — use regex extraction, not `json.loads()`, on the inner log line if parsing fails
   - Filter out health check noise (`Exclude Auth this request - /actuator/health`, kube-probe) unless specifically asked
   - If user provides a filter keyword in `$ARGUMENTS`, show only matching log lines
   - Highlight **ERROR** and **WARN** level entries
   - Group related logs by `correlationId` or `traceId`
   - Useful keywords: `cart`, `order`, `payment`, `partner`, `book`, `slot`, `Practo`, `consultation`
   - Summarize findings: errors, patterns, anomalies

5. **Present a clean summary**:
   - Pod name and status (from the resource-tree `info` values)
   - Time range of logs
   - Error count (excluding health check noise)
   - Notable errors with stack traces
   - Any application-level issues found

## Related context
- Consultation service repo: `~/Desktop/backend-wellness-consultation`
- QA equivalent skills: `/QA-Consultation-logs`, `/NewDC-QA-Logs` (Portainer-based)
- ArgoCD UI for this app: `https://argocd-preprod.onsurity.tech/applications/argocd/backend-wellness-consultation-preprod`
