---
name: NewDC-QA-Logs
description: Fetch and analyze New Doctor Consultation service logs from the QA Portainer environment. Use when the user wants to check new DC QA logs, debug doctor consultation issues, or monitor the new dc-consultation QA service.
argument-hint: "[tail-lines] [filter]"
allowed-tools: Bash(curl *)
---

# QA New DC Consultation Service Logs

Fetch logs from the **new-dc-consultation-qa** service running on Portainer QA.

## Connection Details
- **Portainer URL**: `https://logs-portainer.qa.onsurity.org`
- **Endpoint ID**: `2`
- **Service ID**: `gdc3jkaqwd04m0v57zu31s30w`
- **Service Name**: `doctorconsultation-qa_doctor-consultation-qa`

## Steps

1. **Authenticate** with Portainer API:
```bash
TOKEN=$(curl -sk https://logs-portainer.qa.onsurity.org/api/auth -X POST -H "Content-Type: application/json" -d '{"username":"developer-team","password":"'"$PORTAINER_PASSWORD"'"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['jwt'])")
```

Use env var `PORTAINER_PASSWORD` for the password. If not set, use: `4DPmIxJT6mBhMgo`

2. **Fetch logs** from the service:
```bash
curl -sk "https://logs-portainer.qa.onsurity.org/api/endpoints/2/docker/services/vkike1y3ab64zauvepi5/logs?stdout=true&stderr=true&tail=<TAIL_LINES>" -H "Authorization: Bearer $TOKEN" | strings
```

Default tail lines: `200`. If the user specifies a number in `$ARGUMENTS`, use that instead.

3. **Analyze the logs**:
   - Parse the JSON log lines (each line is a JSON object with `@timestamp`, `level`, `service`, `message`, `error` fields)
   - Filter out health check noise (`/actuator/health` requests) unless specifically asked
   - If user provides a filter keyword in `$ARGUMENTS`, show only matching log lines
   - Highlight **ERROR** and **WARN** level entries
   - Group related logs by `correlationId` or `traceId`
   - Summarize findings: errors, patterns, anomalies

4. **Present a clean summary**:
   - Service status (running/stopped)
   - Time range of logs
   - Error count (excluding health check auth errors)
   - Notable errors with stack traces
   - Any application-level issues found
