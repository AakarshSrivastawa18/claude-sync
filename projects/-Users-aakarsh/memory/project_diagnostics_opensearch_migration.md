---
name: project-diagnostics-opensearch-migration
description: WE-1937 — backend-wellness-diagnostics migrated to spring-data-opensearch 1.4.0 on preprod-baremetal; ES 8 client product-check blocks OpenSearch; sniffer + RHLC auto-config pitfalls
metadata: 
  node_type: memory
  type: project
  originSessionId: 62ca9cb9-3523-47ec-89e6-b33c77a7742e
  modified: 2026-08-13T18:05:13.251Z
---

Tracked in Jira **WE-1937** (created Aug 13, 2026). `backend-wellness-diagnostics` branch `preprod-baremetal` migrated from `spring-boot-starter-data-elasticsearch` (ES 8.11 client — product check refuses OpenSearch) to `spring-data-opensearch-starter:1.4.0` + `opensearch-java:2.15.0`, targeting OpenSearch 1.3.20 at `http://10.40.1.99:9200` (no auth).

Hard-won pitfalls (full details in `~/.claude/decisions.md` entries of 2026-08-13):
- Starter **1.4.0 not 1.5.1** for Boot 3.2.5 (1.5.1 pins the Boot 3.3 line).
- Exclude `opensearch-rest-client-sniffer` — it swaps the LB address for unreachable pod IPs (10.42.x.x).
- Exclude `OpenSearchRestHighLevelClientAutoConfiguration` — duplicate `opensearchClient` bean → `BeanDefinitionOverrideException`.
- Open risk: `lab_test` indices imported with dynamic mappings; `providers`/`testsIncluded` need explicit `nested` mappings or nested queries silently return nothing.
- The branch's artifact can no longer talk to ES 8 / Elastic Cloud — must not reach qa/staging/prod until their clusters migrate.

Related: [[project-healthcheck-es-client-mismatch]] (same ES-client-vs-cluster theme in healthcheck/dental).
