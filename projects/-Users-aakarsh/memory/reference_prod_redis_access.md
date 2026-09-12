---
name: Prod Redis (kendra-prod-2) access via SSM port-forward
description: How to reach prod ElastiCache Redis from Aakarsh's laptop — SSM port-forward through the Haproxy-Redis-Kendra-prod-2 EC2 instance; SendCommand is denied, StartSession works
type: reference
originSessionId: b15ecc1d-8951-43c3-ba5a-d5497adcd1f5
---
# Prod Redis access (kendra-prod-2)

- Prod ElastiCache: `kendra-prod-2.9qpq6a.ng.0001.aps1.cache.amazonaws.com:6379` (ap-south-1, account 106102357433). Not reachable from laptop directly; no VPN route.
- IAM user `aakarsh_srivastawa`: `ssm:SendCommand` **denied**, `ssm:StartSession` **allowed** (`ssm:TerminateSession` denied — CLI cleanup errors are harmless).
- Jump instance: `i-066fac9cc69189640` (**Haproxy-Redis-Kendra-prod-2**, same works for dev via `HAproxy-kendra-dev-2` = `i-0174bc4dcd0bd0369`).
- session-manager-plugin installed at `~/.local/bin/session-manager-plugin` (user-dir install, no sudo).

```bash
export PATH="$HOME/.local/bin:$PATH"
aws ssm start-session --region ap-south-1 --target i-066fac9cc69189640 \
  --document-name AWS-StartPortForwardingSessionToRemoteHost \
  --parameters '{"host":["kendra-prod-2.9qpq6a.ng.0001.aps1.cache.amazonaws.com"],"portNumber":["6379"],"localPortNumber":["16379"]}'
# then: redis-cli -p 16379 ...
```

- **Shared instance** (~386k keys, many services) — never pattern-DEL blindly; SCAN to a key list first, review, then DEL the list.
- `redis-cli --scan` default COUNT=10 is unusably slow over the tunnel — always add `--count 10000`.
- Offer-service key prefixes: `offer:list:`, `offer_detail:id`, `home_offers:v`, `centres:`, `centre_pricing:`, `tenure_specific_pricing:` (last three have no TTL; rebuild lazily). Cleared centres/pricing keys on 2026-07-27 (32 keys, offers 44/47/50/51/52).
- Offer-service also has `DELETE /api/v1/cache/refresh?offerId=&version=` but it only covers offer_detail/home_offers/offer:list p0s10.
- **dc-consultation-service keys are JDK-serialized** (RedisTemplate default keySerializer): real key bytes = `\xac\xed\x00\x05t` + 2-byte big-endian length + name. Plain-name `EXISTS`/`GET` returns 0/nil — keys look "missing" but exist. macOS BSD grep also silently drops these binary lines from `--scan` output (UTF-8 locale) — use `LC_ALL=C grep` or Python raw-RESP over the tunnel. Vendor weightage counters: `vendor:totalAssignments`, `vendor:assignmentCounts` (hash, fields plain string, values Jackson ints), plus `vendor:video:*` variants. Reset to 0 on 2026-07-28 (audio was PD5=12581/PD1=1704/PD6=188, total 14473).
