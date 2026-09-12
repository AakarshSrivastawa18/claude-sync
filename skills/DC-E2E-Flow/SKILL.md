---
name: DC-E2E-Flow
description: Run the full doctor-consultation order flow against the local consultation-service (talks to QA backends). Use when the user wants to test the create-cart → order → payment → partner-book → cancel happy path end-to-end, or to reproduce a specific bug along that chain.
argument-hint: "[order|cancel|status] [orderId?]"
allowed-tools: Bash(curl *), Bash(mysql *), Bash(python3 *)
---

# Doctor Consultation E2E Flow

Runs the full happy-path against the **local** consultation-service. The local service is wired to QA OMS, QA cart-service, QA Redis, QA Elasticsearch, and the QA databases via VPN — so any data created here lands in QA databases.

## Endpoints
- **Consultation-service (local):** `http://localhost:8080`
- **OMS (local on 8081, falls through to QA for some flows):** `http://localhost:8081`
- **Cart-service (QA):** `https://cart.qa.onsurity.org` *(called internally by consultation)*

## Test fixtures
| Var | Value |
|---|---|
| `JWT` | `eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJPbmxpbmUgSldUIEJ1aWxkZXIiLCJpYXQiOjE3NzkzNDAyNjQsImV4cCI6MTgxMDg3NjI2NCwiYXVkIjoid3d3LmV4YW1wbGUuY29tIiwic3ViIjoianJvY2tldEBleGFtcGxlLmNvbSIsImlkIjoiNjY4N2UyODY3NGVjYmIwMDFkNTFhOTQ3In0.yxoRD84D_Z09uO5SpDgNfZGNAPRaP8oQkD3hWP9oDYs` (id=6687e28674ecbb001d51a947) |
| `USER_ID` | `6687e28674ecbb001d51a947` |
| `MEMBER_ID` (Self) | `b4537825-d9e9-4cf7-b3d3-024ce3e26c1c` |
| `MEMBER_ID` (Daughter — seeta) | `011a3f56-003c-46d6-8010-d9e29c4b7ab3` |
| `SKU_ID` | `69e6220ff1c7e77d8b87d6d1` |
| `PROVIDER_ID` | `69e61763f1c7e77d8b87d6a6` |
| `SPECIALITY_ID` | `69e22ce2f1c7e77d8b87d4a9` |
| `PARTNER_ID` | `69e616f9f1c7e77d8b87d69d` (Apollo) |

## Architecture — Confirm is automatic

After payment confirm, OMS automatically calls the consultation service's `/api/v1/order/confirm` via `triggerDownstreamServiceEvent()`. The client does NOT need to call confirm separately.

```
Client → /order/create → Consultation Service → OMS (creates order, returns payment link)
Client → Payment Gateway (user pays)
OMS   ← Payment webhook → /payment/confirm (marks order PAID)
OMS   → POST /api/v1/order/confirm → Consultation Service → Partner API (Apollo/Zoho/LetsDoc)
                                                           → OMS (updates child status to SUCCESS/ORDER_BOOKED)
```

OMS routes the downstream call by product type:
| Product | OMS Config Key | QA URL |
|---|---|---|
| DOCTOR | `dc-service-base-url-v2` + `dc-booking-api` | `https://dc.qa.onsurity.org/api/v1/order/confirm` |
| HEALTH_CHECK | `labtest-service-base-url` + `labtest-booking-api` | `https://diagnostics.qa.onsurity.org/diagnostics/api/v1/order/process-placement` |
| OFFERS | `offer-service-base-url` + `offer-booking-api` | `https://offers.qa.onsurity.org/api/offers/v1/order/place-booking` |

**Local testing note:** OMS's `dc-service-base-url-v2` points to `https://dc.qa.onsurity.org` (QA), not `http://localhost:8080`. So after payment confirm, OMS calls the QA consultation service, not the local one. To test the confirm flow locally, temporarily override `dc-service-base-url-v2=http://localhost:8080` in OMS config.

## Prerequisites (one-time)

1. **Local consultation-service running on port 8080** with VPN active so it can reach `otpl-db-mysql.otpl.internal`, `cart.qa.onsurity.org`, etc.
2. **Local OMS running on port 8081**.
3. **`@JsonIgnore` removed from `CreateOrderRequest.userId`** — without this, OMS rejects with `user_id is required` and `RestClientUtil` swallows the response.
4. **`/api/v1/order/confirm` is a public path** — OMS calls it server-to-server without a JWT. The endpoint reads `userId` from the request body (not `@AuthUserId`).
5. **MySQL credentials**: `read_write_only_user` / `lZdHyuNcb` on `otpl-db-mysql.otpl.internal:3306`.

## Step 1 — Get available slots

```bash
curl -sS -X POST 'http://localhost:8080/api/v1/slots' \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $JWT" \
  -d "{\"skuId\":\"$SKU_ID\",\"providerId\":\"$PROVIDER_ID\",\"serviceMode\":\"IN_CLINIC\",\"date\":\"2026-05-22\"}"
```

Pick any slot from `data.morning|afternoon|evening` that has `available:true`. Capture `slotId`, `slotStartTime`, `slotEndTime`.

## Step 2 — Add to cart

```bash
curl -sS -X POST 'http://localhost:8080/api/v1/cart/add-to-cart' \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $JWT" \
  -d "{
    \"mode\":\"IN_CLINIC\",
    \"skuId\":\"$SKU_ID\",
    \"doctorId\":\"$SKU_ID\",
    \"specialityId\":\"$SPECIALITY_ID\",
    \"providerId\":\"$PROVIDER_ID\",
    \"actualPrice\":1600.00,
    \"discountedPrice\":1350.00,
    \"slotDetails\":{\"slotId\":\"<SLOT_ID>\",\"startTime\":\"<SLOT_START>\",\"endTime\":\"<SLOT_END>\"},
    \"members\":[{\"memberId\":\"$MEMBER_ID\",\"relation\":\"SELF\"}]
  }"
```

⚠️ **Do NOT include `address`** — QA cart-service rejects partial addresses (requires state/lat/lng/type/id/country). Omitting address skips that validation.

⚠️ **Cart-service returns user's existing ACTIVE cart** (often `cartId=214` for this test user). Add-to-cart is essentially a no-op if the user already has this `skuId + memberId` combination → returns "Item already in cart". Use the daughter `MEMBER_ID` if Self is already present.

## Step 3 — Create order

```bash
# IMPORTANT: use a UNIQUE cartId (large random integer) to bypass the
# Redis idempotency cache keyed by "order:create:{userId}:{cartId}".
UNIQUE_CART=$((RANDOM + 900000))

curl -sS -X POST 'http://localhost:8080/api/v1/order/create' \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $JWT" \
  -d "{
    \"cartId\":$UNIQUE_CART,
    \"userId\":\"$USER_ID\",
    \"partnerId\":\"$PARTNER_ID\",
    \"productId\":\"DOCTOR\",
    \"providerType\":\"CLINIC\",
    \"integrationType\":\"API\",
    \"mode\":\"IN_CLINIC\",
    \"consultType\":\"DOCTOR\",
    \"phoneNumber\":\"9988770147\",\"countryCode\":\"91\",\"email\":\"test@onsurity.com\",
    \"billingAddressId\":\"ADDR-DUMMY-001\",
    \"items\":[{
      \"cartItemId\":1,\"skuId\":\"$SKU_ID\",\"providerId\":\"$PROVIDER_ID\",
      \"memberId\":\"$MEMBER_ID\",\"memberAge\":26,\"memberGender\":\"MALE\",
      \"qty\":1,\"relation\":\"SELF\",\"actualPrice\":1600.00,\"discountPrice\":1350.00
    }],
    \"address\":{\"line1\":\"100 Feet Road\",\"city\":\"Bangalore\",\"pincode\":\"560038\"},
    \"metaData\":{
      \"specialityId\":\"$SPECIALITY_ID\",
      \"slotDetails\":{\"slotId\":\"<SLOT_ID>\",\"startTime\":\"<SLOT_START>\",\"endTime\":\"<SLOT_END>\"},
      \"contactDetails\":{\"userName\":\"Aakarsh\",\"phoneNumber\":\"9988770147\"}
    },
    \"totals\":{\"gross\":1600.00,\"discount\":250.00,\"walletSavings\":0.00,\"payable\":1350.00,\"gst\":0,\"handlingCharges\":0}
  }"
```

Capture `data.orderId` (e.g. `MOSHOW-1064637`) and the `OS-PAY-…` suffix from `data.paymentsTxnLink`.

## Step 4 — Payment confirm (OMS) + automatic partner booking

```bash
curl -sS -X POST 'http://localhost:8081/order/api/v2/payment/confirm' \
  -H 'Content-Type: application/json' \
  -d "{
  \"orderId\":\"<MOSHOW_ID>\",
  \"paymentsTxnId\":\"<OS_PAY_ID>\",
  \"paymentStatus\":\"SUCCESS\"
}"
```

After this call succeeds, OMS automatically:
1. Updates order payment status to SUCCESS
2. Calls consultation service `/api/v1/order/confirm` (server-to-server, no JWT, userId in body)
3. Consultation service books with the partner (Apollo/Zoho/LetsDoc)
4. Consultation service updates OMS child order status to SUCCESS/ORDER_BOOKED

**No manual confirm call is needed.**

## Step 5 — Verify booking confirmed (DB check)

Wait a few seconds for the async downstream call, then verify:

```bash
# Consultation booking record — should show provider_booking_id and slot_state=CONFIRMED
mysql -h otpl-db-mysql.otpl.internal -u read_write_only_user -plZdHyuNcb -e \
  "SELECT order_id, provider_booking_id, slot_state, integration_type, service_mode, updated_at
   FROM qa_backend_consultation_services.booking
   WHERE order_id='<MOSHOW_ID>';"

# OMS order + child status — should show status=SUCCESS, partner_status=ORDER_BOOKED
mysql -h otpl-db-mysql.otpl.internal -u read_write_only_user -plZdHyuNcb -e \
  "SELECT o.master_order_id, o.payment_status, c.child_order_id, c.status, c.partner_status, c.partner_booking_id
   FROM qa_backend_wellness_orders_services.orders o
   JOIN qa_backend_wellness_orders_services.child_orders c ON c.master_order_id=o.id
   WHERE o.master_order_id='<MOSHOW_ID>';"
```

If `slot_state` is still null or `provider_booking_id` is empty, the OMS downstream call to the consultation service failed. Check:
- OMS logs for `triggerDownstreamServiceEvent` errors
- Whether `dc-service-base-url-v2` points to the correct consultation service URL
- Whether the consultation service's `/api/v1/order/confirm` is in `auth.public-paths` and the controller does NOT use `@AuthUserId`

## Step 6 — Cancel

```bash
# Without mode
curl -sS -X POST 'http://localhost:8080/api/v1/order/cancel' \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $JWT" \
  -d "{\"orderId\":\"<MOSHOW_ID>\",\"userId\":\"$USER_ID\"}"

# With mode
curl -sS -X POST 'http://localhost:8080/api/v1/order/cancel' \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $JWT" \
  -d "{\"orderId\":\"<MOSHOW_ID>\",\"userId\":\"$USER_ID\",\"mode\":\"IN_CLINIC\"}"
```

## Known issues / pitfalls

1. **`@JsonIgnore` on `CreateOrderRequest.userId`** — must be removed; otherwise OMS rejects "user_id is required" and `RestClientUtil` swallows the response, producing the misleading "Order creation is temporarily unavailable" message.
2. **Idempotency cache** — `order:create:{userId}:{cartId}` in Redis caches the orderId for 24h. Use a unique random `cartId` in step 3 to force a fresh OMS call.
3. **Cart 214 stickiness** — QA cart-service returns the user's existing ACTIVE cart for `add-to-cart`. New items get dedup'd by `skuId + memberId`. Swap the memberId to "daughter" to get past dedup.
4. **`INITIATED` order status not handled by `CancellationPolicy`** — after payment-confirm but before partner booking completes, OMS sets `status=INITIATED`. `CancellationConstants.OMS_ORDER_LINE_STATUSES_AWAITING_CONFIRMATION` only includes `PENDING` and `CREATED`, so cancel returns `ONS-DC-CAN-003 — Cannot cancel booking, status=INITIATED`. **Fix candidate:** add `"INITIATED"` to that set.
5. **`/order/confirm` must be a public path** — OMS calls `/api/v1/order/confirm` server-to-server without a JWT. The endpoint must be in `auth.public-paths` and the controller must NOT use `@AuthUserId`. The userId comes from the request body (`ConfirmBookingRequest.userId` with `@NotBlank`, no `@JsonIgnore`). **Root cause of the old 401 bug:** the endpoint was public (filter skipped auth) but controller still had `@AuthUserId` (required auth claims) — contradiction caused every OMS call to fail silently.
6. **30-minute self-service cancel window** — `CancellationPolicy.insideSelfServiceWindow` rejects cancel attempts >30 min after `updatedAt`. For testing, cancel within 30 minutes of confirm.
7. **OMS downstream URL points to QA** — `dc-service-base-url-v2=https://dc.qa.onsurity.org`. When testing locally, OMS calls the QA consultation service, not localhost. Override to `http://localhost:8080` in OMS config to test the confirm flow end-to-end locally.

## Default behavior when invoked

When this skill is invoked without arguments, run steps 1–6 sequentially, capturing each response and chaining the captured values into the next step. After step 4 (payment confirm), wait 5 seconds then run step 5 (DB verification) to confirm OMS triggered the partner booking automatically. Print a final summary table with: `slotId`, `cartId`, `orderId`, `paymentsTxnId`, `booking slot_state`, `provider_booking_id`, `OMS child status`, and final cancel result.

When invoked with `cancel <orderId>`, skip to step 6 using the provided `orderId`.

When invoked with `status <orderId>`, run only the step 5 verification queries.
