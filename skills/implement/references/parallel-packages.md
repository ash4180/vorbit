# Run one item as parallel packages

Step 5.5 routes here. The parent is the manager. It owns the split, the shared pieces, every answer, every review, and the merge. Each package gets its own Orca worktree and its own worker, so one writer per worktree still holds. Follow `task-worker.md` for each package's handoff, dispatch, resume, and review. This file adds only what differs.

Parallel mode needs Orca (the `orca` CLI with Orca running). Without it, stop, tell the user, and ask whether to run the item with one worker. Never make package worktrees with plain `git worktree add`.

## 1. Split by file ownership

1. List every file the item changes. Each file belongs to exactly one package. Typical packages: shared primitives, groups of screens, lint and docs.
2. A package never edits another package's files. A new piece two or more packages need is a shared piece (step 2).
3. Name packages `p1-<word>`, `p2-<word>`: lowercase, digits, dashes.
4. Show the user the package table (package, files, acceptance criteria and board frames it owns) and start at once. It is information, not a question.

## 2. Build shared pieces first

Build each shared piece in the parent worktree before dispatch, with the normal one-worker flow and parent review. Commit it as `wip(<item>): <piece> (to be squashed)`. Packages start from that commit.

## 3. One Orca child worktree per package

The script refuses a parent with uncommitted changes, so commit them first. Run it from the parent worktree (the script path is relative to this skill's folder):

`python3 scripts/package_worktrees.py create --run-dir <run folder> --ticket <item> <p1-name> <p2-name> ...`

It makes `<item>-<package>` on branch `wip/<item>-<package>` from the parent branch, shown under the parent worktree in Orca's sidebar. Orca adds the files its repo settings name (such as `.env.local`) and runs the repo's Orca setup in each package's Setup tab. The script waits for every setup, reads each real exit code in its tab, and writes `worktrees.json`. On exit 1, read the named Setup tab, fix the cause, and run the same command again; existing package worktrees are reused and passed setups are not repeated. A package that lacks a file the app needs means the repo's Orca settings miss it: tell the user.

A new package worktree has no changes, so its HEAD is its saved starting state.

## 4. Run folder

`<spec folder>/implement-runs/<item>-<label>/<timestamp>/` holds:

- `ticket-description.md`: the requirement baseline and its update time.
- `common.md`: rules every package shares: decided design, repository rules, commands, ports, out of scope, and the package rules from step 8. Only the manager writes it.
- `worktrees.json`: written by the script.
- `boards-needed.md`: the not-drawn screen items of every package, written as `task-worker.md` says. Only the manager writes it.
- `<package>/worker-task.md`: the task-worker handoff with this package's worktree, its quoted acceptance criteria, its exact file list as write scope, design references, must-checks, its own dev-tool port, and the path to `common.md`.
- `<package>/worker-ready.json`, `worker-session.json`, `worker-result.json`, `parent-review.md`: as in `task-worker.md`. Each package writes only its own folder.

## 5. Dispatch every Prepare at once

Send every package's Prepare in one message, in the background, one implement worker per package. Save each handle in that package's `worker-session.json`.

## 6. Answer each package when it is ready

1. Do not wait for all packages. Validate each readiness result when it arrives.
2. Answer its code questions from the requirements and drawn design; its stated default stands otherwise. A package with not-drawn screen items waits for boards per `task-worker.md` while the other packages continue.
3. Append each answer that matters to another package to `common.md` under `## Update after Prepare` before that package's Execute.
4. Hand a finding outside a package's files to the package that owns the file, or take it as the manager for a shared piece.
5. Resume the worker for Execute per `task-worker.md`, and tell it to re-read `common.md` first.

## 7. Change the base only for clean worktrees

A shared change after dispatch: commit it in the parent, then run `python3 scripts/package_worktrees.py sync --run-dir <run folder>`. It fast-forwards only packages still in Prepare with no changes, and reports why it skipped each other package. A skipped package gets the change at merge. Never reset, switch, or update a worktree with a running writer. Before Execute, record each updated package's new HEAD as its revision in `worker-session.json`.

## 8. Package rules

Put these in `common.md`:

- Edit only the files in your list. Never commit, push, or switch branches.
- Never start the app or its dev server. Run dev tools such as Storybook only on your own port. The manager checks the real page after merge.
- Old tests: change an existing test only when the item changes that exact behavior. Quote the requirement line and list each test change in `worker-result.json`. Any other failing test is a stop: return it to the manager.

## 9. Merge

After every package is accepted, commit each package's reviewed diff in its worktree, cherry-pick the commits into the parent branch, resolve files several packages touched (locale files are the usual case), and squash the `wip` commits into one commit. Then run the full test suite and lint once, and real-page QA with a QA agent. Keep the package worktrees until the user accepts the result.

## The manager stays until every package ends

- Review each package with `task-worker.md` as soon as it returns. Send corrections to that package's worker.
- Tell the user one line per package as each is accepted or blocked.
- Never report the item done while a package runs. The item is done only after the merge passes its checks.
- Change the item's spec or Linear status only after that, per Step 7.
