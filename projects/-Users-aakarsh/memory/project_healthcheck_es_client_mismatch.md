---
name: healthcheck-es-client-mismatch
description: QA ES is 7.17.11 but healthcheck (Spring Boot 4.0.5) + dental use elasticsearch-java 9.2.x — actuator elasticsearch health = DOWN (decode fail on _cluster/health) while real searches work fine
metadata: 
  node_type: memory
  type: project
  originSessionId: 7890cb70-d0cd-495b-9f17-23ebb85ca09d
  modified: 2026-08-12T13:46:13.929Z
---

Verified Aug 12, 2026 by booting healthcheck-backend-service locally (port 8085, qa profile):

- QA Elasticsearch = `http://192.168.1.119:9200`, version **7.17.11** (docker-cluster, single node, status yellow). Creds in the repo `.env` (`elastic` user) work.
- healthcheck-backend-service is on Spring Boot **4.0.5** → pulls **elasticsearch-java 9.2.x** client.
- **Actual queries work**: `GET /api/v1/package/packages-list` returned live docs from `global_catalog_packages` (21 records) through the app's ES client.
- **Actuator `elasticsearch` health = DOWN**: client 9.x parses `_cluster/health` strictly and requires `unassigned_primary_shards`, a field only ES ≥8 returns → `MissingRequiredPropertyException: Missing required property 'HealthResponse.unassignedPrimaryShards'` → `TransportException ... Failed to decode response` → overall `/actuator/health` status DOWN even when everything usable works.
- dental-service (also Boot 4 / client 9.x) shows the exact same elasticsearch DOWN error in its actuator health.

**Why it matters**: any readiness/liveness probe or LB check that reads the aggregate `/actuator/health` will see DOWN until either (a) ES is upgraded to 8.x+, or (b) the elasticsearch health indicator is disabled/replaced (`management.health.elasticsearch.enabled=false` or a custom indicator that pings `/` instead of `_cluster/health`).

**Boot gotcha**: qa profile needs `SPRING_DATA_MONGODB_URI` (not in `.env`) — without it the app fails at startup on `mongoTemplate` (Boot 4 uses `spring.mongodb.uri` prefix). Also note API_CURLS.md is stale: raw-dump `GET /api/v1/providers` no longer exists; packages list lives at `/api/v1/package/packages-list` (page is 1-based). JWT auth is decode-only (no signature check — gateway verifies upstream), see [[healthians-rescode-mapping]] service context.
