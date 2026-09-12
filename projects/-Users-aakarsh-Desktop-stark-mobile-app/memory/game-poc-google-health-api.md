---
name: game-poc-google-health-api
description: "GamePOC/OnDaily Dose Google Health API integration — verified live setup, real v4 schemas, and gotchas (as of 25 Jul 2026)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 3e5489bf-3b6c-4649-ad37-ac26ba7b23d6
  modified: 2026-07-24T07:47:07.143Z
---

GamePOC (OnDaily Dose steps + Health Score) Google Health API Tier-2 integration was
proven END-TO-END with live data on 25 Jul 2026: OAuth consent → token
exchange → refresh flow → steps dailyRollUp returned real day-by-day counts.

**Verified setup:**
- GCP project `applied-abbey-502313-v3` (owned by office account), Health API enabled,
  OAuth consent screen named "gamePOC", publishing status switched BACK TO TESTING
  (production+unverified blocks all consents for Restricted scopes).
- Test member: personal Gmail `aakarshsr.pat@gmail.com` (added as Test user; has
  Fitbit/Google Health profile on the phone). Office account can consent (project
  owner) but has NO Health profile → `ACCOUNT_NOT_LINKED`.
- OAuth client redirect URI: `http://localhost:8085/oauth/callback`. Tokens at
  `~/.config/onsurity-gh-poc/tokens.json` (chmod 600). Testing-mode refresh tokens
  EXPIRE AFTER 7 DAYS — weekly re-consent needed until app verification.

**Real v4 API schema (from live discovery doc — the inventory doc's §3 shapes are wrong):**
- `POST /v4/users/me/dataTypes/steps/dataPoints:dailyRollUp` body:
  `{ "range": { "start": {"date": {"year","month","day"}}, "end": {...} }, "windowSizeDays": 1 }`
  (CivilTimeInterval, closed-open, NO timezone/ISO timestamps). Response:
  `rollupDataPoints[]` with `steps.countSum` (int64-as-string) + civilStart/EndTime.
  Max range 90d (steps), 14d (heart-rate types). NOT `startTime/endTime` +
  `dataPoints[].value.intVal` as the doc showed.
- Discovery doc: `https://health.googleapis.com/$discovery/rest?version=v4`.
- `external-api-call-inventory.md` §3 in ~/Desktop/onsurity-games-frontend/docs
  still needs updating with these real shapes.

**Gotchas hit:**
- Google error `ACCOUNT_NOT_LINKED` (redirect to fitbit.google.com/auth/signup) =
  consented account has no Google Health profile — first-class connect-flow state.
- Office network AND office-signed-in Chrome both block consumer Google sign-in
  ("not allowed to sign in within this network") — Chrome profile policy follows any
  network; use Safari/other browser + personal network for test consents.
- Phone-based consent: Google only allows `localhost` http redirects; complete it by
  re-pointing the callback URL at the laptop IP (or paste the URL and curl it).

**Tooling (session scratchpad, recreate if gone):** `gh_connect_app.py` — persistent
portal on :8085 (/, /connect, /oauth/callback, /steps) and `google_health_smoke.py`
CLI. Client ID `769041241715-3mj2...`; secret was pasted in chat → ROTATE before
anything real.

Related: [[game-poc-mobile-module]]
