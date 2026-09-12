---
name: dental-order-create-wallet-empty-children
description: "Dental /orders/create 422 UNPROCESSABLE when a wallet is applied: OMS sends childPaymentDetailDTOs=[] + transactionAmount=0 → payments OS_PAY_4072 → rollback; caused by dental's consultation-only payable vs cart-wide appliedWallets"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-11T07:36:59.120Z
---

**VERIFIED Sep 9 2026** (dental QA pod logs + OMS QA logs correlationId f65cdbf7-8a06-4694-bfb5-3bf3d6c6bb5d + cart API + OMS DB):

`POST /dental/api/v1/orders/create` (cartId 2616) → 422 `UNPROCESSABLE "order creation failed: We are facing issue while placing order"`. Full chain:
1. Dental `toConsultationOnlyTotals` sends `totals.payable = 500` (consultation line's discountedPrice) and forwards **cart-wide `appliedWallets` verbatim** — its own javadoc flags this as an open item.
2. Applied wallet (Flex Premium SPLIT-04, `applied:true`, appliedAmount 3000) has `applicableItems` for BOTH lines: procedure 2500 + consultation 500. Cart `finalPayableAmount` = **0**.
3. OMS child `total_amount` = item **discountedPrice** (verified: cart 1951 discounted 12000 → child total 12000). So children = 2500 and 500.
4. OMS `buildChildPaymentDetails` (commit 65a8f4c, Sep 7 — my wallet-subtraction change, live in image `on-prem-qa-09-09-26-01-49-32`) computes `total − promo − wallet` = 0 for both and **drops zero lines** → `childPaymentDetailDTOs=[]`, `transactionAmount=0`. Log: `saveOrderPaymentDetails - per-child PG total 0 != order payable 500.00`.
5. `totals.payable=500 ≠ 0` so OMS's zero-payable PG bypass never fires → calls payments → payments `@NotEmpty` → **OS_PAY_4072 `{childPaymentDetailDTOs=must not be empty}`** → `OMS_PAY_ERC_4010` → `OMS_DB_ORD_4005` → **whole order rolled back** (MOSHOW-1069812 absent from DB).

**Why:** two defects compound — (a) dental's payable ignores wallet and its forwarded wallet covers a procedure line it isn't collecting; (b) OMS's code comment "fully-zero orders never reach here — totals.payable == 0 bypasses upstream" is FALSE when the caller's payable disagrees with per-child arithmetic. Pre-Sep-7 this same cart would have been charged 3000 (wallet double-collect) instead of failing — the change converted a silent overcharge into a hard failure.

**How to apply:** fix candidates — OMS: guard empty childPaymentDetails (skip PG + treat as zero-payable, or error clearly); dental: scope wallet to the consultation line and subtract it from `payable`. Dental orders last succeeded Sep 4 (no wallet applied). QA OMS logs: Portainer service `order-qa-stack_order-qa` id `mlk6kma8g6zntue7b7chc2b99`; live OMS branch is **on-prem-qa** (not `qa`, which is stale and lacks omsV2). Related: [[dental-service-architecture]], [[dental-child-order-e2e]], [[payments-os-pay-4106]]

**DENTAL-SIDE FIX IMPLEMENTED Sep 11 2026** (local dental-service working tree, uncommitted, TDD, full suite green — reproduced again on cart 3147 same day): new `service/ConsultationWalletScope` scopes applied wallets to the consultation line (`applicableItems` filtered to the consultation SKU, per-wallet `appliedAmount` recomputed, capped at consultation payable; procedure-only wallets dropped). `OrderCreationServiceImpl` sends `totals.walletSavings` = scoped share and `payable` = discounted − share (0 when fully covered → OMS zero-payment bypass + async self-confirm, wallet hold = consultation share only); `CartServiceImpl.consultationOnlyBill` uses the same scoper so review == charge (subWalletDeduction now 0 by design). OMS defensive guard (empty children + payable>0) still NOT done. Untested against QA E2E as of writing.
