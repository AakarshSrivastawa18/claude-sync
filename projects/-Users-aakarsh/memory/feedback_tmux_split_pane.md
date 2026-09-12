---
name: Agent Teams + Tmux Split Pane for Coding Questions
description: Use Claude Code Agent Teams (TeamCreate) with developer, tester, code-reviewer teammates in tmux split panes when solving coding questions
type: feedback
originSessionId: 22674efb-8d6b-4588-bed0-0286db9f8592
---
When solving any coding question, use **Claude Code Agent Teams** (not plain subagents) with tmux split panes.

**Why:** User wants the full agent teams workflow — proper team coordination with shared tasks, inter-agent messaging, and each teammate visible in its own tmux split pane.

**How to apply:**

1. **Create the team** with `TeamCreate`:
   - team_name: "python-solver" (or relevant name)
   - description: brief problem description

2. **Create tasks** with `TaskCreate` for each role:
   - Task 1: Write the solution (developer)
   - Task 2: Write and run tests (tester)
   - Task 3: Review code for quality and edge cases (code-reviewer)

3. **Spawn teammates** with `Agent` tool using `team_name` parameter:
   - **developer** — general-purpose agent, writes solution.py
   - **tester** — general-purpose agent, writes test_solution.py and runs tests
   - **code-reviewer** — Explore or sonnet agent, reviews for correctness, edge cases, code quality

4. **Tmux split panes**: Since user runs inside tmux, teammates auto-get split panes (teammateMode: "auto" detects tmux). Each teammate visible in its own pane.

5. **After completion**: Show summary with test results + code review verdict in main response.

**Reference:** https://code.claude.com/docs/en/agent-teams
