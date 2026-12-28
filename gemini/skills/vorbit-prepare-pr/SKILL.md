---
name: vorbit-prepare-pr
description: Use only when the user explicitly asks to finalize the current feature branch, open a GitHub pull request, or change where this project's pull request messages go. It checks and may rebase the branch, runs the repository's pull-request CI checks locally and fixes failures before pushing, pushes commits, creates the approved PR, and may update Linear. Requires a non-protected branch plus GitHub access, and asks before it commits any file left uncommitted; do not use for code review, commit-only requests, or generic Git advice.
---

# Vorbit Prepare PR

Before preparing:

1. Read `../vorbit-shared/references/load-rules.md`.
2. Read `../vorbit-shared/workflows/prepare-pr.md`.
3. Load the applicable durable Vorbit rules for the current project and Gemini agent scope.
4. Then follow the prepare-pr workflow: pre-flight checks, local CI checks, PR body generation, create PR with Linear integration.
