---
name: WE-1915 Healthians booking failures RCA
description: "Aug 2026 Healthians failures: freezeSlot RES0011 failure is ignored (OrderService.freezeSlots returns null → books stale slot → RES0003); combination check gap for package-content tests"
type: project
originSessionId: 37e21a66-67fe-4395-844f-2843c3d1d780
---
WE-1915 (Aug 4, 2026, reporter Ananya Prabhu): 4 orders failed with "slot allocated to another booking" AFTER the Jul 30 fix; plus 1 order failed with test-combination error.

**Issue 1 — slot failures (VERIFIED via prod ELK, all 4 orders: COSHOW-1977580/1977610/1977796/1978707):**
- Sequence per order: `freezeSlot_v1` → `{"status":false,"message":"Slot not available.","resCode":"RES0011"}` → code ignores failure → `createBooking_v3` with the original (dead) slot → RES0003.
- Defect: `OrderService.freezeSlots()` (~line 497-503) only checks `data.slot_id != null`; a freeze FAILURE (`status:false, data:null`) is treated the same as "missing slot_id" → returns null → caller (line 597-601) logs "falling back to original stm_id" and books anyway. That log fired exactly 4/4 times.
- The Jul 30 fix (2b91118f, WE-1872, SlotUtils) handles a DIFFERENT failure mode: slot-ID rotation at cart-validation time. It IS deployed (81 "Persisted rotated slot id" hits/14d) and works; it cannot help when the slot is genuinely gone at payment-success time.
- Note: WE-1872 commit lives only on branch `WE-1872`, not merged to main (as of Aug 4) — deployed from branch.
- Fix direction: treat `status:false` from freezeSlot as hard failure → retry with re-fetched slots / alternate slot before createBooking, or fail fast without calling createBooking.

**Issue 2 — combination error (VERIFIED occurrence, cause is HYPOTHESIS):**
- COSHOW-1977804 (Aug 1 17:52): freeze OK, `createBooking_v3` → RES0002 "Calcium Total, Serum || Kft With K || Phosphorus-inorganic, Serum Can't Be Combined Together In This Booking".
- "Kft With K" was NOT a line item — order had Male+Female Comprehensive Full Body Checkup packages + standalone Calcium + Phosphorus. Hypothesis: KFT With K is inside the comprehensive package; WE-1823 validation (MemberDetailsService, deal-level restricted_lab_test between cart items) misses package-content↔standalone conflicts, and/or is per-member while Healthians restriction is per-booking (multi-customer booking). Verify via provider_lab_test.restricted_lab_test rows + package composition.

Repo: /Users/aakarsh/LabTest/backend-wellness-diagnostics
