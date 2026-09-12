---
name: verify-before-asserting
description: STRICT feedback (Jul 9 2026) — never present hypotheses as RCA/conclusions; never fabricate payloads as evidence; never blame teams without primary proof
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 0a528963-f2ad-4dd0-b86b-214cea6c94f9
---

During the [[orderdetails-aggregator-failure]] investigation (Jul 8, 2026), Aakarsh called out serious carelessness: I declared at least three wrong "RCAs" with full confidence — (1) a "recent regression" from a commit that was actually from Sep 2023 (never checked the date), (2) backend deploy/routing theories, (3) a frontend format-string change that never happened, complete with a fabricated dayjs diff and invented "before" request payloads presented as recovered evidence — and I directed blame at the FE team. The real request bodies were in ELK's `http.requestBody` field all along; Aakarsh found them and disproved me. The true RCA (Hibernate ddl-auto ALTER of `onsurity_slot` timestamp→varchar on the prod DB) was only reached because he kept rejecting premature closure.

**Why:** confident-sounding wrong conclusions waste teammates' time, damage trust, and can put blame on innocent people. He explicitly said: "verify facts before presenting... if you are not sure of anything you always mention instead of hallucinating... don't blame anyone like this. This is strict."

**How to apply:** (1) tag every claim VERIFIED-with-cited-evidence or HYPOTHESIS-with-kill-test; (2) reserve the words RCA/proven/confirmed for primary evidence (audit logs, DB output, captured payloads, commit diffs); (3) label all reconstructions RECONSTRUCTED in the headline, and exhaust logged reality first; (4) check commit dates/deploy history before claiming recency; (5) on contradiction, state "my earlier claim was wrong" explicitly; (6) "I'm not sure — here's what's missing" is always the right answer when evidence is incomplete. Rules are codified in ~/CLAUDE.md as "PRIORITY #1 — NO HALLUCINATION, VERIFIED FACTS ONLY" (top of file, overrides everything else) plus the detailed "Investigation & RCA Discipline" section.
