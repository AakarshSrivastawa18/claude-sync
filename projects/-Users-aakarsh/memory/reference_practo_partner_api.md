---
name: reference_practo_partner_api
description: "Practo partner API endpoints/keys per env for DC booking, and the OS_OFF_ERC error-code meanings"
metadata: 
  node_type: memory
  type: reference
  originSessionId: b50c17da-97c8-4834-98de-bdd3a1bedc98
originSessionId: 606e6a87-5dbd-46e5-ab4d-16af0c6303c2
---
Practo is a DC vendor (providerId **PD5**) in backend-wellness-consultation. Booking a Practo-routed consultation calls Practo in two steps: create user → create transaction.

**Endpoints (config in `application-<env>.properties`, keys `provider-practo-*`):**
- Create user: `POST {base}/api/v1/user` — body `{"phone_number":"+91...","name":"..."}`, header `x-api-key: {key}`. Code: `PractoServiceV2.callPractoUserAPI()`.
- Create transaction: `POST {base}/api/v1/consult/transactions`.
- QA base: `https://bridge-hello.practodev.com` (Practo dev/sandbox) · preprod: `bridge-latest.practo.com` · prod: `bridge.practo.com`.
- **Working keys (verified 2026-07-21 by live curl):** `bridge-latest` accepts `32I5Z9LeOXzBn1h1kQhIllsB9GoEASj7` (the prod key) → 200 + jwt_token. The key committed in `application-preprod.properties` (`onsurity_6K8ZbGHQDGqihQTH25OiNOIa`, reintroduced by commit 3ffa5ce2 / WE-911, 2026-03-02) returns **403 Invalid API key** on bridge-latest — preprod config carries a dead key. Responses are gzipped — use `curl --compressed`.
- Aakarsh's own test identity on bridge-latest: +917870769501 = Practo user_id 47, partner_id 3.

**Error-code propagation in consultation-service (`ApiError.java`, prefix OS_OFF_ERC):**
- `OS_OFF_ERC_4023` — "We are facing issue with practo partner API" (internal; per failed Practo call).
- `OS_OFF_ERC_4022` — "The service provider is facing an issue. Please try again later." (final user-facing booking failure after vendor assignment fails).
- `OS_OFF_ERC_4011` — "Unable to process request" (generic; e.g. the duplicate-beneficiaryId toMap crash in count flow).

**Known Practo-side failure (seen 2026-06-26, still present 2026-07-08, QA):** `POST /api/v1/user` for a NEW phone number returns HTTP 400 `{"error":"Failed to create account: API Error: Cannot retrieve key for service 'bridge'"}`. Existing users return 200/201 with a `jwt_token` — but half-created accounts (e.g. +919999999999 = user_id 91, all fields null) get `{"error":"Initializing consult transaction failed"}` on every create-transaction. With a properly-registered user (Ananya +919108117858, Practo user_id 3) create-transaction returns 201 fine (verified 2026-07-08, txn 426711929). QA sandbox never auto-allocates a doctor, so transactions stay PENDING forever. Specialities routed only to PD5 (e.g. Dermatology, specialityId 16) have no fallback vendor, so the whole booking returns 4022. See [[project_dc_consultation_count_logic]].

**JWT auth flow (verified 2026-07-08 via curl):**
- Get JWT: `POST {base}/api/v1/user` with `x-api-key` header + body `{"phone_number":"+91..."}` → response `jwt_token` (7-day expiry; service caches it in Redis 6 days, key `PRACTO_JWT_KEY_PREFIX + orderId`, `PractoJwtTokenUtil`). `GET /api/v1/user?phone_number=%2B91...` with x-api-key also returns the JWT.
- All other endpoints (transactions, files) use `Authorization: Bearer <jwt>` — NO x-api-key. Bare token (no Bearer) → 401.
- Transaction body per `PractoServiceV2`: gender is `"M"`/`"F"` (mapGender), speciality_id integer, includes plan_id.
- File upload: `POST {base}/api/v1/consult/transactions/{partner_transaction_id}/files`, multipart `file=` field, Bearer JWT; jpeg/jpg/png/pdf, ≤5MB, ≤10 files/txn. Upload only allowed on ACTIVE consultations — a PENDING transaction returns 400 `"Transaction is not active"`; unknown id → 404. All QA Practo txns are stuck PENDING (never activated), so a 200 upload needs an activated consult.
- Real partner_transaction_ids live in QA MySQL `qa_backend_consultation_services.orders.transaction_id` (format `txn-COSHOW-<order>-<epoch>-<hash>`), partner_id=5 = Practo/PD5. Owner phone via `user` table (`member_phone_number`, table is singular `user`). Test member: Ananya +919108117858 (user 66f2478e934efa001da3ac4b, Practo user_id 3). DB: `otpl-db-mysql.otpl.internal:3306`, creds in application-qa.properties.
- Config value `provider-practo-plan-id=87e6002d-...` is a PLAN id, not a transaction id.
- New docs portal `practo-partner-portal-main-5debb6d.zuplo.site` (gateway `.zuplo.app`): docs are accurate for paths, but the gateway itself is broken (500 `invalid policy 'jwt-inbound'` on every route) and its `/partner/auth` rejects all our bridge keys — use bridge-hello directly instead.
