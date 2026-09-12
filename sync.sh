#!/bin/bash
# Sync ~/.claude between machines. Usage: ./sync.sh ["commit message"]
set -euo pipefail
cd "$(dirname "$0")"

# --autostash: the live session transcript keeps the tree dirty; a plain
# pull --rebase would abort on "You have unstaged changes" every time
git pull --rebase --autostash origin main

# snapshot the global CLAUDE.md into the repo — only if the local copy is newer,
# so a fresher global-CLAUDE.md just pulled from the other machine isn't clobbered
if [ -f "$HOME/CLAUDE.md" ] && [ "$HOME/CLAUDE.md" -nt global-CLAUDE.md ]; then
  cp -f "$HOME/CLAUDE.md" global-CLAUDE.md
fi

git add -A
if git diff --cached --quiet; then
  echo "nothing to sync"
else
  git commit -m "${1:-sync from $(hostname -s) $(date '+%Y-%m-%d %H:%M:%S')}"
fi
git push origin main
