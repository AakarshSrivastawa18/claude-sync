---
name: PreProd-logs-BareMetal
description: Fetch and analyze service logs from the Onsurity PreProd BareMetal Kibana/Elastic stack (kibana.preprod.onsurity.org). Use when the user wants to check preprod baremetal logs, debug errors on the preprod k8s cluster, search for request/trace IDs, or monitor preprod services.
argument-hint: "[service-name] [time-range] [filter]"
allowed-tools: Bash(curl *)
---

# PreProd BareMetal Logs (Kibana/Elastic)

Fetch and analyze logs from the **Onsurity PreProd BareMetal cluster** (RKE2 k8s, container images tagged `preprod-baremetal-*`).

## Connection Details
- **Kibana URL**: `https://kibana.preprod.onsurity.org`
- **Username**: `elastic`
- **Password**: `RhYplatBgZVyC2gV4HXr8bsG`
- **Auth**: HTTP Basic Auth

## IMPORTANT: Which endpoint works (verified 2026-07-28)
- The Kibana **console proxy is DISABLED** (`/api/console/proxy` → 400 "not available with the current configuration"). Do NOT use it.
- What works: Kibana's **internal ES search endpoint** — `POST /internal/search/es`
- Required headers: `Content-Type: application/json`, `kbn-xsrf: true`, `x-elastic-internal-origin: Kibana`
- Request body shape: `{"params": {"index": "<index-pattern>", "size": N, "body": { <normal ES query DSL> }}}`
- Response: the ES result is wrapped under `rawResponse` — hits are at `rawResponse.hits.hits[]._source`

## Index Patterns / Data Views (verified)
| Data View ID | Name | Index pattern |
|---|---|---|
| `6d9f6451-6986-47cd-88ce-de288afa8888` | Preprod-Java-Services | `logs-java-preprod` |
| `1e6319ed-a315-4328-8531-a8bd5b42fc59` | Preprod-Node-Services | `logs-nodejs-preprod` |
| `98388ce1-d2e5-40e3-9b46-2326c5b6833e` | Preprod logs (all) | `logs-*-preprod` |

Default to `logs-*-preprod` unless the language of the service is known.

## Log Document Structure (verified — clean, structured, unlike prod ELK)
Top-level fields (no nested-JSON parsing needed):
`@timestamp`, `level` (DEBUG/INFO/WARN/ERROR), `message`, `service.name`, `log_type`
(`application`/`http_request`), `correlationId`, `traceId`, `spanId`, `parentSpanId`,
`requestId`, `userId`, `duration`, `http`, `context`, `pm`,
`kubernetes.*` (namespace, pod labels, node), `container.image.name` (has the deploy tag,
e.g. `preprod-baremetal-<commit>-<datetime>` — useful to identify which build is running).

- **Field mappings (verified)**: `level` is text-mapped — term filters MUST use `level.keyword`
  (`{"term": {"level": "ERROR"}}` silently returns 0 hits). `service.name` is already keyword —
  use `{"term": {"service.name": "<SERVICE>"}}` directly.
- Aggregate levels with `"field": "level.keyword"`, services with `"field": "service.name"`.
- If an agg/query references an invalid field, the endpoint returns `{}` instead of an error —
  an empty response means a bad field name, not "no data".

## Known Service Names (`service.name`, seen last 3 days)
`backend-platform-hrms-integrations`, `globalbackend`, `healthsure`,
`backend-platform-apigateway-service`, `identity-service`, `Authentication Service`,
`oms-service`, `employeesure`, `claims`, `Alert Service`, `rbac`, `genesis`, `zrey`,
`integration-claim-enrollment-service`, `Home Service`, `document-management-system`,
`adminpanelv1`, `master-data-service`, `cakrin`, `chatbot-service`,
`backend-platform-rbac-service`, `claim-service`, `digital-data-transformation-service`,
`billing-service`, `unknown-service`

Map partial user input to the closest service above (note some names have spaces and capitals — `service.name` term filters are case-sensitive; if a term filter returns 0 hits, retry with `match_phrase`).

## Steps

### 1. Parse arguments from `$ARGUMENTS`
- First argument: service name or UUID/ID (UUIDs have hex-dash pattern → search as keyword)
- Time range keywords: `1h`, `6h`, `1d`, `2d`, `7d` → `now-1h` etc. Default: `1d`
- Level keywords: `error`, `warn`, `info` → filter by `level`. Default: `ERROR`
- Any other text: use as `query_string` keyword filter

### 2. Search for logs

**Errors for a specific service:**
```bash
curl -sk -u "elastic:RhYplatBgZVyC2gV4HXr8bsG" \
  -X POST "https://kibana.preprod.onsurity.org/internal/search/es" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -H "x-elastic-internal-origin: Kibana" \
  -d '{
    "params": {
      "index": "logs-*-preprod",
      "size": 100,
      "body": {
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {
          "bool": {
            "must": [
              {"term": {"level.keyword": "ERROR"}},
              {"term": {"service.name": "<SERVICE_NAME>"}},
              {"range": {"@timestamp": {"gte": "now-1d", "lte": "now"}}}
            ]
          }
        },
        "_source": ["@timestamp", "level", "message", "service.name", "log_type", "traceId", "correlationId", "requestId", "http", "context"]
      }
    }
  }'
```

**Search by UUID / request ID / trace ID:**
```bash
curl -sk -u "elastic:RhYplatBgZVyC2gV4HXr8bsG" \
  -X POST "https://kibana.preprod.onsurity.org/internal/search/es" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -H "x-elastic-internal-origin: Kibana" \
  -d '{
    "params": {
      "index": "logs-*-preprod",
      "size": 100,
      "body": {
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {
          "bool": {
            "must": [
              {"query_string": {"query": "\"<UUID>\""}},
              {"range": {"@timestamp": {"gte": "now-7d", "lte": "now"}}}
            ]
          }
        }
      }
    }
  }'
```

**Keyword/text search:**
```bash
curl -sk -u "elastic:RhYplatBgZVyC2gV4HXr8bsG" \
  -X POST "https://kibana.preprod.onsurity.org/internal/search/es" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -H "x-elastic-internal-origin: Kibana" \
  -d '{
    "params": {
      "index": "logs-*-preprod",
      "size": 50,
      "body": {
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {
          "bool": {
            "must": [
              {"query_string": {"query": "<KEYWORD>"}},
              {"range": {"@timestamp": {"gte": "now-1d", "lte": "now"}}}
            ]
          }
        }
      }
    }
  }'
```

**Aggregations work too** (e.g. error counts per service):
```json
"body": {"size": 0, "query": {...}, "aggs": {"svcs": {"terms": {"field": "service.name", "size": 50}}}}
```
Aggregation results are at `rawResponse.aggregations`.

### 3. Analyze the logs
- Hits are at `rawResponse.hits.hits[]._source` — plain JSON, safe to `json.loads()`
- `backend-platform-hrms-integrations` is extremely chatty (~30M docs/3d, mostly DEBUG) — always constrain by level and service to avoid noise
- Filter out health-check noise (`/actuator/health`, `/health`) unless asked
- Group related logs by `traceId` / `correlationId` / `requestId`
- `container.image.name` tells you exactly which build produced the log

### 4. Present a clean summary
- **Time range** covered and **total hits**
- **Error count** by type/category
- **Top errors** with timestamps, messages, stack traces (truncated if long)
- **Patterns**: recurring issues, affected endpoints, frequency
- **Deploy tag** in play if relevant (`preprod-baremetal-<commit>-<datetime>`)
- **Recommendations**: possible root causes and next steps
