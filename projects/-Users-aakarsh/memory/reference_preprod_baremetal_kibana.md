---
name: PreProd BareMetal Kibana Access
description: How to query kibana.preprod.onsurity.org — console proxy disabled, use /internal/search/es; level needs .keyword; empty {} response means bad field
type: reference
originSessionId: bfff364b-80df-4105-baea-100533bb9efa
---
The PreProd BareMetal Elastic stack (`https://kibana.preprod.onsurity.org`, basic auth `elastic`, skill `/PreProd-logs-BareMetal`) behaves differently from prod ELK:

- `/api/console/proxy` is **disabled** (400 "not available with the current configuration") — the opposite of prod, where the console proxy is the only thing that works.
- What works: `POST /internal/search/es` with headers `kbn-xsrf: true` + `x-elastic-internal-origin: Kibana`, body `{"params":{"index":"logs-*-preprod","size":N,"body":{<ES DSL>}}}`. Results wrapped in `rawResponse`.
- Indices: `logs-java-preprod`, `logs-nodejs-preprod` (also `logs-*-qa` data views exist on the same Kibana). Docs are clean structured JSON (top-level `level`, `service.name`, `traceId`) — no nested-JSON regex parsing needed, unlike prod.
- Gotchas: `level` is text-mapped → term filters need `level.keyword` (plain `level` silently returns 0). Invalid field in a query/agg returns `{}` instead of an error.

**How to apply:** for any preprod baremetal log query, go straight to `/internal/search/es`; full details in `~/.claude/skills/PreProd-logs-BareMetal/SKILL.md`.
