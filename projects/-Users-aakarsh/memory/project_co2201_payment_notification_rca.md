---
name: CO-2201 Payment Notification RCA + Architecture
description: Preprod baremetal payment-success pipeline — payments publishes per-client Kafka topics from client_info table; CO-2201 = DC topic mismatch + offers prod-URL override
type: project
originSessionId: d933f1ee-f7b7-46fd-b86e-8e23d89bdc5b
---
**Payment-success notification architecture (preprod baremetal, VERIFIED 2026-07-29):**
payments (PG webhook/poll) → `clientNotificationExecutor` → (a) HTTP POST to cart `/cart/api/v1/update-payment-status` (CHECKOUT client), (b) Kafka publish per sub-client via `KafkaProducerService`, topic taken from payments MySQL `client_info.paymentStatusQueueName` (e.g. id=4 DC_PREPROD, id=? OFFER_PREPROD), plus async copy to `payments.payment-status.v1`. Client service consumes → generates invoice via employeesure `generate-wellness-invoice` → POSTs sub-order SUCCESS to OMS `/order/api/v1/user/{uid}/order/{childOrderId}`. Kafka (strimzi) lives on preprod-EKS and is SHARED with baremetal.

**CO-2201 root causes (both verified from logs):**
1. DC: payments publishes to `wellness-doctor-consultation-payment-preprod-eks` (client_info id=4) but dc-consultation subscribes `wellness-doctor-consultation-payment-preprod` (application-preprod.properties:158). Orphaned topic → order stuck INITIATED, no invoice.
2. Offers: baremetal offer-service ran profile=preprod but called PROD `api-employeesure.onsurity.com` + `api.onsurity.com` (values match application-production.properties) → invoice written to PROD Mongo. Repo preprod properties at deployed commit are correct (in-cluster URLs); override comes via `spring.config.import=optional:file:.env` rendered by consul-template sidecar → baremetal Consul KV holds prod values for `employeesure-base-url`/`global-service-base-url` (KV itself not yet inspected).

**How to apply:** for any preprod payment-flow bug, first check payments' `client_info.paymentStatusQueueName` vs the consumer's `partitions assigned` startup logs, and verify runtime URLs in logs against the env properties file — consul-template `.env` overrides silently win over profile properties.
