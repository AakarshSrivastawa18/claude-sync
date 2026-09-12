---
name: project_dc_consultation_negative_race
description: Root cause of consultation count = 0 / negative for users — SQS write-path race in dc-consultation-service during plan migration
metadata: 
  node_type: memory
  type: project
  originSessionId: 90155ea0-87a3-47a5-820e-2e3864f1e012
---

On 2026-06-24 a mass re-endorsement/plan-migration batch corrupted consultation counts for ~66 users (negative writes) / ~91 users (final value ≤ 0, shown as 0 in app). Investigated via Payal Thakwani (beneficiary OSHB-A8006835, user_id 68f74433a88cbd1faba4bbea).

**Mechanism:** A user with multiple subscriptions (e.g. 3 "Ruby Prime 56" subs: 1 active + 2 deactivated/superseded) gets one endorsement SQS message per subscription. The active plan's message *adds* its allocation (+15); the deactivated plans' messages *subtract* their old allocations. `dc-consultation-service` processes these concurrently (Payal's #1/#2 hit the same millisecond 15:51:28.703 on different threads) doing a read-modify-write with **delta arithmetic and no lock on the write path** → lost-update race → counter underflows below 0 → floored to 0 on read ("User has free consultation left: false").

**Three defects:** (1) read path `getConsultationCount` acquires a Redis lock but the SQS **writer does not** (asymmetric locking); (2) delta arithmetic instead of absolute set, with no non-negative floor; (3) no SQS idempotency/dedup. Stays broken because the *"Users for userId X were already updated in current month, skipping EmployeeSure API call"* guard blocks re-sync until next month.

**Fix:** lock the SQS write path with the same per-user key the read path uses; recompute total as an absolute SUM over the user's *active* subscriptions (not ±deltas) with GREATEST(x,0); dedup endorsement messages; revisit the monthly-skip guard.

**Remediation:** reset the monthly-update flag for affected user_ids so EmployeeSure recomputes, rather than manual UPDATEs. Related: [[project_dc_consultation_count_logic]].
