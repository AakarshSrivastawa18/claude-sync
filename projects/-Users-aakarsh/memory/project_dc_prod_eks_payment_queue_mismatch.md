---
name: project-dc-prod-eks-payment-queue-mismatch
description: Prod incident (Aug 20 2026) — DC prod-EKS cutover listens on ...-payment-prod-eks while payments still publishes to ...-payment-prod; paid consultations stuck CREATED
metadata: 
  node_type: memory
  type: project
  originSessionId: 78611686-7602-4d4e-b8ef-29103edf2b89
  modified: 2026-08-20T15:32:46.196Z
---

**VERIFIED 2026-08-20.** After dc-consultation cut over to prod-EKS (old-cluster last log
`2026-08-19T18:13:24Z`; EKS traffic ramps from the 18:00 Aug-19 bucket), **every paid consultation
is stuck at order status CREATED** even though the user's money was collected.

Cause — payment-confirmation queue name mismatch:
- payment-service (still on the OLD cluster, logs to `elk.prod.onsurity.com`) publishes
  `Sending to wellness-doctor-consultation-payment-prod message` (name from payments MySQL
  `client_info.paymentStatusQueueName`).
- dc-consultation on prod-EKS is rendered by its `consul-config-loader` init container with
  `payment-confirmation-queue = wellness-doctor-consultation-payment-prod-eks` **and**
  `messaging.kafka.topic = wellness-doctor-consultation-payment-prod-eks`
  (pod `backend-wellness-consultation-6485b997c-n5wwz`). Consul KV wins over
  `application-production.properties` (which has the correct non-`-eks` name).
- Nothing publishes to the `-eks` queue (0 hits/7d). DC ran `updatePaymentConfirmationStatus`
  0 times in 7d on EKS ("Payment confirmation: Retrieved flow flag" = 0), while its JMS/SQS
  listener is healthy (still consuming `beneficiary_data_sync_prod-eks`).
- Control: COSHOW-1999851 (₹199, 2026-08-19T05:34, pre-cutover) logged "Message Received from SQS"
  → invoice generated. Post-cutover: 0/7 paid orders progressed.

Same failure class as [[project_co2201_payment_notification_rca]] (CO-2201, preprod).

**RESOLVED 2026-08-20T15:13Z**: new pods `backend-wellness-consultation-58c578d798-*` render
`payment-confirmation-queue = wellness-doctor-consultation-payment-prod` (no `-eks`), and the
11-message backlog drained 15:14:10–15:14:41 — so the messages were NOT lost, just unconsumed for
~11h14m (SQS retention held them). Net window of impact: 2026-08-19 ~18:13Z → 2026-08-20 15:13Z.

Second, independent failure hit the drained orders: Practo `POST bridge.practo.com/api/v1/consult/transactions`
returns HTTP 500 `{"error":"internal_error"}` → `OS_OFF_ERC_4023`, 2,329 occurrences in 3 days and rising
(vendor PD5 is the only video-capable vendor for non-GP specialities, so there is no fallback).
See [[reference_practo_partner_api]].

**Debug note:** prod services are mid-migration, so logs are SPLIT across two stacks — old ELK
(`elk.prod.onsurity.com`) and prod-EKS Kibana (`kibana-prod.onsurity.tech`, `service.name`
= deployment name e.g. `backend-wellness-consultation`). A service "having no logs" in one stack
means nothing; always check both. See [[reference_prod_eks_kibana]] and
[[reference_elk_console_proxy_endpoint]].
