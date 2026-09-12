---
name: sync
description: Use when the user wants to sync ~/.claude with its private GitHub repo (claude-sync) — push local session/skill/history changes, pull changes made on another machine, or recover when git in ~/.claude has diverged or a push was rejected.
---

# Sync ~/.claude with GitHub (claude-sync)

## Overview

`~/.claude` is a git repo pushed to the private repo `AakarshSrivastawa18/claude-sync`.
It whitelist-tracks sessions (`projects/`), `history.jsonl`, `skills/`, `commands/`,
`decisions.md`, `flow.md`, and `global-CLAUDE.md` (snapshot of `~/CLAUDE.md`).
`settings.json` / `settings.local.json` / `.mcp.json` are deliberately untracked
(credentials). Full setup docs: `~/.claude/README.md`.

## Steps

1. `cd ~/.claude && BEFORE=$(git rev-parse HEAD)`
2. Run `./sync.sh "<short message if the user gave one>"`. It does, in order:
   `git pull --rebase origin main` → snapshot `~/CLAUDE.md` into `global-CLAUDE.md`
   (only if local is newer) → `git add -A` → commit if anything changed → `git push`.
3. Report the outcome from `git log --oneline "$BEFORE"..HEAD`:
   which commits came in from the other machine and what was pushed.
   If the range is empty and sync.sh printed "nothing to sync", say "already in sync".
4. If the pull changed `global-CLAUDE.md` and it now differs from `~/CLAUDE.md`,
   ask the user before doing anything: usually `cp ~/.claude/global-CLAUDE.md ~/CLAUDE.md`,
   but they may want to keep the local version.

## Conflicts (rebase stops)

- Conflict in `projects/*.jsonl` = the same session was resumed on both machines
  between syncs. Do NOT hand-merge a transcript. Run `git rebase --abort` and ask
  the user which side wins; offer to save the losing side as `<uuid>.fork.jsonl`.
- Any other conflict: resolve if trivial, otherwise abort and ask the user.

## Quick reference

| Task | Command |
|---|---|
| Sync now | `~/.claude/sync.sh` |
| See pending local changes | `cd ~/.claude && git status --short` |
| Push rejected (non-fast-forward) | just run `sync.sh` again — it pulls first |
| New machine setup | follow `~/.claude/README.md` |

## Common mistakes

- Resuming the same session ID on both machines between syncs → transcript forks.
- Expecting settings/credentials to sync — they never do; copy the 3 files manually.
- Hand-editing `global-CLAUDE.md` in the repo — edit `~/CLAUDE.md` instead; sync.sh snapshots it.
