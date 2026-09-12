---
name: dental-child-order-e2e
description: "Dental child-order (add-more-procedures) E2E findings — cart item-wipe trap, stub child payment, MDP treatment-id boundary, master-order FAILED regression"
metadata: 
  node_type: memory
  type: project
  originSessionId: bd6f0274-e76f-4c40-add8-433a9a4798e2
  modified: 2026-08-12T13:02:24.440Z
---

Findings from the local dental E2E run on 2026-08-12 (order MOSHOW-1068308, MDP appt 48113, cancelled after test). Extends [[project_dental_service_architecture]] and the Dental-E2E-Flow skill runbook.

- **Cart step-order trap**: the direct QA cart-service `PUT /cart/api/v2/items` (runbook Step 4, needed for the full address) REPLACES `cartItems` — it wipes the auto-attached consultation SKU. Run dental `PUT /api/v1/cart/update` AFTER the address PUT (update re-attaches the consultation SKU and keeps the address).
- **Add procedures**: `POST localhost:8081/order/api/v2/child/add` works — creates `child_orders` rows with status AWAITING_APPROVAL, metadata preserved (appointmentId, treatment ids, custom keys like toothNumber).
- **Child payment**: `POST /order/api/v2/payment/initiate-child` returns a STUB txn id (`OS-PAY-STUB-{orderId}-{ts}`, the payment-vehicle workaround); `POST /order/api/v2/payment/confirm` with it routes the downstream confirm to only those children + appointmentId from child metadata.
- **MDP boundary**: the second confirm calls MDP `update_authorised_procedure`, which requires REAL `treatmentid`/`treatmentprocedureid` — these only exist after a dentist creates a treatment plan in MDP's PMS (TPA API cannot create one; `appointment_details` on a fresh appt shows no treatment). Fabricated ids → MDP "treatmentprocedureid is wrong" → dental returns UNPROCESSABLE → OMS marks those children FAILED.
- **Possible bug (VERIFIED behavior, unassessed severity)**: the failed child-procedure confirm also flipped the MASTER order CONFIRMED → FAILED (payment_status stayed SUCCESS, consultation child stayed CONFIRMED/CONSULTATION_BOOKED). A failed top-up should arguably not regress the whole order. Mechanism per dental OrderServiceImpl "definitive rejection → order FAILED" path.
