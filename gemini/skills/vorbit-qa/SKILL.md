---
name: vorbit-qa
description: Use when the user asks to QA or test the current branch or a pull request in a browser, or when implement, review or pr-watch reach their QA step. It writes a short test plan (qa-plan.md) from the ticket, the pull request and the diff, runs every flow as a recorded Playwright test, judges each flow against the ticket and 12 UX checks, and writes the result for the pull request text. Called with a pull request number and "no one is watching", it asks nothing and ends with one result file. Do not use for code review (use review), for writing requirements, or for unit tests.
---

# Vorbit QA

Before testing:

1. Read `../vorbit-shared/references/load-rules.md`.
2. Read `../vorbit-shared/workflows/qa.md`.
3. Load the applicable durable Vorbit rules for the current project and Gemini agent scope.
4. Then follow the qa workflow: write the test plan, get the accounts and the app ready, run every check as a recorded Playwright test through the queue, judge each check against the ticket and the 12 UX checks, and write the result with the result script. When the host cannot start a subagent on a lighter model, do the worker's part yourself and say so in the result.
