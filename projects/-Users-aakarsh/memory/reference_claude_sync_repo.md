---
name: claude-sync-repo
description: ~/.claude is a git repo synced to private GitHub AakarshSrivastawa18/claude-sync; use the /sync skill to pull+push; settings files with credentials are deliberately untracked
metadata: 
  node_type: memory
  type: reference
  originSessionId: 4cfb6683-f755-48c7-bbbf-2d7d89afeebf
  modified: 2026-09-12T12:29:22.445Z
---

`~/.claude` is a git repo (created 2026-09-12) pushed to **private** repo
`https://github.com/AakarshSrivastawa18/claude-sync`, used to sync Claude Code state
between Aakarsh's machines.

- **Sync**: run the `/sync` skill (wraps `~/.claude/sync.sh`: pull --rebase → snapshot
  `~/CLAUDE.md` → commit → push). Setup docs for a new machine: `~/.claude/README.md`.
- **Tracked** (whitelist in `.gitignore`): `projects/` (all session transcripts +
  auto-memory), `history.jsonl`, `skills/`, `commands/`, `decisions.md`, `flow.md`,
  `global-CLAUDE.md`.
- **Deliberately untracked**: `settings.json`, `settings.local.json`, `.mcp.json`
  (contain ELK/Portainer credentials — copied manually per machine), `mcp-servers/`
  venvs, plugins, `~/.claude.json`, all ephemeral state.
- **Gotchas**: never resume the same session ID on two machines between syncs
  (transcript forks); never hand-merge conflicted `*.jsonl`; `cleanupPeriodDays: 3650`
  is set in settings.json so the 30-day auto-cleanup doesn't prune synced sessions —
  keep it set on every machine.
- **Verified fact** (live A/B test 2026-09-12): a session is fully portable as the single
  file `projects/<resolved-cwd-slug>/<uuid>.jsonl` — resume needs no index/registry.
