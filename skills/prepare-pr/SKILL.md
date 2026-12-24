---
name: prepare-pr
description: Use only when the user explicitly asks to finalize the current feature branch, strip design files for merge, or open a GitHub pull request. It checks and may rebase the branch, can remove and commit design files, runs the repository's pull-request CI checks locally and fixes failures before pushing, pushes commits, creates the approved PR, and may update Linear. Requires a non-protected branch plus GitHub access, and asks before it commits any file left uncommitted; do not use for code review, commit-only requests, or generic Git advice.
---

# Prepare PR Skill

Finalize a feature branch for merge: run pre-flight checks, strip design files per the management standard, run the pull-request CI checks locally, generate a PR body from Linear context and commit history, create the pull request, and return design file recovery references in the session.

Read and follow `../_shared/execution-contract.md` before starting.

## Why This Skill Exists

Design files (`.pen`) live on feature branches during development so teammates can review them. But they must never reach `dev`, `main`, or `demo` — a CI gate (`design-files-check`) blocks PRs that contain `designs/`. This skill removes the approved files and records the exact pre-removal commit. Recovery remains subject to the repository's commit-retention policy; a hash alone is not a permanent archive.

For branches without design files, the skill still handles PR body generation and Linear integration.

## Phase 1: Pre-flight Checks

**Goal**: Verify the branch is ready for PR creation.

1. **Get current branch and determine base:**
   - Base branch: resolve it per the Base Branch section of the execution contract (`--base` counts as named)
   - **Guard**: If on `main`, `dev`, or `demo` → "You're on a protected branch. Switch to a feature branch first." → **STOP**

2. **Extract issue-id** from branch name — first match of `[a-zA-Z]+-\d+` (case-insensitive):
   - `feature/on-329-ux-improvement` → `ON-329`
   - `fix/tl-42-broken-auth` → `TL-42`
   - No match → **Use AskUserQuestion**: ask for the Linear issue ID, or skip Linear integration

3. **Check git and publication capabilities before any mutation:**
   - Uncommitted files (`git status --porcelain`): never discard one, and never commit one without the user's yes.
     1. Run `python3 ../_shared/scripts/qa_result.py latest`. The `kept_tests` in its `result` file are browser tests QA kept for bugs it found.
     2. For each kept test, show the bug it tests first, as the execution contract's "Asking About a Bug" says. Then ask: ship it in this PR, or move it to `kept-tests/` in the QA run folder.
     3. Each other uncommitted file: ask whether to commit it, or to stop so the user can deal with it.
     4. Ask all of it in one batch. That yes covers these commits. Commit what the user picked (a kept test as `test: keep the browser test for Bug <number>`), move what they chose to move, and stop when they chose to stop. Then the working tree is clean.
   - Verify `origin` and the selected base exist.
   - Verify `gh` is installed and authenticated (`gh auth status`). If not, stop before rebase, deletion, or commit.
   - If Linear integration is selected, verify its read/update operations now. A missing optional Linear connection may be skipped only with user approval.
   - Note whether the branch has an upstream; Phase 6 performs the push.

4. **Detect design files:**
   - Does `designs/` directory exist with `.pen` files?
   - If yes → Phase 3 will handle stripping
   - If no → Skip Phase 3

5. **Redundant comment gate (hard block):**
   - Get the diff scope: `git diff {base-branch}...HEAD --name-only -- '*.ts' '*.tsx' '*.js' '*.jsx' '*.py' '*.go'`
   - If the file list is empty → skip this step.
   - Use `pr-review-toolkit:comment-analyzer` when available; otherwise inspect only comment lines added or modified by the diff locally. Do not fail merely because that named agent is absent.
   - Use this prompt:
     ```
     Review comments added or modified in these files: {file list}.

     Redundancy rule: a comment is redundant unless it explains a non-obvious WHY — a hidden constraint, subtle invariant, workaround for a specific bug, or behavior that would surprise a reader. Comments that restate WHAT the code does, reference the current task/PR/issue, or could be removed without confusing a future reader are redundant.

     Output a per-file list: `path:line — one-line reason`. Findings only, no remediation suggestions.
     ```
   - **No findings → continue to step 6.**
   - **Findings present → block via AskUserQuestion:**
     ```
     Redundant comments found in {N} files:
       {file:line — reason}
       ...

     1. Strip all listed comments now (skill removes the lines, commits `chore: strip redundant comments`)
     2. I'll clean up manually — stop the skill, I'll re-run after
     3. Show the full agent report
     ```
   - **Option 1** → Edit each listed file, remove only the lines the agent flagged, then `git commit -m "chore: strip redundant comments"`. Re-run the agent once to confirm clean; if findings remain, re-ask. Continue when clean.
   - **Option 2** → **STOP**: "Skill stopped. Clean up the listed comments and re-run `/prepare-pr`."
   - **Option 3** → Print the full report, then re-ask.

6. **Release evidence gate:**
   - If blocking review findings remain, stop. Preparing a PR is not a way to bypass verification.
   - Do not run tests here. Phase 4 runs the full CI checks after the rebase, on the code that will be pushed.

7. **Show one mutation preview and get approval:**
   - Base and rebase strategy
   - Whether a force-with-lease push may be needed
   - Exact design files/directories proposed for removal
   - Planned mechanical commits
   - The local CI checks Phase 4 will run (from `scripts/local_ci_plan.py`) and a rough time
   - GitHub PR and optional Linear mutations
   - Do not begin Phase 2 until the user approves this plan. A request to open a PR made before this preview, in the first message or passed on by another skill, started this skill. It does not approve this plan.

**Output**: Capabilities verified, branch clean, and mutation plan approved

## Phase 2: Sync with Base

**Goal**: Catch merge conflicts on your machine instead of discovering them in the GitHub PR review. Rebase onto the latest base when clean; walk the user through fixing them when not.

**Skip this phase only if the `--skip-rebase` flag is explicitly set — never as a fallback when conflicts appear.**

1. **Require a clean working tree.** Rebase cannot run with uncommitted changes. If `git status --porcelain` shows any output, stop: "You have uncommitted changes. Commit or stash, then run again." Do NOT auto-stash — that hides the user's in-progress work.

2. **Fetch the latest base:**
   ```bash
   git fetch origin {base-branch}
   ```

3. **Check if behind:**
   ```bash
   git rev-list --count HEAD..origin/{base-branch}
   ```
   - **Returns 0** → already up to date. Report "Already synced with {base-branch}." Skip the rest of this phase.
   - **Returns N > 0** → continue to step 4.

4. **Attempt the rebase.** First note the current commit (`git rev-parse HEAD`). Phase 5 checks the QA result against it. Then:
   ```bash
   git rebase origin/{base-branch}
   ```
   - **Exit 0 (clean rebase)** → skip to step 7.
   - **Non-zero exit (conflicts)** → continue to step 5.

5. **Assisted conflict resolution.** The rebase halts at the first conflicting commit. List the conflicted files (`git diff --name-only --diff-filter=U`), show them to the user, and ask how to proceed: resolve here with the user choosing the resolution for each conflict, or abort. Never auto-resolve or auto-pick a side ("ours"/"theirs"). Apply each resolution per the user's direction, verify no conflict markers remain (`git diff --check`), `git add` the resolved files, then `git rebase --continue`; if it halts again with more conflicts, repeat.

6. **Abort path.** At any point during step 5, if the user says "abort", "stop", or "cancel", run `git rebase --abort` — the branch returns to its pre-rebase state. Stop the entire skill: "Rebase aborted. Branch unchanged. PR not created."

7. **Record whether history changed.** Do not push yet; Phase 6 pushes only after the PR title/body are approved. If a previously pushed branch was rebased, Phase 6 must use `--force-with-lease`, never plain `--force`. Never auto-squash commits without user consent.

8. **Report:**
   ```
   Synced with {base-branch}:
     {N} commits applied
     {M} conflicts resolved (if any)
   ```

**Output**: Local branch is up to date with base; push is deferred until final approval.

## Phase 3: Design File Handling

**Skip this phase if no `designs/` directory exists, or if `--skip-designs` flag is set.**

**Goal**: Remove only the approved tracked design files and record a verified pre-removal reference.

1. **Record the pre-removal hash** — this MUST happen before any `git rm`:
   ```bash
   git rev-parse HEAD
   ```
   Store this hash. Because the tree is clean, it contains the exact tracked files being reviewed.

2. **Inventory the exact tracked files** in the issue-specific directory:
   ```bash
   git ls-files "designs/{issue-id}/"
   ```
   Resolve the actual directory name from tracked paths; do not assume case. If multiple directories match the issue, stop and ask. Re-show the list if it differs from the approved preview.

3. **Verify recovery for every file:**
   ```bash
   git cat-file -e "{full-hash}:{path}"
   ```
   If any file cannot be read from that commit, stop before deletion.

4. **Strip the approved issue directory:**
   ```bash
   git rm -r designs/{issue-id}/
   ```
   Only remove the issue-specific directory. If other issue directories exist under `designs/`, leave them — they belong to other features. Never remove `designs/library/` — that's the shared template directory (gitignored), not feature-specific.

5. **Commit the stripping** as a NEW commit — never amend an existing commit:
   ```bash
   git commit -m "chore: strip design files before merge"
   ```

6. **Build the design files reference block** for use in the PR body:
   ```markdown
   ## Design files
   Design files were stripped before merge per the team's design file standard.
   To view them:
   ```
   git checkout {full-hash} -- {path-to-each-pen-file}
   ```
   ```
   List each recovery command on its own line and state that recovery depends on commit retention.

**Output**: Design files stripped, recovery reference prepared

## Phase 4: Local CI

**Goal**: Run the same checks as the pull-request CI, on the final code, before anything is pushed. The PR opens only after every check CI will run has passed here.

This phase runs after Phases 2 and 3, so it tests the rebased code with design files stripped. Never skip it because checks passed earlier in the session: the rebase may have changed the code.

1. **Build the plan:** run `python3 scripts/local_ci_plan.py --repo {repo-root} --base {base-branch}` (the script path is relative to this skill's folder). It lists every `run:` step of the pull-request workflows as `check`, `setup`, `gate`, or `skip`, with shard flags removed and branch names filled in.
   - Exit 2 (PyYAML missing) → read `.github/workflows/*.yml` directly and build the same list.
   - No pull-request workflows → run the repo's own lint, typecheck, test, and build scripts (`package.json`, `Makefile`, `pyproject.toml`), and say in the report that no CI file was found.
2. **Compare tool versions.** Check each `tool_versions` entry against the local version (for example `node --version`). A different major version → warn: a check can pass here and still fail in CI.
3. **Run `setup` steps only when the tools are missing** (for example no `node_modules`). Do not reinstall on every run.
4. **Run every `check` step** in the listed order, from its `working_directory`. Keep going after a failure, so one run shows every problem, like CI.
   - Replace any CI expression a step's notes name before running it.
   - Run each step with `TZ=UTC`, unless the workflow sets `TZ`. GitHub's runners use UTC, and a date test can fail only in the local time zone.
   - A step that cannot run locally (needs a secret, a service, or a Linux-only tool) is `not run locally` with the reason, never `passed`.
   - Stop any background process a step started (for example a preview server) when the step ends.
   - Record each step as passed, failed (with its first error lines), or not run locally.
5. **All passed → continue to Phase 5.**
6. **Any failed → fix before the PR; never push a branch that fails locally.** Show the failed steps, one line each with the first error, then ask:
   1. Fix now: fix the cause in code, never by disabling, skipping, or loosening the check. Show the diff, commit after approval as `fix: {what failed}`, then re-run every `check` step. Repeat until all pass.
   2. Stop: "PR not created. Fix the failing checks and run again."
   A failure this branch did not cause (the same step also fails on `origin/{base-branch}`) still turns CI red. Say so, and ask whether to fix it here or stop. Open the PR over it only when the user explicitly says to.
7. **Report** one line per step: name, result, time.

**Output**: Every CI check passed locally, or the user chose to stop.

## Phase 5: PR Body Generation

**Goal**: Generate a complete PR body from Linear context and commit history.

1. **Fetch Linear issue** (if issue-id was found):
   - Call the Linear connector's `get_issue` with the issue identifier (resolve the connector per `_shared/mcp-tool-routing.md`; inspect its current schema)
   - Extract: title, description, acceptance criteria, labels, parent issue, **url**
   - The issue response includes a `url` field — use it for the "Related" section links
   - If issue has a parent → fetch the parent too for its url and title

2. **Analyze commit history** on this branch:
   ```bash
   git log {base-branch}...HEAD --format="%h %s" --no-merges
   ```
   Read ALL commits to understand the full scope of work. Group by type (feat, fix, refactor, chore). Ignore the "strip design files" commit — it's mechanical.

3. **Get the QA result.** Run `python3 ../_shared/scripts/qa_result.py latest` (the script path is relative to this skill's folder). When Phase 2 rebased, add `--head <the commit noted before the rebase>`: a rebase brings in other people's changes, and QA does not owe those. It prints the newest finished QA run of this branch, and `changed_files`: the files that differ from the files QA tested.
   - The app is as QA tested it when `fresh` is true, or when every file in `changed_files` is a test, a doc or a design file Phase 3 stripped. Then the `pr_text` file is the PR body's QA section. Use it unchanged. It starts with its own `## QA` heading.
   - Any other changed file means the app changed after QA. So does a Phase 4 fix to app code after a rebase, which the list does not show. Name those files in the preview and ask: run `/vorbit:implement:qa --since <its commit>` first, or use the old result with one added line, `Tested before the last changes, on <short commit>.`
   - Exit 3: there is no QA run. Say so in the preview, and write the `## Test plan` section in its place.

4. **List the checks nobody tested.** When `{repo-root}/.vorbit/qa-plan.md` exists, run `python3 ../_shared/scripts/not_tested.py block --plan {repo-root}/.vorbit/qa-plan.md` (the script path is relative to this skill's folder). It prints every check without a Passed result. Put its output under `## Not tested yet`, unchanged, with both marker comments: the release plan reads it from the merged PR. On exit 1, quote the error in the preview and leave the section out.

5. **Generate PR body** using this template:

   ```markdown
   ## Summary
   - [2-5 bullet points summarizing what was built/changed]

   ## Design files
   [Include the design files reference block from Phase 3]
   [Omit this entire section if no design files were stripped]

   ## Notable decisions
   [Key architectural/UX decisions worth calling out]
   [Omit this section if nothing notable]

   ## Related
   - Issue: [{issue-id}]({linear-issue-url})
   [- Parent epic: [{epic-id}]({epic-url}) {epic title} if applicable]

   [The `pr_text` file of item 3, unchanged. It brings its own `## QA` heading]

   ## Test plan
   [Only when item 3 found no QA run. Omit this section when there is a `## QA` section]
   - [ ] [AC 1 from Linear issue]
   - [ ] [AC 2]
   - [ ] ...
   [If no ACs found, ask user for test plan items]

   ## Not tested yet
   [The output of item 4]
   [Omit this section if there is no qa-plan.md]
   ```

6. **Generate PR title:**
   - Format: `{type}: {Linear issue title} ({issue-id})`
   - Type from labels or commit prefixes (feat/fix/refactor)
   - Keep under 70 characters

7. **Present for review — Use AskUserQuestion:**
   ```
   PR ready for review:

   Title: {title}

   Body:
   {body}

   Base: {base-branch}

   Edit anything? Or say "go" to create.
   ```
   The user can modify the title, body, add Jam links, screenshots, or approve as-is.
   - Show the body with every line the host adds at the end, such as "Generated with Claude Code", so the user approves the final text.
   - A yes to the Phase 1 plan does not approve the title and body. Wait for a yes to this preview.

**Output**: Approved PR title and body

## Phase 6: Create PR and Report

**Goal**: Push, create the PR, and report the result.

1. **Push branch** (if not already pushed or has new commits):
   ```bash
   git push -u origin {branch-name}
   ```
   If Phase 2 rebased an already-published branch, use `git push --force-with-lease` instead. Never use plain `--force` — it silently overwrites a teammate's work if they pushed to the branch since your last fetch. Never push directly to `main` or `dev`.

2. **Create the PR** — use the approved body exactly as the user approved it:
   ```bash
   gh pr create --base {base-branch} --title "{title}" --body "$(cat <<'EOF'
   {approved body}
   EOF
   )"
   ```

3. **Watch CI.** Run `gh pr checks {pr-number} --watch` until every check finishes.
   - All pass → continue.
   - No checks start within 5 minutes → record "no CI checks ran" and continue.
   - Any fail → read the failed step's log (`gh run view {run-id} --log-failed`) and show the first error. If Phase 4 passed that step, name the difference (tool version, secret, service, flaky test). Ask: fix now (fix, commit after approval, push, watch again) or stop and report the red CI. Never call the PR ready while CI is red.

4. **Return the design recovery reference in the current session** when design files were stripped. Keep the same recovery block in the PR body. A commit hash is not a permanent backup; if permanent retention is required, archive the design in the team's approved design storage before stripping.

5. **Update Linear issue status** only when Linear integration was selected, resolved, and approved:
   - Call the Linear connector's issue-update operation (`save_issue` in the vorbit Claude plugin) with `state: "In Review"`

6. **Send a Slack DM to the user** (skip silently when no Slack connection exists):
   - A request such as "DM me" means this short PR notification. It does not approve publication. If no PR exists yet, defer the notification until it does. Keep approval questions in the current session; send a PR preview to Slack only when explicitly requested.
   - Resolve the Slack connector per `_shared/mcp-tool-routing.md` and send a direct message to the current logged-in user.
   - Message has exactly two non-empty lines with one newline between them:
     ```
     [{branch-name}]({pr-url})
     {one-sentence summary}
     ```
   - Link the full branch name to the confirmed GitHub PR URL.
   - The summary is ONE sentence in plain, everyday language stating the user-visible outcome — include a bug-fix count when bugs were fixed. Example: "All settings forms now share one narrow, readable layout, and four small save bugs are fixed." No file names, code identifiers, or technical jargon: the user forwards this line to non-technical stakeholders as-is.
   - Do not include headings, the PR body, approval steps, test output, or a footer.
   - A Slack failure never rolls back or blocks anything — record it for the report.

7. **Report:**
   ```
   PR created: {pr-url}

     Branch:        {branch} → {base}
     Design files:  {count} stripped, recovery hash recorded
     Local CI:      {passed}/{total} checks passed | {n} not run locally ({reasons})
     CI:            green | red ({failed step}) | no checks ran
     Linear:        {issue-id} → "In Review" | skipped with reason
     Slack DM:      sent | skipped (no Slack connection) | failed ({reason})
     Recovery:      returned in the current session | not applicable
   ```

## Flags

- **`--skip-rebase`**: Skip Phase 2. Use when the team's workflow does conflict resolution at merge time (squash-and-merge), or when you intentionally want the reviewer to see the conflicts in GitHub.
- **`--skip-designs`**: Skip Phase 3 even if `designs/` exists. For PRs where design files should remain (e.g., the PR sets up the design file infrastructure itself).
- **`--draft`**: Create as draft PR (`gh pr create --draft`). For early feedback before the feature is complete.
- **`--base {branch}`**: Override base branch detection. Default: resolved per the Base Branch section of the execution contract.
