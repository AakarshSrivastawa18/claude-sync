---
name: check-existing-before-coding
description: "When Aakarsh asks for a field/capability, first check and SAY whether it already exists — don't jump to code"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: e0462e76-7aac-490e-8651-4f54467f84a1
  modified: 2026-08-05T12:35:29.539Z
---

When Aakarsh asks to "add" or "pass" a field/capability in an API, first verify whether it already
exists under another name and lead the reply with that finding. Only write code after he confirms
the existing form isn't sufficient.

**Why:** On 2026-08-05 he asked to include the clinic ID in `GET /api/v1/providers`; it already
existed as `vendorProviderId` (which IS the MDP clinic id per the slot design). I noted that in
passing but immediately coded an alias `clinicId` field anyway. He reverted it and said "you should
have told it already exists. Why were you doing coding?"

**How to apply:** Answer capability questions with the current state first ("it's already there as
X"). Treat a request phrased as a change as potentially satisfied by existing behavior. Contract
changes (new response fields, renames) need his explicit yes. Related: [[no-commits-without-permission]].
