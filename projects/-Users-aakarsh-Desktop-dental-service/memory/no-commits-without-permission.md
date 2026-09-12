---
name: no-commits-without-permission
description: Aakarsh requires explicit permission before any git commit — leave changes uncommitted for review
metadata: 
  node_type: memory
  type: feedback
  originSessionId: e0462e76-7aac-490e-8651-4f54467f84a1
  modified: 2026-08-05T09:16:10.054Z
---

Do not run `git commit` (in any repo) unless Aakarsh has explicitly permitted it in the current conversation.

**Why:** On 2026-08-05 (dental-service slot API work), Claude committed spec/plan docs as part of the superpowers brainstorming/writing-plans flow; Aakarsh said "do not commit anything if I have not given any permission."

**How to apply:** Implement and run tests, but leave all changes staged/unstaged for review. Even when a skill's checklist says "Commit", skip that step and tell Aakarsh what is ready to commit. Ask before committing, or wait for an explicit "commit it".
