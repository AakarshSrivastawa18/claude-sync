---
name: explain-pr
description: Explains a pull request — what changed, why, and the impact. Use when the user asks to explain, summarize, or understand a PR.
argument-hint: [PR number or URL]
allowed-tools: Bash(gh *)
---

Explain pull request $ARGUMENTS clearly and concisely.

1. **Fetch PR details**: Use `gh pr view $ARGUMENTS` and `gh pr diff $ARGUMENTS` to get the title, description, changed files, and diff.
2. **Summarize the change**: What problem does this PR solve? What approach did the author take?
3. **List key changes**: Group by area (e.g. API, UI, tests) with file references.
4. **Highlight risks or notable decisions**: Anything reviewers should pay close attention to.
5. **One-line TL;DR**: End with a single sentence summarizing the whole PR.

Keep the explanation accessible — avoid jargon, be concrete, cite specific files and line numbers where helpful.
