---
name: project-dc-consultation-count-logic
description: "How DC free-consultation entitlement (free vs Rs.2 paid) is computed in backend-wellness-consultation, and a known data-loss bug"
metadata: 
  node_type: memory
  type: project
  originSessionId: 78c2abb8-8ab7-42db-9331-4237a5bb13e6
---

In `backend-wellness-consultation` (`~/Desktop/backend-wellness-consultation`), the app shows **free** vs **paid (Rs.2)** doctor-consultation based on `UserEntity.noOfConsultationsLeft`. The count endpoint `GET /api/v2/user/{userId}/onBeHalfOf/{memberId}/count` (`UserControllerV2` → `HomepageService.getConsultationCount`) takes the PAID branch when `!isABeneficiary || noOfConsultationsAvailable == 0 || wellnessDependant`.

Entitlement is seeded from EmployeeSure plans: `countConsultations` → `countConsultationsPlanWise` grants `CONSULTATION_ADDITION (=5) × completed-months` only for plan `category ∈ {health, accident, topaz, life}`. `countNoOfMonthsFromJoining` is always ≥1 (has a `+1`), so months is never the cause of 0. `reviseUsersConsultationCountV2` only recomputes once per month (`isUsersUpdatedInCurrentMonth`), so a bad 0 won't self-heal until next month.

**Known bug (fix branch `fix/dc-free-consultation-zeroed-by-plandetails`, June 2026):** `BeneficiaryConsumer.modifyPlanDetails()` REPLACED real `plan_details` with an empty object `[{}]` on BENEFICIARY_UPDATE events, wiping the member's entitlement to 0/0; plus unguarded `for` loops over a null `planDetailsList` (ConsultationService:167, BeneficiaryConsumer:140) threw NPEs that were swallowed, leaving 0. Symptom: an eligible member (e.g. Md Hasan, userId 6544eb3903bd11038582a991) saw only the Rs.2 paid option.

**Why/How to apply:** if someone reports "free consultation not showing" for an eligible member, check this count path first. Related: [[reference_elk_console_proxy_endpoint]], [[project_letsdoc_instant_video]].
