---
name: Fitness-QA-logs
description: Fetch and analyze Fitness service logs from the QA Portainer environment. Use when the user wants to check Fitness QA logs, debug fitness/wellness fitness issues, or monitor the fitness QA service.
argument-hint: "[tail-lines] [filter]"
allowed-tools: Bash(curl *)
---

# QA Fitness Service Logs

Fetch logs from the **fitness-qa** service running on Portainer QA.

## Connection Details
- **Portainer URL**: `https://logs-portainer.qa.onsurity.org`
- **Endpoint ID**: `2`
- **Service ID**: `g72iq1s80q744f6milkndtrec`

## Steps

1. **Authenticate** with Portainer API:
```bash
TOKEN=$(curl -sk https://logs-portainer.qa.onsurity.org/api/auth -X POST -H "Content-Type: application/json" -d '{"username":"developer-team","password":"'"$PORTAINER_PASSWORD"'"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['jwt'])")
```

Use env var `PORTAINER_PASSWORD` for the password. If not set, use: `4DPmIxJT6mBhMgo`

2. **Fetch logs** from the service:
```bash
curl -sk "https://logs-portainer.qa.onsurity.org/api/endpoints/2/docker/services/g72iq1s80q744f6milkndtrec/logs?stdout=true&stderr=true&tail=<TAIL_LINES>" -H "Authorization: Bearer $TOKEN" | strings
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
