---
name: prod-eks-kibana
description: Prod EKS Kibana (kibana-prod.onsurity.tech) — console proxy and legacy /elasticsearch proxy disabled; only POST /internal/search/es works; Prod-EKS skill wraps it
metadata: 
  node_type: memory
  type: reference
  originSessionId: 1cf9e61e-2ea5-46d7-a3c4-8dea764c2365
  modified: 2026-08-18T11:00:49.146Z
---

Prod EKS cluster logs live in a separate Elastic stack from the old prod ELK: **https://kibana-prod.onsurity.tech** (Kibana/Elastic 9.4.3, basic auth user `elastic`, creds in the skill file).

- Only working query path (verified 2026-08-18): `POST /internal/search/es` with headers `kbn-xsrf: true` + `x-elastic-internal-origin: Kibana`, ES body wrapped in a top-level `params` object with `index` as a sibling key; response under `rawResponse`. `/api/console/proxy` → 400 (disabled), `/elasticsearch/<idx>/_search` → 404 — same disabled-proxy situation as [[preprod-baremetal-kibana]].
- Index patterns: `logs-java-default` (Spring Boot), `logs-nodejs-default`, `logs-python-default`, `logs-*-default` (all), `logs-eks`.
- Filter services by top-level `service.name` = k8s deployment name (e.g. `backend-wellness-offers`); `container.image.name` carries the deploy tag.
- `message` is the same nested, slightly-malformed JSON string as the old ELK stack — regex extraction, never json.loads. No top-level `level` field.
- The `Prod-EKS` skill (~/.claude/skills/Prod-EKS/SKILL.md) has ready-made query templates.
