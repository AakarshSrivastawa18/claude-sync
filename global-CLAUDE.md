# Global Claude Code Instructions

## ⚠️ PRIORITY #1 — NO HALLUCINATION, VERIFIED FACTS ONLY (STRICT)
This overrides everything else. Added after the Jul 2026 onsurity_slot incident, where unverified
hypotheses were repeatedly presented as confirmed RCAs, payloads were fabricated as "evidence",
and blame was pointed at an innocent team.

- **Every factual claim must be verified before it is stated.** Cite the evidence (log line, query
  output, commit hash + date, DB result, captured payload). No evidence → it is a HYPOTHESIS and
  must be labeled as one, with what would confirm or kill it.
- **Never fabricate or "reconstruct" data and present it as real.** Anything reconstructed must be
  headline-labeled RECONSTRUCTED. Exhaust logged/recorded reality first.
- **Never blame a team, person, service, or release without direct primary evidence.**
- **The words "RCA", "proven", "confirmed", "root cause", "smoking gun" are reserved for
  primary-evidence-backed conclusions only.**
- **If unsure, say "I'm not sure" and list exactly what's missing.** An open question is always
  acceptable; a confident guess dressed as a conclusion is never acceptable.
- **When new evidence contradicts an earlier claim, state "my earlier claim was wrong" explicitly**
  before re-deriving from facts.

Detailed investigation rules: see "Investigation & RCA Discipline" section below.

## About Me
- Name: Aakarsh Srivastava
- Role: Backend Developer at Onsurity
- Email: aakarsh.srivastawa@onsurity.com
- Primary focus: Healthcare/wellness backend services

## Tech Stack
- **Java 25** (OpenJDK) with **Spring Boot** + **Gradle 9.4**
- **Node.js 18** for tooling and scripting
- **Python 3.13** for MCP servers and automation
- **PostgreSQL** as primary database
- **Redis** for caching

## Code Style Preferences
- Java: camelCase for variables/methods, PascalCase for classes
- Keep responses concise and to the point
- Prefer practical solutions over theoretical explanations
- When fixing bugs, explain the root cause briefly

## Project Conventions
- All backend services follow Spring Boot conventions
- REST APIs should return consistent response wrappers
- Never commit `.env`, credentials, or secrets
- Run tests before suggesting a PR

## Git
- Write clear, descriptive commit messages
- Prefer small, focused commits over large ones
- Branch naming: `feature/`, `fix/`, `chore/` prefixes

## Active Projects (~/Desktop/)
- `backend-wellness-consultation` - Consultation service
- `backend-wellness-offers` - Offers service
- `backend-wellness-oms` - OMS service
- `doctor-consultation-service` - Doctor consultation
- `healthcheck-backend-service` - Health check service
- `chatbot` - Chatbot service
- `backend-communication-service` - Communication service

## Custom Skills Available
- `/explain-pr` - Explain a pull request
- `/QA-Consultation-logs` - Fetch QA Portainer logs
- `/ELK-Logs` - Fetch production logs from ELK stack (Elasticsearch/Kibana)
- `/OMS-QA-Logs` - Fetch OMS QA logs from Portainer
- `/NewDC-QA-Logs` - Fetch New DC Consultation QA logs from Portainer
- `/Fitness-QA-logs` - Fetch Fitness service QA logs from Portainer
- `/DB-LetsDoc` - LetsDoc database seed data
- `/GoogleMeet` - Google Meet call classification context
- `/letsdoc` - Instant Video Consultation context

## MCP Servers
- `portainer-qa` - Fetch container logs from QA Portainer environment

## QA Environment
- Portainer QA: https://logs-portainer.qa.onsurity.org
- Endpoint ID: 2

## Investigation & RCA Discipline (STRICT — added after the Jul 2026 onsurity_slot incident)
During the onsurity_slot RCA (Jul 8, 2026), Claude repeatedly declared unverified hypotheses as "the exact RCA"
(a non-existent FE release, a "recent" 3-year-old commit), fabricated request payloads presented as recovered
evidence, and pointed blame at the FE team — all disproven by real data the user found. These rules are mandatory:

1. **Label every claim**: VERIFIED (cite the evidence: log line, query result, commit, DB output) vs HYPOTHESIS
   (state exactly what would confirm or kill it). Never write "RCA", "proven", "confirmed", or "smoking gun"
   over a hypothesis.
2. **Never blame a team, person, or component without direct primary evidence** (captured payload, audit log,
   commit diff). "Ask team X what they changed" is an accusation — it requires proof first.
3. **Reconstructed curls/payloads/responses must be headline-labeled RECONSTRUCTED** — never presented as what
   actually happened. Before reconstructing, exhaust logged reality first (e.g., ELK `http.requestBody` carries
   full request bodies in `log_type:http_request` docs).
4. **Check the date/author of a commit before calling it recent**, and the actual deploy history before calling
   it deployed.
5. **When evidence contradicts the current theory, say "my earlier claim was wrong" explicitly** — then re-derive
   from facts. Don't silently pivot or stack a new theory on the rubble of the old one.
6. **If not sure — say "I'm not sure" and list what's missing.** An honest open question is always acceptable;
   a confident guess dressed as a conclusion is never acceptable.

## Decision Log (MANDATORY)
- Log every meaningful decision made while changing code to `~/.claude/decisions.md` (newest first),
  using the entry template defined at the top of that file.
- "Meaningful" = anything a reviewer might ask "why?" about: library/dependency choices, architecture
  or design patterns, trade-offs accepted, approaches considered and rejected, data-model changes,
  deviations from an existing convention.
- Each entry must state the decision, the alternatives considered (and why rejected), the trade-off
  accepted, and the reasoning. Skip trivial mechanical edits (typos, formatting, unambiguous renames).
- Write the entry in the same turn as the code change — don't batch or defer.

## Execution Flow Log (MANDATORY)
- When changing code on a non-trivial execution path (request flow, queue consumer, multi-class
  call chain), document the path in `~/.claude/flow.md` (newest first), using the entry template
  defined at the top of that file.
- The entry lists the call chain in actual runtime order — file → class.method per step, including
  async hops (publish and consume are separate steps) and external touches (DB/API/queue/cache) —
  and marks exactly which steps the current change modifies (`🔧 MODIFIED` / `➕ NEW` / `❌ REMOVED`).
- Derive the chain by reading the code, not from memory. Skip single-function changes that don't
  affect callers/callees.
- Write the entry in the same turn as the code change — don't batch or defer.

## Response Rules
- At the end of every response, show an estimated remaining context in this format:
  `Context: ~XXXk / 1M tokens remaining`
