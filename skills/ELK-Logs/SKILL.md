---
name: ELK-Logs
description: Fetch and analyze production service logs from the Onsurity ELK stack (Elasticsearch/Kibana). Use when the user wants to check production logs, debug errors, search for specific request IDs, or monitor services.
argument-hint: "[service-name] [time-range] [filter]"
allowed-tools: Bash(curl *)
---

# Production ELK Logs

Fetch and analyze logs from the **Onsurity Production ELK Stack**.

## Connection Details
- **ELK URL**: `https://elk.prod.onsurity.com`
- **Username**: `aakarsh_srivastawa`
- **Password**: `cpmYM6nBwH14DrwZ`
- **Auth**: HTTP Basic Auth

## Known Index Patterns
- `7f73554a-acf5-4513-88f8-3c3d79b0aca3` — Default log index

## Known Service Names (from `service.keyword` field)
Map user-friendly names to ELK service values:
- `dc-consultation` / `doctor-consultation` → `dc-consultation-service`
- `payment` → `payment-service`
- `apigateway` / `gateway` → `backend-platform-apigateway-service`
- `identity` → `identity-service`
- `diagnostics` → `diagnostics-service`
- `oms` → `oms-service`
- `authentication` / `auth` → `authentication service`
- `alert` → `alert service`
- `claim` → `claim-service`
- `offers` → `offer-service`
- `cart` → `cart-service`
- `home` → `home service`
- `chatbot` → `chatbot-service`
- `hrms` → `hrms integration service`
- `oncore` → `oncore`
- `communication` → look in `prod-service-nodejs-logs-v2*` index
- `billing` → `billing-service`
- `rbac` → `backend-platform-rbac-service`
- `master-data` → `master-data-service`
- `onboarding` → `onborading-orchetrator`

If the user says a partial name, match it to the closest service above.

## IMPORTANT: Log Structure
- Java service logs are in index `prod-service-java-*`, Node.js in `prod-service-nodejs-logs-v2*`
- The top-level fields are: `@timestamp`, `message`, `service`
- The `message` field contains a **nested JSON string** with: `@timestamp`, `level`, `service`, `log_type`, `message`, `correlationId`, `traceId`, `spanId`, `context`, `http`, `pm`
- There is **NO top-level `level` field** — you MUST search for `ERROR`/`WARN` inside the `message` text
- The nested JSON is often **slightly malformed** (truncated numbers in `pm` block), so use **regex** to extract fields, NOT `json.loads()`
- Use regex like: `re.search(r'"level":"(\w+)"', raw)` to extract level
- Use `{"match": {"message": "ERROR"}}` in ES query, then filter by regex in Python

## Steps

### 1. Discover available indices (if needed)
If you need to find the right index for a service:
```bash
curl -sk -u "aakarsh_srivastawa:cpmYM6nBwH14DrwZ" \
  "https://elk.prod.onsurity.com/api/saved_objects/_find?type=index-pattern&per_page=50" \
  -H "kbn-xsrf: true" | python3 -m json.tool
```

### 2. Search for logs
Use the Elasticsearch `_search` API via Kibana proxy. Adjust the query based on user's request.

**Search errors for a specific service (last N days):**
```bash
curl -sk -u "aakarsh_srivastawa:cpmYM6nBwH14DrwZ" \
  "https://elk.prod.onsurity.com/elasticsearch/*/_search" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -d '{
    "size": 100,
    "sort": [{"@timestamp": {"order": "desc"}}],
    "query": {
      "bool": {
        "must": [
          {"match_phrase": {"level": "ERROR"}},
          {"range": {"@timestamp": {"gte": "now-2d", "lte": "now"}}}
        ],
        "should": [
          {"match_phrase": {"service": "<SERVICE_NAME>"}},
          {"match_phrase": {"application": "<SERVICE_NAME>"}},
          {"match_phrase": {"kubernetes.container.name": "<SERVICE_NAME>"}}
        ],
        "minimum_should_match": 1
      }
    },
    "_source": ["@timestamp", "level", "message", "error", "service", "application", "logger_name", "stack_trace", "traceId", "correlationId"]
  }'
```

**Search by a specific UUID/ID (e.g., consultation ID, request ID):**
```bash
curl -sk -u "aakarsh_srivastawa:cpmYM6nBwH14DrwZ" \
  "https://elk.prod.onsurity.com/elasticsearch/*/_search" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -d '{
    "size": 100,
    "sort": [{"@timestamp": {"order": "desc"}}],
    "query": {
      "bool": {
        "must": [
          {"query_string": {"query": "\"<UUID>\""}},
          {"range": {"@timestamp": {"gte": "now-7d", "lte": "now"}}}
        ]
      }
    }
  }'
```

**Search with a keyword/text filter:**
```bash
curl -sk -u "aakarsh_srivastawa:cpmYM6nBwH14DrwZ" \
  "https://elk.prod.onsurity.com/elasticsearch/*/_search" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -d '{
    "size": 50,
    "sort": [{"@timestamp": {"order": "desc"}}],
    "query": {
      "bool": {
        "must": [
          {"query_string": {"query": "<KEYWORD>"}},
          {"range": {"@timestamp": {"gte": "now-2d", "lte": "now"}}}
        ]
      }
    }
  }'
```

### 3. Parse arguments from `$ARGUMENTS`
- First argument: service name or UUID — detect by format (UUID has dashes/hex pattern)
- Time range keywords: `1h`, `6h`, `1d`, `2d`, `7d`, `30d` → map to `now-Xd` etc. Default: `2d`
- Level keywords: `error`, `warn`, `info` → filter by level. Default: `ERROR`
- Any other text: use as a keyword filter in `query_string`

### 4. Handle API variations
The ELK API endpoint might vary. If `elasticsearch/*/_search` fails, try these alternatives:
- `https://elk.prod.onsurity.com/elasticsearch/_all/_search`
- `https://elk.prod.onsurity.com/api/console/proxy?path=_search&method=POST`
- `https://elk.prod.onsurity.com/internal/search/es`

If all fail, try listing indices first:
```bash
curl -sk -u "aakarsh_srivastawa:cpmYM6nBwH14DrwZ" \
  "https://elk.prod.onsurity.com/elasticsearch/_cat/indices?v" \
  -H "kbn-xsrf: true"
```

### 5. Analyze the logs
- Parse the JSON response — logs are in `hits.hits[]._source`
- Filter out health check noise (`/actuator/health`, `/health`) unless specifically asked
- Highlight **ERROR** and **WARN** level entries
- Group related logs by `traceId` or `correlationId` if available
- Show stack traces for exceptions
- Identify patterns: recurring errors, spikes, common root causes

### 6. Present a clean summary
- **Time range** covered by the results
- **Total hits** found
- **Error count** by type/category
- **Top errors** with timestamps, messages, and stack traces (truncated if long)
- **Patterns**: recurring issues, affected endpoints, frequency
- **Recommendations**: possible root causes and next steps
