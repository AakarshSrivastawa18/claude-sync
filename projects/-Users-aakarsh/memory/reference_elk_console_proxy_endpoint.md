---
name: reference-elk-console-proxy-endpoint
description: How to actually query the Onsurity prod ELK stack — which endpoint works vs returns empty
metadata: 
  node_type: memory
  type: reference
  originSessionId: 78c2abb8-8ab7-42db-9331-4237a5bb13e6
---

When querying the Onsurity production ELK stack (`https://elk.prod.onsurity.com`, basic auth), the endpoint documented in the `/ELK-Logs` skill — `elasticsearch/*/_search` and `elasticsearch/<named-index>/_search` — **returns 0 hits / "Not Found"** for the real log data (the `*` pattern doesn't resolve the log indices, and named indices 404 via that proxy path).

What actually works: the **Kibana console proxy**:
`GET /api/console/proxy?path=prod-service-java-*/_search&method=POST` with the JSON query as the body, headers `Content-Type: application/json` + `kbn-xsrf: true`.

- Java service logs live in `prod-service-java-*`; Node.js in `prod-service-nodejs-logs-v2*`.
- `track_total_hits:true` gives real totals; aggregations on `*` fail, so target the named index pattern via the console proxy path.
- The `message` field holds a nested JSON string (often slightly malformed in the `pm` block) — parse with regex, not json.loads. Long messages are truncated by ELK.

**Why:** saved hours of dead-ended `elasticsearch/*/_search` calls during the DC free-consultation debug. **How to apply:** go straight to the console proxy for any prod log search. Related: [[project_letsdoc_instant_video]].
