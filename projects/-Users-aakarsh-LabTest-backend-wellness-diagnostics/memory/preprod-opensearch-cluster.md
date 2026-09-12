---
name: preprod-opensearch-cluster
description: "Preprod baremetal OpenSearch cluster details for backend-wellness-diagnostics (address, real version, compat mode, index state)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 238df83a-8e2d-488d-a7e6-528914ca4e5f
  modified: 2026-08-13T11:50:17.086Z
---

The diagnostics preprod-baremetal search cluster is **OpenSearch 1.3.20** (3 nodes, cluster_name
`elastic-dev`, nodes `elastic-dev-nodes-0/1/2`), reachable at `http://10.40.1.99:9200` with **no
auth**. Dashboards/dev-tools at `http://10.40.1.98:5601`. It runs with the ES compatibility
override, so `GET /` reports version **7.10.2** with an OpenSearch tagline — check
`/_cat/nodes?h=version` for the real version.

As of 2026-08-13: indices `lab_test_v1` (961 docs) and `lab_test_v2` (928 docs) were rebuilt with
explicit `nested` mappings on `providers` and `testsIncluded` (originally dynamic-mapped as
`object`, which made the service's nested queries fail). `lab_test_final` (811 docs) exists but is
not referenced by the code. Note: `_cat/indices docs.count` counts Lucene docs including nested
children (shows ~1.8k/2k); use `/_count` for real doc counts.

The service migration to spring-data-opensearch is on branch `preprod-baremetal` of
backend-wellness-diagnostics ([[build-needs-jdk17]] applies for compiling it).
