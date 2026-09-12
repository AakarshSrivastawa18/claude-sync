---
name: payments-pending-stuck
description: "QA payments (Sep 7 2026) — terminal S2S failure dropped when txn already PENDING (\"payment status already updated\"), and pendingToAutoFailTime=10 never enforced → orders stuck PENDING forever after card declines"
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c7489c8-8480-4781-8f89-eafa311edd34
  modified: 2026-09-07T12:25:57.201Z
---

VERIFIED on OS-PAY-070926lblLWGlv8EjZ1j (order MOSHOW-1069539, DOCTOR, ₹400): user's card expired.
Browser b2b callback at 11:59:52 → Juspay status PENDING (PENDING_VBV) → payments saved PENDING
(isPgStatusReceived=true) and notified OMS. Juspay S2S at 12:02:44 delivered terminal
AUTHENTICATION_FAILED / errorCode=bounced / "Card has expired. Please use a valid card"
(gateway EASEBUZZ) — payments loaded the PENDING parent and logged
"payment status already updated for paymentsTxnId" and SKIPPED the update. No FAILED persisted,
no FAILED event to OMS. 20+ min later: no auto-fail — client_info has
pendingToAutoFailTime=10/initiatedToAutoFailTime=10 on every client but no scheduler activity
exists in payments logs at all. HYPOTHESIS: S2S handler treats isPgStatusReceived=true as
terminal; the flag is set by the non-terminal PENDING write.

Impact: any decline AFTER reaching PENDING (common 3DS path) → order PENDING forever.
Two bugs to raise on payments-service: (1) S2S must overwrite non-terminal statuses;
(2) auto-fail sweep missing/not scheduled on QA.

Same day, related: wallet double-charge fix in OMS (PaymentInitiateRequest now wallet-net, see
decisions.md Sep 7) and [[qa-kafka-rogue-consumer]] — which by 12:09 had escalated to holding
partitions 0-2 (QA OMS left with 3,4), swallowing a PAID HC order's success event
(MOSHOW-1069541 / OS-PAY-070926GVDSR5XcDokZ1H, ₹120 CHARGED, order stuck INITIATED).
