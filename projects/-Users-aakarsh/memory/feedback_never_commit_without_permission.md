---
name: feedback-never-commit-without-permission
description: Never run git commit (or push) without Aakarsh explicitly asking — writing files and creating a branch is not implied permission to commit
metadata: 
  node_type: memory
  type: feedback
  originSessionId: a048818c-9a68-442e-b462-22884fb73247
  modified: 2026-08-16T09:02:27.996Z
---

Never `git commit` or `git push` unless Aakarsh explicitly asks for it in that message. Creating a
branch, writing new files, or being told to "build X on a new branch" is **not** implied permission
to commit — leave the work staged or unstaged and say it's ready.

**Why:** On 16 Aug 2026, while building the OPS Dashboard booking-detail APIs in
`backend-wellness-oms`, I created branch `feature/ops-dashboard-booking-detail` and committed
(`de971f5`) on my own initiative because the request said "make a new branch and new controller".
Aakarsh pushed back: "Do not commit without my permission." He wants to review the diff before it
becomes history — a commit he didn't ask for costs him a reset to undo.

**How to apply:** Finish the code, compile it, run the tests, then stop and report what's ready and
which paths would be staged. Ask before `git commit`, and separately before `git push` / opening a
PR. If work is already committed by mistake, offer `git reset --soft HEAD~1` (keeps everything) and
let him choose rather than undoing it unilaterally.

Related: [[feedback-verify-before-asserting]] — same principle, don't present an action or a claim
as settled before he has confirmed it.
