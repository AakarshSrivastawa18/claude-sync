#!/bin/bash
# Sync ~/.claude between machines. Usage: ./sync.sh ["commit message"]
set -euo pipefail
cd "$(dirname "$0")"

git pull --rebase origin main

# snapshot the global CLAUDE.md into the repo
if [ -f "$HOME/CLAUDE.md" ]; then
  cp -f "$HOME/CLAUDE.md" global-CLAUDE.md
fi

git add -A
if git diff --cached --quiet; then
  echo "nothing to sync"
else
  git commit -m "${1:-sync from $(hostname -s) $(date '+%Y-%m-%d %H:%M')}"
fi
git push origin main
