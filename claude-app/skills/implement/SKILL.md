---
name: implement
description: Use when the user explicitly asks to build a production feature, fix a bug, or implement a planned task — a branch spec task (T#) or story (US-###), or a Linear issue given as an ID, URL, or pasted ticket branch name — in an existing codebase. It searches for reusable code, changes project files with TDD, runs the real test suite, and updates the task status in the branch epic plan or the linked Linear issue. Route explicit --loop requests to implement-loop. Do not use for review-only, verification-only, or mock-data prototype requests, nor for planning — define requirements with prd, decompose with epic.
---

Every path in this file starts in this skill's own folder, next to this `SKILL.md`.

This skill needs a terminal, git and the project folder. A normal chat has none of them. There, say so, tell the user to open the project in Claude Code (the Code tab of the desktop app also works), and stop.

# Implementation Skill

A disciplined, Test-Driven Development (TDD) workflow for implementing features or fixing bugs.

Read and follow `references/shared/execution-contract.md` before starting.

Read `references/shared/glossary.md`: use the project's `CONTEXT.md` glossary terms when it exists, and record newly agreed terms there.

> **Requirement sources**: Branch spec tasks come from `.vorbit/epic.md` in the current worktree — read `references/shared/spec-files.md` for path resolution, the `Branch:` line check, and status fields. Linear issues remain fully supported: use the connected Linear tools shipped with Vorbit and verify the available operation and parameter schema before calling; never guess a verb or field name.

**Model roles:** prefer Claude Fable or Codex Astra for planning and parent review. Delegate implementation to one fresh native Sonnet or Luna (`gpt-6-luna`) worker per selected task, or per package in parallel mode, using `references/task-worker.md`. The parent alone resolves requirements, updates task/issue status, reviews evidence, and advances loop state. A skill cannot switch the parent's model; record an explicit caller override. Missing native delegation or model selection is a reported blocker, never a silent fallback to the parent or a CLI worker. Quick mode keeps this handoff.

**Worker entry:** an agent assigned a `worker-task.md` follows only the worker reference and Steps 4, 4.5, and 6 below. It skips loop routing, task selection, status updates, and parent completion steps, even when an active loop exists.

## Handle Loop Mode

**If `--loop` or `--cancel` is present, or `.claude/.loop-state.json` contains an active loop:**
Use the **implement-loop** skill for loop state management and sub-issue tracking.

**If no loop flags:** Continue with normal implementation below.

## Step 1: Resolve Input and Capabilities

Read and follow `references/shared/mcp-tool-routing.md` (glob for `**/references/shared/mcp-tool-routing.md`). Only require Linear for a Linear issue or URL — a branch spec task needs no Linear connection at all. A connection failure blocks Linear tracking, not implementation from a spec task or a complete user-provided description.

## Step 2: Determine Context

**Priority order for finding work:**

1. **IF args = a spec task or story ID** (`T3`, `US-002`, `TS-001`) — or args are empty while the branch spec plan `.vorbit/epic.md` exists (its `Branch:` line matching the current branch): use the spec chain. Read `prd.md` (when it exists) and `epic.md`; no Linear connection is needed. For empty args, list that plan's `pending` tasks in implementation order and ask which one to take
2. **IF args = Linear issue ID** (e.g., `ABC-123`): Fetch issue details from Linear
3. **IF args = Linear URL**: Extract issue ID from URL, fetch details
4. **IF args = a git branch name containing a ticket ID** (e.g. `feature/abc-3814-signup-ux-...`, as copied from Linear's branch button): extract the ticket ID (`abc-3814` → `ABC-3814`), fetch the issue, and treat the pasted name as the target branch for Step 2.7
5. **IF nothing found**: Ask what to implement. Do not select assigned work without the user's request
6. **IF description only**: Work directly on what user describes (no spec or Linear tracking)

For a spec task, the requirement baseline is the task section plus its story header in `epic.md`, and the quoted criteria's source story in `prd.md` (or the plan's baseline section when it has no `prd.md`, such as a plan made from a ticket); note the file state at read time. For a Linear issue, record the issue ID and description update timestamp. If the baseline changes during implementation, stop and reconcile the new requirements.

Resolve multi-task inputs using Step 5 before changing any task status or starting a worker. Normal implementation must select one item; only explicit loop mode owns the queue. Step 5.5 may split that one item into parallel packages.

## Step 2.7: Branch Setup

Runs only when the input was a branch name, or `--worktree` was passed. With `--worktree` but no branch name, derive one from the ticket: the Linear-provided branch name if the connector exposes it, else `feature/<ticket-id-lowercase>-<kebab-title>`.

1. Already on the target branch → skip to Step 3.
2. Working tree dirty → stop and ask (commit, stash, or abort). Never stash or discard silently; switching branches loses uncommitted work.
3. Resolve the base branch per the Base Branch section of the execution contract.
4. `git fetch`, then create from the remote-tracking base — never from a possibly stale local copy:
   - **Worktree** (`--worktree`, or chosen when asked): `git worktree add ../<repo>-<ticket-id> -b <branch> origin/<base>`, then do all subsequent work inside that worktree.
   - **In place**: `git checkout -b <branch> origin/<base>`.
   - Branch already exists locally or on the remote → check it out (or add the worktree for it) instead of creating a duplicate, and say so.
5. Ask worktree vs in-place only when neither a flag nor a durable rule decides it; batch that question with the base-branch question when both are open.

Branch setup completes before Step 3 moves the issue to In Progress, so an aborted setup never leaves a lying ticket status.

## Step 3: Before Starting

For spec tasks:
- Read the task section and its story header in `epic.md`, and the owning story in `prd.md` (or the plan's baseline section when there is no `prd.md`)
- Map the task to its story (`US-*`), its acceptance criteria, and its flow steps
- Confirm no implementation-affecting `TBD` remains
- Only after those gates pass, set the task's `**Status:**` line to `in-progress` — edit exactly that line and nothing else in the file

For Linear issues:
- Read issue description for requirements
- Check parent issue for SDD and style findings
- Fetch the linked Linear PRD/specification ticket when available
- Map the issue to its user story (`US-*`), its acceptance criteria, and its flow steps
- Confirm no implementation-affecting `TBD` remains
- Only after those gates pass, update the selected implementation issue to the team's exact In Progress state before editing code

## Step 3.5: Parse Enhanced Issue Format

If the task or issue contains these sections, use them:

### Check "Related Story Acceptance Criteria" (spec task) or "Related Parent Acceptance Criteria" (Linear)
If present:
1. Read the story or parent acceptance criteria listed in the task/issue
2. These are your PRIMARY success criteria
3. The task is done only when every listed criterion is satisfied

### Check "Test Criteria"
If present, this is the test contract: write these tests first (TDD) and treat the task as incomplete until each listed check passes or has an honest recorded blocker.

### Check "Reuse & Patterns"
If present:
1. **Similar features** → Open and study these files FIRST
2. **Utilities** → use these instead of writing new ones
3. **Constants** → use these instead of literal values
4. **UI Patterns** → If present, invoke `/vorbit:ui-patterns`

### Check "File Changes"
If present:
1. This is your implementation plan
2. Treat listed paths as the approved plan, not proof that the current codebase still matches it
3. If code evidence requires a different path, explain why before editing and update the issue after approval
4. Never create a duplicate merely to match a stale path

### Detect UI Work
If issue involves UI components:
- Check for ui-patterns reference in issue
- If UI work detected, use ui-patterns skill for constraints
- Preserve the repository's existing styling and primitive stack; apply Tailwind or `motion/react` only when already present or explicitly approved
- Find the board: the design canvas, Figma file, or concept frames the task names. When the task changes a screen and has no board, ask the user whether to draw boards first

## Step 4: Learn Codebase Style

The parent first prepares the handoff in `references/task-worker.md`. The worker performs Steps 4 and 4.5 during Prepare, returns readiness without source edits, then executes Step 6 only after the parent records its native agent ID and resumes it. The parent does not implement concurrently.

Before writing code, study similar features and call sites: import style, naming conventions, file structure, test patterns. **Consistency > Novelty** — match the team's existing style.

**UI work: page check.** Before the first UI edit, check every page and component file the task will change:

1. Read the repository's UI rules: the file `AGENTS.md` or `CLAUDE.md` names for UI work. Run the preflight steps and discovery commands it lists. If no file is named, use the shared component folders you find.
2. List each part of those files that does not use an existing shared component: a raw control (`<button>`, `<input>`, `<textarea>`, `<table>`) where a shared one exists, a hand-made copy of a shared pattern, or a style the UI rules forbid.
3. Record each item: file and line, what it is, the shared component to use, and `in_scope` (true when the task changes that code anyway).
4. In scope: use the shared component in this task. Out of scope: leave it unchanged. The parent reports it, and the user decides whether to fix it.

Record an empty list when nothing is found. Never skip the check for UI work.

**UI work: screen check.** The board and the ticket are the only source for what users see. Your own judgment does not decide a screen. Before the first UI edit:

1. List every visible thing the task adds, changes, removes, or hides: words, columns, buttons, filters, dialogs, badges, and the empty, loading, error, and no-permission states. When the task moves or rebuilds a screen, list every part of today's screen too.
2. List today's behavior on each part of a screen the task touches: what shows, when it hides, who may use it, and how each state looks.
3. For each item, name the board frame that shows it. An item with no frame is not drawn. A ticket line that disagrees with its frame is not drawn. Today's behavior with no frame is not drawn, so the user sees it on the board and can plan enhancements.
4. Never build a not-drawn item and never decide it yourself. Record how it works today and what the ticket says.

"Design ready" in a handover covers only the drawn frames. Code-only choices (paths, types, data access) need no board.

## Step 4.5: i18n/Localization Rules

Detect whether the project uses any localization system (libraries, locale files, translation-function usage). If it does:

- User-facing strings: all UI text goes through the project's translation system
- Add every new key to every locale file
- **Match existing patterns** — follow the project's key naming convention and plural/interpolation syntax
- **Rule**: If the project has ANY localization setup, missing translations = broken UX. This is a blocker.

## Step 5: Handle Parent Issues

If the selected input is a story (`US-###`) with multiple pending tasks, or a Linear issue with open sub-issues, do not silently implement the whole tree. Show the queue from its `Implementation Order` section and ask the user to choose one task or sub-issue, or explicitly start loop mode. Normal implementation owns one item at a time; implement-loop owns multi-item progression.

## Step 5.5: Split One Item into Parallel Packages

After selecting one item, list the files it changes. When they split into two or more packages that share no file, run the item as parallel packages: follow `references/parallel-packages.md` instead of the single-worker handoff. Decide this yourself; do not ask. Keep one worker for Quick Mode work, when the files do not split, and for each loop-mode queue item.

## Step 6: TDD Implementation

A task is done only when its tests pass.

Keep the change within the selected issue. Do not add a frontend or backend counterpart unless its acceptance criteria require it.

**Bug fixes — reproduce before diagnosing:** before naming a cause, build one command that fails on the reported bug and shows the user's exact symptom — a failing test at the right seam, or for UI bugs a browser run capturing the actual console error. No repro, no hypothesis. The repro becomes the Red test below; after Green, re-run it against the original scenario.

For each task, follow Red/Green/Refactor:

- **Red**: When the repository has a runnable harness, write a failing test for the changed behavior first (follow the project's test patterns; confirm the focused test fails for the expected reason). If no suitable harness exists, agree on a real verification surface; do not invent a cheater test.
- **Green**: Write the minimum code to pass, following existing codebase patterns and the example files found earlier; no over-engineering.
- **Refactor**: Clean up, check coverage on new code, ensure no regressions. Remove dead code and placeholder TODOs. Mock data at the network edge may stay until the real backend is ready.

**Test quality gates:** mock only at the network edge — never the app's own modules; keep (or add) the story's one real-API/integrated test; for UI work, the focused run must finish with a clean browser console — an unexpected console error is a failure even when the screen looks right.

### Task Complete Criteria
The worker returns `ready_for_review` only when every gate defined in Steps 3.5-6 above is satisfied. This is a claim for the parent to verify, not permission to mark the task done.

## Step 6.5: Parent Review

Follow the parent review in `references/task-worker.md`: inspect the actual diff against the saved starting state, check every acceptance criterion, and independently run the decisive focused checks. Verify existing user changes remain intact and the requirement baseline has not changed. Request corrections from the same worker for the same task. Unresolved scope, failing checks, missing evidence, or a running worker prevent completion. Only an accepted review reaches Step 7.

## Step 7: On Task Completion

- Parent only, first: commit the task's reviewed files as one commit. Do not push. Add each file by name, never all files at once. Message: `<type>: <what changed> (<task or issue ID>)`. A file that also holds the user's own changes from before the task: ask before you commit it. On `main`, `dev` or `demo`: do not commit, ask.
- Parent only: for a spec task, set its `**Status:**` line to `done` after Step 6.5 accepts its ACs and tests. The story is complete only when all of its tasks are `done`; suggest `/vorbit:ticket` to refresh the Linear summaries.
- Linear: keep the implementation parent "In Progress" until a PR exists. Implementation sub-issues may move to "Done" after their own ACs and tests pass.
- Report changed files, verification evidence, and remaining release steps in the current session.

## Step 8: On Feature Completion

Do not create a generic `memory.md`. Record durable decisions only in an existing repository-approved location, and only when future maintainers need them.

## Step 9: Report

- What was implemented
- Files changed, and the commit
- Tests added/updated
- Page check: the out-of-scope items left unchanged (file and line, what it is, the shared component). Ask whether to fix them.
- Screen check: the not-drawn items and the `boards-needed.md` path, when any remain.
- Worker ID, requested model and verified model when available, parent review result, and evidence folder
- Next, in this order: `/vorbit:review`, then `/vorbit:qa` (it plans and runs the browser checks), then `/vorbit:prepare-pr` (it puts the QA result in the PR). When the user asked for this chain up front, run the review and the QA without stopping. prepare-pr always waits for the user.

## Quick Mode

For simple tasks (< 30 lines):
- Keep the same search, scope, and verification rules
- Skip issue ceremony only when no spec task and no Linear issue was supplied
