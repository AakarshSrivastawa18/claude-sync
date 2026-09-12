---
name: fitness-local-redis-idempotency-500
description: fitness-service /order/create and /order/confirm throw instant generic 500 locally when Redis is unreachable (qa profile points at otpl-db-redis.otpl.internal)
metadata: 
  node_type: memory
  type: project
  originSessionId: cfbb6e18-ff31-4d71-ab7f-941e9d5fb0dd
---

In fitness-service, `POST /api/v1/fitness/order/create` and `/order/confirm` both start with `idempotentExecutor.execute()` → `RedisIdempotencyStore.getResult()`, which hits Redis with **no try/catch**. If Redis is unreachable the call throws and surfaces as a generic `OSPR_0000` 500 ("Something went wrong") in ~50ms — before any cart/OMS/Fitpass logic runs. Easy to misread as an OMS or Fitpass failure.

The `qa` profile (and base `application.properties`) pin `spring.redis.host=otpl-db-redis.otpl.internal`, which is **not reachable from a local machine** even when a local redis runs on 127.0.0.1:6379.

**Why:** the idempotency store fails closed, not open, so any Redis outage blocks order placement/confirmation entirely.

**How to apply:** when testing the order flow locally, run with `SPRING_REDIS_HOST=localhost`. Confirmed 2026-06-25: Redis throw is the *current* cause of the create/confirm 500 (Lettuce conn exception → catch-all `@ExceptionHandler(Exception.class)` in GlobalExceptionHandler → OSPR_0000). Hardening idea: wrap RedisIdempotencyStore Redis calls and return a typed 503 instead of an opaque 500.

Second, independent issue: even with Redis fixed, OMS QA create returns HTTP 200 + `isSuccess:false`, `OMS_DB_ORD_4005 / OMS_PAY_ERC_4008: "Payment salt key is not configured"` — an OMS-side payment-gateway config gap. OmsClient maps that to a clean 400 (not 500). (OMS QA also intermittently 502s when off the internal network/VPN.)

Dev JWT mint (`/api/v1/dev/auth/jwt`) is `@Profile("local")` only — under qa profile, mint a token manually with the qa `jwt.secret` (HS256, claim `id`). Related: [[jackson3-spring-boot4]].
