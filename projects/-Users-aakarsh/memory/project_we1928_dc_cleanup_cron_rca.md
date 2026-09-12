---
name: we1928-dc-cleanup-cron-rca
description: "WE-1928 DC cancel-cron RCA (corrected) — cron ran Mar 20→May 27 2026 only because auth filter was broken-open; WE-1083 fix (return shouldExclude) started enforcing auth May 28, killing the tokenless trigger until Aug 10 exclusion fix"
metadata: 
  node_type: memory
  type: project
  originSessionId: afbf88e6-75f8-4d93-a918-037567ca062a
  modified: 2026-08-19T10:20:15.544Z
---

WE-1928 ("DC cancel cron is not working") — CORRECTED RCA, verified in prod ELK + git (Aug 19, 2026).
An earlier version of this memory claimed the cron "never ran in prod" — that was WRONG; prod logs disproved it.

Verified timeline (prod ELK `prod-service-java-*`, service dc-consultation-service; consultation repo git):
- Cron = external scheduler curls `POST /api/v2/order/cleanup/trigger` daily at 22:30 UTC (4:00 IST). No in-app @Scheduled.
- **First-ever prod execution: Mar 20, 2026** (WE-911 merged Mar 11 added Ongoing coverage + fixed inverted 48h window; before that endpoint existed but didn't cover Medibuddy Ongoing).
- Ran Mar 20→~Apr 1, gap most of April (weeks Apr 6–26, cause unverified), resumed Apr 27→**last success May 27, 2026 22:30 UTC**.
- **Why it worked despite never being in auth.exclude.urls**: `RequestResponseFilter` exclusion check had `return true;` — auth was effectively bypassed for ALL URLs (that unauth-open state was the WE-1083 IDOR vuln). **Origin: commit bec4d84e, Apr 5 2023, UmaShankar Samdwar, "Removed Auth for Stage"** — a staging auth bypass (`return shouldExclude` → `return true`) that shipped to all envs incl. prod and sat for 3+ years.
- **WE-1083 fix (7c2c99c9 / PR #477, merged May 27, 2026; earlier to on-prem-qa via PR #428 Mar 27)** reverted it to `return shouldExclude;` — auth enforced from then on. PR body: "security enhancement"; nobody realized the cron trigger had been implicitly relying on the 2023 bypass. From May 28 the tokenless curl got "Session Token does not contains in header" → "Error while Authenticating" daily (verified via correlationId trace). Trigger requests kept arriving daily through Aug 9 (except ~Jun 1–17 arrival gap, unverified cause) but every one was rejected.
- **Fix: Aug 10, 2026** — endpoint added to auth.exclude.urls (93e3508a / PR #556); runs resumed Aug 10.
- So: outage = May 28 → Aug 9 (~2.5 months), NOT "never ran" and NOT only "Jul 28→Aug 9" (that was just the initially-checked log window).
- Fallout cleanups: WE-659/DO-306 (Jan 5 2026, Medibuddy Ongoing→COMPLETED till Dec 31 '25 — predates first cron run, orders accrued because pre-WE-911 cron didn't cover Ongoing); WE-1925/DO-605 (Aug 11 2026, 3,904 non-terminal orders Jan 1→Aug 9 → CANCELLED).
- Jan–Mar 19 stuck orders explained by: cron not yet executing (first run Mar 20) + pre-WE-911 status/window gaps. Not auth.

Related: [[verify-before-asserting]]
