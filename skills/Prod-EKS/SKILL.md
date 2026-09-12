---
name: Prod-EKS
description: Fetch and analyze production EKS service logs from kibana-prod.onsurity.tech (Elastic 9.4.3). Use when the user wants to check prod EKS logs, debug errors on the prod EKS cluster (backend-wellness-offers, consultation, OMS, fitness etc.), search request/trace IDs, or monitor prod-eks deployments/pod restarts.
argument-hint: "[service-name] [time-range] [filter]"
allowed-tools: Bash(curl *)
---

# Prod EKS Logs (kibana-prod.onsurity.tech)

Fetch and analyze logs from the **Onsurity Production EKS cluster** via its Kibana (v9.4.3).
This is a DIFFERENT stack from `elk.prod.onsurity.com` (old prod ELK — use the `ELK-Logs` skill for that).

## Connection Details
- **Kibana URL**: `https://kibana-prod.onsurity.tech`
- **Username**: `elastic`
- **Password**: `jkKvHzz0tujNij76DXGxixsj`
- **Auth**: HTTP Basic Auth

## CRITICAL: Only `/internal/search/es` works
Verified 2026-08-18:
- ❌ `/api/console/proxy?path=...` → 400 "not available with the current configuration"
- ❌ `/elasticsearch/<index>/_search` → 404
- ✅ `POST /internal/search/es` → works

Required headers: `kbn-xsrf: true` and `x-elastic-internal-origin: Kibana`.
The ES search body goes **inside a top-level `params` object**, with `index` as a sibling key.
Response wraps the normal ES response in `rawResponse` — hits are at `rawResponse.hits.hits[]._source`.
Aggregations work (results in `rawResponse.aggregations`).

## Data Views / Index Patterns (verified via /api/data_views)
| Name | Index pattern | Use for |
|---|---|---|
| Java Services | `logs-java-default` | Spring Boot services (offers, consultation, OMS, fitness…) |
| NodeJS Services | `logs-nodejs-default` | Node services |
| logs-python-default | `logs-python-default` | Python services |
| All Services (logs) | `logs-*-default` | Cross-language search |
| EKS Services | `logs-eks` | Cluster-level logs |
| APM | `apm-*,traces-apm*…` | APM traces |

## Service Identification
Filter by **`service.name`** (= k8s deployment name), e.g.:
- `backend-wellness-offers` (nested log JSON says `"service":"offer-service"`)
- other deployments follow the repo name: `backend-wellness-consultation`, `backend-wellness-oms`, etc.

Useful structured fields (top-level, ECS via filebeat): `kubernetes.pod.name`,
`kubernetes.namespace`, `container.image.name` (carries the deploy tag, e.g.
`...:prod-eks-1287bf8e-20260818-094358`), `@timestamp`, `message`.

## IMPORTANT: Log Structure (same quirks as old ELK)
- `message` is a **nested JSON string**: `level`, `service`, `log_type`, `message`,
  `correlationId`, `traceId`, `http` (with `requestBody`), `context`, `pm`
- There is **NO top-level `level` field** — match `ERROR`/`WARN` inside `message` text,
  then confirm level by regex
- The nested JSON is often **malformed** (`"uptime":,` in the `pm` block) → use **regex**
  (`re.search(r'"level":"(\w+)"', raw)`), NOT `json.loads()`
- Some lines are plain text (APM agent, startup banners) — regex may find no level; treat as PLAINTEXT
- A `match` on `ERROR` also hits plaintext APM lines — always verify with the level regex

## Query Templates

**Errors for a service (adjust range):**
```bash
curl -sk -u 'elastic:jkKvHzz0tujNij76DXGxixsj' \
  'https://kibana-prod.onsurity.tech/internal/search/es' \
  -H 'Content-Type: application/json' -H 'kbn-xsrf: true' \
  -H 'x-elastic-internal-origin: Kibana' -d '{
  "params": {
    "index": "logs-java-default",
    "size": 100,
    "sort": [{"@timestamp": {"order": "desc"}}],
    "query": {"bool": {"must": [
      {"match_phrase": {"service.name": "<SERVICE_NAME>"}},
      {"query_string": {"query": "message:(ERROR OR Exception)"}},
      {"range": {"@timestamp": {"gte": "now-2h"}}}
    ]}},
    "_source": ["@timestamp", "kubernetes.pod.name", "message"]
  }
}'
```

**Search by UUID / trace / keyword:** replace the `query_string` with
`{"query_string": {"query": "\"<UUID_OR_KEYWORD>\""}}`.

**Pod/deploy churn (aggregation):** `"size": 0` plus
`"aggs": {"pods": {"terms": {"field": "kubernetes.pod.name", "size": 30}}}`.
Multiple pod-template hashes in a short window = rolling deploy;
`elastic-apm-...-shutdown-hook` + "Tracer switched to STOPPED state" lines = graceful JVM shutdown (deploy), not a crash.

**Discover data views:** `GET /api/data_views` (Basic auth + `kbn-xsrf: true`).
**Resolve a dataViewId from a Kibana URL:** `GET /api/data_views/data_view/<id>`.

## Arguments (`$ARGUMENTS`)
- Service name → `service.name` match_phrase (default index `logs-java-default`; use `logs-*-default` if unsure of language)
- Time range `15m/1h/6h/1d/7d` → `now-X`. Default: `1h`
- UUID-looking arg → quoted `query_string` search across `logs-*-default`
- Level keywords `error/warn/info` → message filter + regex confirmation. Default: `ERROR`

## Analysis & Output
- Filter health-check noise (`/actuator/health`, `kube-probe`) unless asked
- Confirm levels via regex; group by `traceId`/`correlationId`; show stack traces
- Summarize: time range, total hits, error counts by type, top errors w/ timestamps, patterns, next steps
- Label anything uncertain as HYPOTHESIS per global RCA discipline
