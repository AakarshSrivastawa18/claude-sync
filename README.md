# claude-sync

Private sync of `~/.claude` (Claude Code sessions, skills, history, logs) between my machines.
Tracking is **whitelist-based** — see `.gitignore` for exactly what is and isn't synced.

## For Claude Code sessions reading this

This directory is a git repo synced to the private GitHub repo
`AakarshSrivastawa18/claude-sync`. The **`/sync` skill** (`skills/sync/SKILL.md`) is the
one entry point: it pulls changes from the other machine and pushes local ones via
`sync.sh`. Rules that matter to you:

- Never commit or force-add `settings.json`, `settings.local.json`, `.mcp.json` — they
  hold credentials and are ignored on purpose.
- Never hand-merge a conflicted `projects/*.jsonl` transcript — abort the rebase and
  ask the user (see the skill).
- Edit `~/CLAUDE.md`, not `global-CLAUDE.md` — the latter is a generated snapshot.
- Session transcripts here are portable as plain files: a session is exactly
  `projects/<resolved-cwd-path-slug>/<session-uuid>.jsonl`; resume discovers them by
  enumerating the slug directory of the cwd (no index file involved).

## What's in here

- `projects/` — all session transcripts (`<path-slug>/<session-uuid>.jsonl`), per-session
  `tool-results/`, and per-project auto-memory (`projects/<slug>/memory/`)
- `history.jsonl` — prompt history (feeds the resume picker)
- `skills/`, `commands/` — custom skills and commands
- `decisions.md`, `flow.md` — mandatory AI logs
- `global-CLAUDE.md` — snapshot of `~/CLAUDE.md` (copied in by `sync.sh`)

## Deliberately NOT in here (do these once per machine)

1. **`settings.json`, `settings.local.json`, `.mcp.json`** — contain credentials
   (ELK/Portainer passwords). Copy them manually, e.g.:
   `scp ~/.claude/settings.json ~/.claude/settings.local.json ~/.claude/.mcp.json other:.claude/`
2. **Login** — run `claude` and sign in (credentials live in the macOS Keychain, never in files).
3. **`mcp-servers/` venvs** — the source (`server.py`) and pinned `requirements.txt`
   ARE synced (creds come from `.mcp.json` env, verified not hardcoded); only the venvs
   aren't. The pins were frozen on **Homebrew Python 3.13.5** and include `mcp==1.27.x`
   (requires ≥3.10) — macOS system `python3` (3.9.6) will NOT work. Rebuild each:
   ```bash
   brew install python@3.13   # once, if python3.13 is missing
   cd ~/.claude/mcp-servers/<name> && python3.13 -m venv venv && ./venv/bin/pip install -r requirements.txt
   ```
4. **`~/.claude.json`** — machine-specific; regenerates itself. You'll re-accept the trust
   dialog once per project directory.

## New machine setup

```bash
# home path MUST be /Users/aakarsh — session slugs encode absolute paths
git clone https://github.com/AakarshSrivastawa18/claude-sync.git ~/.claude-sync-tmp
rsync -a ~/.claude-sync-tmp/ ~/.claude/   # merge into existing ~/.claude (keeps .git)
rm -rf ~/.claude-sync-tmp
cp ~/.claude/global-CLAUDE.md ~/CLAUDE.md
# then: copy the 3 settings files (step 1 above), log in, recreate mcp venvs
```

> ⚠️ **The rsync merge must be run by YOU, not by a Claude session.** Claude Code
> denies agents bulk-writing into `~/.claude` (its own config directory) as potential
> instruction poisoning — field-verified. Inside a Claude session, prefix it with `!`:
> `! rsync -a ~/.claude-sync-tmp/ ~/.claude/ && cp ~/.claude/global-CLAUDE.md ~/CLAUDE.md && rm -rf ~/.claude-sync-tmp`

If `~/.claude` doesn't exist yet, just `git clone <repo> ~/.claude` directly.

## Ongoing sync

On whichever machine you worked on:

```bash
~/.claude/sync.sh            # pull --rebase, snapshot ~/CLAUDE.md, commit, push
```

On the other machine before starting work: `cd ~/.claude && git pull --rebase`.

**Rules:**
- Don't resume the *same session ID* on both machines between syncs — the transcript
  file forks and last-writer-wins on the rebase.
- `cleanupPeriodDays` is raised in `settings.json` so Claude Code's 30-day auto-cleanup
  doesn't prune synced sessions. Keep it raised on every machine.
- Transcripts are plaintext and include tool output (logs, query results, credentials
  that appeared in sessions). Keep this repo **private**.
