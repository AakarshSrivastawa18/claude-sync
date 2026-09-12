---
name: Offers-QA-logs
description: Fetch and analyze Offers service logs from the QA Portainer environment. Use when the user wants to check Offers QA logs, debug offer/purchase issues (Toothlens, VisionSure, OneMg, vouchers), or monitor the offers-qa service.
argument-hint: "[tail-lines] [filter]"
allowed-tools: Bash(curl *)
---

# QA Offers Service Logs

Fetch logs from the **offers-qa** service running on Portainer QA.

## Connection Details
- **Portainer URL**: `https://logs-portainer.qa.onsurity.org`
- **Endpoint ID**: `2`
- **Service ID**: `29na2srr3p97x62sd79vx2020`
- **Service Name**: `offers-qa-stack_offers-qa`

## Steps

1. **Authenticate** with Portainer API:
```bash
TOKEN=$(curl -sk https://logs-portainer.qa.onsurity.org/api/auth -X POST -H "Content-Type: application/json" -d '{"username":"developer-team","password":"'"$PORTAINER_PASSWORD"'"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['jwt'])")
```

Use env var `PORTAINER_PASSWORD` for the password. If not set, use: `4DPmIxJT6mBhMgo`

2. **Fetch logs** from the service:
```bash
curl -sk "https://logs-portainer.qa.onsurity.org/api/endpoints/2/docker/services/lhdulvfh2f8f2ibjkk8e13368/logs?stdout=true&stderr=true&tail=<TAIL_LINES>" -H "Authorization: Bearer $TOKEN" | strings
```

Default tail lines: `200`. If the user specifies a number in `$ARGUMENTS`, use that instead.

**If the fetch returns 404** (service redeployed with a new ID), re-resolve the ID by name and retry:
```bash
curl -sk "https://logs-portainer.qa.onsurity.org/api/endpoints/2/docker/services" -H "Authorization: Bearer $TOKEN" | python3 -c "
import sys,json
for s in json.load(sys.stdin):
    if s['Spec']['Name']=='offers-qa-stack_offers-qa': print(s['ID'])"
```
Then update this skill file with the new Service ID.

3. **Analyze the logs**:
   - Parse the JSON log lines (each line is a JSON object with `@timestamp`, `level`, `service`, `log_type`, `message`, `correlationId`, `http` fields)
   - The nested `pm` block is often malformed JSON (empty values) — use regex extraction, not `json.loads()`, if parsing fails
   - Filter out health check noise (`/actuator/health`, Blackbox Exporter requests) unless specifically asked
   - If user provides a filter keyword in `$ARGUMENTS`, show only matching log lines
   - Highlight **ERROR** and **WARN** level entries
   - Group related logs by `correlationId` or `traceId`
   - Useful keywords: `Toothlens`, `VisionSure`, `OneMg`, `voucher`, `payment`, `COSHOW-` (order IDs)
   - Summarize findings: errors, patterns, anomalies

4. **Present a clean summary**:
   - Service status (running/stopped)
   - Time range of logs
   - Error count (excluding health check auth errors)
   - Notable errors with stack traces
   - Any application-level issues found

## Related context
- Offers service repo: `~/Desktop/backend-wellness-offers`
- Sends comms via communication service (`cakrin.qa.onsurity.org` → `communications.qa.onsurity.org`); email templates stored in comm-service DB (fetch via `GET https://communications.qa.onsurity.org/communications/api/v1/templates/{eventId}`, e.g. `toothlens_internal`, `visionsure_success`)
- Comm-service QA logs: Portainer service `communication-qa-stack_communication-qa` (ID `eil4eksuapqaqalphgnrp8hk4`)
