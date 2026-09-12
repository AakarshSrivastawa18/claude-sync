---
name: qa-kafka-rogue-consumer
description: QA orders stuck after payment (Sep 7 + Sep 10 2026) — rogue LAN consumers in oms-payment-status-group steal payment_to_oms_status partitions; FITNESS_QA→p3, DOCTORS_QA→p4; live-identified rogue hosts 192.168.3.185 (p0,p1) and 192.168.3.20 (p2,p3)
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c7489c8-8480-4781-8f89-eafa311edd34
  modified: 2026-09-11T08:36:21.111Z
---

Sep 7 2026 QA: DOCTOR orders (e.g. MOSHOW-1069507/1069509) stuck INITIATED after successful
payment. VERIFIED chain: payments-qa got Juspay CHARGED, persisted SUCCESS, and published to Kafka
topic `payment_to_oms_status` key `DOCTORS_QA` ("Message sent successfully", MessageIds logged).
Topic has 5 partitions; Kafka murmur2: DOCTORS_QA→partition 4, WALLET_QA/HEALTHCHECK_QA→0,
WELLNESS_OMS_QA→1 (why other products still worked). QA OMS (1 replica) is in group
`oms-payment-status-group`, but a SECOND consumer with the same client-id pattern
(`consumer-oms-payment-status-group-2-<uuid>`) keeps joining and taking partitions 3-4
(generations 1364/1366/1368 at 09:14/09:22/10:24 UTC, new member uuid each join = restarts).
Partition-4 messages were delivered to the rogue, never QA OMS — and the shared group commits
offsets, so they will NOT replay after the rogue leaves.

Rogue is NOT a swarm replica (service has 1 task) and wasn't this laptop. HYPOTHESIS: a dev running
backend-wellness-oms locally — local/qa properties default `spring.kafka.bootstrap-servers` to the
QA broker `192.168.1.123:29092`, which is reachable from the office LAN, and
`messaging.kafka.consumer.enabled` defaults true, so any local bootRun joins QA's consumer group.

RECURRED Sep 10 2026 with FITNESS (MOSHOW-1070337/1070339 stuck PENDING_CONFIRMATION, so no
invoice — invoice only fires at FULFILLED/CONFIRMED). VERIFIED live via KafkaAdminClient
describe_consumer_groups on 192.168.1.123:29092 (SASL SCRAM admin creds in OMS application-qa):
group `oms-payment-status-group` had 3 members — 192.168.3.185 (client-id ...group-1, p0+p1),
192.168.3.20 (...group-1, p2+p3), QA pod 192.168.1.116 (...group-2, p4 only). Read-only
manual-assign consumer showed both FITNESS_QA payment-SUCCESS events on PARTITION 3
(offsets 36/37, 14:08:42/14:10:31 UTC) — consumed by the 192.168.3.x laptop, which wrote
payment SUCCESS + PENDING_CONFIRMATION to the shared QA MySQL (zero trace in QA pod logs)
but never produced a working fitness confirm. FITNESS_QA murmur2→partition 3. Assignments
reshuffle every rebalance, so which product breaks varies by day.

Unstick stuck orders: `POST https://orders.qa.onsurity.org/order/api/v2/payment/confirm
{userId, orderId, paymentsTxnId, paymentStatus:"SUCCESS"}` (same stub as HC testing).
Preventive fixes: env-suffixed / per-dev group-id, don't default local bootstrap to QA broker,
or disable local kafka consumer by default. Diagnosis recipe: grep OMS logs for "Finished
assignment for group at generation" to spot foreign members; murmur2(key)&0x7fffffff % nParts
for key→partition. Related: [[hc-no-refund-on-cancel]]
