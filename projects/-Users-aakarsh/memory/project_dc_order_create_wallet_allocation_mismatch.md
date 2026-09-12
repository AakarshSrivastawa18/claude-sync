---
name: dc-order-create-wallet-allocation-mismatch
description: "DC /order/create 400 'PLEASE TRY AGAIN LATER' = OMS wallet validation rejects the wallet service's OWN split: capped appliedAmount (400) != uncapped per-item applicableAmount (500)"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-09T11:26:20.997Z
---

**VERIFIED Sep 9 2026** (consultation QA logs corr `dd00840e`, OMS QA logs corr `9ddf0b13`/`27efb0eb`, live cart API, cart source):

`POST /dc/api/v1/order/create` cartId 2637 → **400** `"Order creation failed: PLEASE TRY AGAIN LATER"`. Chain:
1. consultation-service validates cart fine (slot VALID) → calls OMS `/order/api/v2/create`.
2. OMS `validateWallets` → POST `wallet.staging.onsurity.org/api/v1/wallets/validate-wallets`, forwarding per-item `applicableAmount` as `allocatedAmount` and wallet-level `appliedAmount` verbatim (`OrderServiceV2` ~4408-4416).
3. Wallet service returns `isValid=false`, `errorCode=WALLET_VALIDATION_FAILED`, **`errorMessage="Item allocations total ₹500.0 but appliedAmount is ₹400.0"`, `field=wallet_396`**.
4. OMS throws `OMS_REQ_001 INVALID PARAMETER` → displayMessage `PLEASE TRY AGAIN LATER` → DC maps to 400. No order row created.

**Root cause (self-inconsistent wallet-service split):** cart item = ₹900 (actual 1000 − 100). Two sub-wallets of walletCode SPLIT-10, each `perTxnLimitValue` 500:
- userBenefitId 395: appliedAmount 500, Σ applicableAmount 500 → consistent
- userBenefitId **396**: appliedAmount **400** (capped so total = 900), Σ applicableAmount **500** (left uncapped) → **inconsistent**
The wallet-level total was capped but the per-item allocation was NOT propagated. The cart service is a pure pass-through (`applicableItems` exists only in `supporting_services/wallet/WalletCalculationResponse`; cart never builds/adjusts it), so the payload originates in the wallet service's calculate/eligible-wallets response — and the same wallet service's validate endpoint then rejects it.

**RECURRING — 3 distinct wallet ids so far** (all same defect: capped `appliedAmount` 400 vs uncapped item allocation 500): `wallet_396` (cart 2637), `wallet_404` (direct API repro), `wallet_405` (cart 2769, Sep 9 11:20–11:22, three 400s, no order created). It fires **whenever 2+ sub-wallets are applied and the last one is capped** to make the split equal the payable; a cart with only ONE applied wallet is consistent and succeeds (cart 2777: benefit 405 alone = 500/500 ✓). Good ammunition for the wallet team: the failing wallet id varies, the arithmetic doesn't.

**SELF-CONTAINED 2-CALL REPRO (captured live Sep 9 '26, no cart/OMS involved) — hand this to the wallet team:**
1. `POST https://wallet.staging.onsurity.org/api/v1/wallets/eligible-wallets` body `{userId:662764a3317f5bba50938a57, productType:DOCTOR, mode:ONLINE, cartItems:[{cartItemId:3305, skuId:6a57694d762a3bf2a77cd04a, memberId:2c94270c-6113-49e6-8537-141cb8200f77, quantity:1, relation:SELF, actualPrice:1000, discountedPrice:900}], userBenefitIds:[395,396]}` → returns totalSavings 900 with TWO applied wallets: benefitId 396 appliedAmount 500 / allocation 500 (ok) and **benefitId 404 appliedAmount 400 / allocation 500 (inconsistent)**.
2. Feed those two applied wallets verbatim into `POST /api/v1/wallets/validate-wallets` (map `applicableItems[].applicableAmount` → `itemAllocations[].allocatedAmount`) → `isValid:false`, benefit 404 `validatedAmount:0`, `validationMessage/errorMessage = "Item allocations total ₹500.0 but appliedAmount is ₹400.0"`, `field=wallet_404`, `validatedTotalDeduction:500`.
Wallet ids vary per run (cart 2637 showed field=wallet_396); the defect always lands on whichever applied wallet gets **capped** to make the split total the payable. Both endpoints are the SAME service → self-inconsistent contract.

**How to apply:** fix belongs in the **wallet service** (cap `applicableItems[].applicableAmount` alongside `appliedAmount`, so Σ allocations == appliedAmount per wallet). Reproduce by applying 2 sub-wallets of one walletCode whose per-txn limits exceed the item price. Optional hardening: OMS could normalize/scale allocations before forwarding rather than sending a payload its own downstream will reject.

**NOT the same as** [[dental-order-create-wallet-empty-children]] (that one = empty childPaymentDetailDTOs → OS_PAY_4072). Both are wallet-related create-order failures but different layers. Zero-payable DOCTOR carts without this split DO succeed (MOSHOW-1069825/1069829, total 0.00).
