---
name: qa
description: Use when the user asks to QA or test the current branch or a pull request in a browser, or when implement, review or pr-watch reach their QA step. It writes a short test plan (qa-plan.md) from the ticket, the pull request and the diff, runs every flow as a recorded Playwright test, judges each flow against the ticket and 12 UX checks, and writes the result for the pull request text. Called with a pull request number and "no one is watching", it asks nothing and ends with one result file. Do not use for code review (use review), for writing requirements, or for unit tests.
---

Every path in this file starts in this skill's own folder, next to this `SKILL.md`.

This skill needs a terminal, git and the project folder. A normal chat has none of them. There, say so, tell the user to open the project in Claude Code (the Code tab of the desktop app also works), and stop.

# QA Skill

Test a change the way a user meets it. Plan first, then run, in one go. The result goes first in every message to the user.

The plan decides what gets found. A test checks only what the plan's words say, so the plan names exact buttons, labels and notes.

Read and follow `references/shared/execution-contract.md` before starting.

Read `references/shared/spec-files.md` before any spec read or write. Read `references/shared/pre-existing-findings.md`: it says how to tag an old bug and how to number bugs.

This skill holds only what you cannot know: where things live, what the user wants checked, and which scripts decide. How to test is your own work.

## Input

`/vorbit:qa [PR number or URL] [--unattended] [--plan-only] [--since <commit>] [--release <last release>]`

- **Attended** (a person asked): show the plan, then keep going. Ask only for a true blocker, once, in one batch: data nobody can create, or a missing environment.
- **Unattended** (`--unattended`, "no one is watching", or a bot gives a PR number): ask nothing. Each choice you make becomes an `Assumed:` line in the plan. Never post to GitHub. Never change app code. Never end with `needs_input`: a missing thing makes its checks `Not done`.
- `--plan-only`, or "stop after the plan": write the plan and stop.
- `--since <commit>`: test only what changed after that commit. Run `python3 references/shared/scripts/changes_since.py <commit> --base <base>` and follow "Since a commit" in `references/plan.md`.
- `--release <last release>`: a release plan. Run `python3 references/shared/scripts/not_tested.py collect --since <last release>` and follow "Release plan" in `references/plan.md`.

**Whose branch.** No PR, or a PR by a GitHub account signed in on this computer (`gh auth status`): it is the user's own. Any other author: a teammate's. On a teammate's PR, and in every unattended run, you only test and report.

**A PR number means that PR's code.** Before Step 1, compare this worktree's `HEAD` with the PR's head (`gh pr view <N> --json headRefOid,headRefName`). The same commit: go on. On the PR's branch but behind: `git pull --ff-only`. Anything else, attended: ask which worktree holds the PR. Unattended: test nothing and end `blocked`, with both commits in the reason.

## Where things live

1. The plan: `qa-plan.md` in the branch spec folder. `prepare-pr` and the next run read it.
2. Before planning, run `python3 references/shared/scripts/qa_result.py home` inside the project (script paths are relative to this skill). Use its `home` for all settings and evidence. Throughout this skill, `<repo>` means the full part after `~/.vorbit/qa/`, including the host and owner. In Step 2 run `python3 references/shared/scripts/qa_result.py start [--pr <N>]` (add `--mode release` for a release plan). It makes this run's folder and prints it. Recordings, screenshots, Playwright reports and the result file go there.
3. Nothing of a QA run goes into the repository or to GitHub, except the pull request text of Step 6.
4. Read this project's settings only from `home`: `setup` (the account setup script), `golden-pages.md`, `core-flows.md`, `notes.md`. Leave older folders named only after the project alone. Another owner may have a project with that name.

## Step 1: Plan

1. Find the base branch (execution contract), the PR, and the ticket.
2. Read the sources in this order. Stop reading a source when it adds nothing new.
   1. The ticket's acceptance criteria: `prd.md`, `epic.md`, or the Linear ticket. Fetch the ticket fresh.
   2. The PR text.
   3. The diff. Run `python3 scripts/regression_scan.py --base <base>`. It lists the changed files, the screens that use them, and the project's own browser test command.
   4. The tests the project already has for those screens.
3. Pick the flows the change can affect. Browser QA always runs: when the change touches no screen, plan 1 main flow of the app.
4. List what must stay the same on the screens the change touches. Each one is checked against what was there before the change (`references/plan.md`, rule 7).
   1. Each thing the ticket or the PR says stays the same.
   2. Each thing the changed code reaches that the ticket does not name. For each new condition and each changed shared function in the diff, list every card, row, role and state that passes through it.
5. One check is one task a real user does, from a named start screen to the end result. Variations are steps, never new checks. Keep the plan small: at most 10 browser checks for up to 3 changed screens, 20 for up to 8.
6. Read `references/ux-checks.md`. Every check also carries the 12 UX checks. Add the steps they need to the flow where a user would meet them.
7. Pick each check's account from the env file's comment lines (`references/sign-in.md`).
8. Write `qa-plan.md` in the format of `references/plan.md`. An existing plan is revised: keep the IDs, and keep the result of every check whose steps did not change.
9. Show the plan in chat, in plain words. Do not wait for a yes. Stop here only for `--plan-only` or a true blocker.

## Step 2: Get ready

1. Start the run folder (Where things live, item 2).
2. Use the local app or DEV. Any other environment: read only, create nothing.
3. Start the app from this worktree at low priority: `nice -n 10 <the project's start command>`, on a free port. Keep its process id. At the end, stop only an app this run started, by that id.
4. Run the account pre-check in `references/sign-in.md`. It takes seconds.
5. Make the test data per `references/test-data.md`.

## Step 3: Write and run the flow tests

Every check without `Needs human` runs as one Playwright test. Read `references/recording.md` first: it has the recording settings and the test file rules.

1. Write each check's test from its plan lines: one `test.step` per plan step, and one assertion for each thing its `You should see:` names. The test checks no less than the plan says.
2. Every test command goes through the queue: `python3 scripts/qa_queue.py run --key <repo>#<PR or branch> -- <command>`. It waits its turn and runs at low priority. A test command is any command that starts a browser: a flow test, and also a script you write to measure something or find a cause. Never start a browser another way. A command can wait up to 60 minutes for its turn: where the host limits how long a command may run, start it in the background and wait for it. When the last command is done, run `python3 scripts/qa_queue.py done --key <the same key>`, then join the run's Playwright report as `references/recording.md` says.
3. Each test command gets its own new folder in the run folder, `<run folder>/<name>/` (`batch1`, then `batch1-again`, never a name used before). Its screenshots, its Playwright report and its Playwright output (`--output <that folder>/pw`) go there, so a second run of a check never overwrites the first. Then collect the proof: `python3 scripts/collect_e2e_evidence.py --report <that folder>/results.json --dest <that folder> --batch <name>`.
4. A test that is broken (it cannot find an element, a wait is too short, it checks the wrong thing) is fixed, at most twice per check. After that the check is `Not done`, cause `test`.
5. Never fake a server answer, and never change app code to make a test pass.

## Step 4: Judge

1. Read each check's Playwright result first: its manifest, and the error lines of a failed test. A failed assertion names the step and what was missing. The plan's words decide what is a bug.
2. Screenshots are for how the screen looks, which a test cannot say. Apply the 12 UX checks (`references/ux-checks.md`) to the screenshots of each check's last run. Open the clip when a screenshot is not enough. A test can pass while the screen looks wrong.
3. A thing that must stay the same has changed: take one screenshot of that screen where the code before the change runs, with the same account. `notes.md` names such a site when the project has one, for example a DEV site on the base branch. It is the bug's `before` picture. With no such site, quote the base code's words in the bug's steps.
4. Each check gets one result: `Passed` (every step done, every `You should see:` seen, a recording exists), `Failed` (the app is wrong), or `Not done` (with a reason and a cause).
5. A check fails for a function bug or for one of the 6 main UX checks. The 6 quick UX checks become bugs that never block: the check stays `Passed`.
6. Tag each bug `branch` or `old` by the pre-existing rule, and number the bugs once: this branch first, then old.
7. Tell each bug as steps a person can follow, and name the step that shows it. Name its place on the screen too: pick the screenshot that shows it, search that screenshot's `.boxes.json` for the part's words, and note the part's `n`. Take the smallest part that holds the problem. When something is missing, take the part where it should be.
8. A speed target from the ticket, for an API or a screen, is measured where the ticket says. With no target, record the times and pass no judgment.
9. A timed step failed: time the same action once more, with the element found by a test ID or a CSS selector. Fast then means the test was slow, not the app: fix the test (Step 3, item 4).

## Step 5: Fix (the user's own branch, attended only)

1. Fix only bugs this branch caused. Write the failing test first, as the implement skill does.
2. Test again only the checks the fix can change, with the same test files.
3. Commit each fix once its tests pass, as implement Step 7 says: the app code and any unit test written for it. Browser tests stay uncommitted. They are kept tests, and prepare-pr asks whether they ship.
4. At most 2 rounds. Then stop fixing: the bugs that remain go into the result.
5. A bug this run fixed stays in the result, marked fixed.

## Step 6: Result

1. Flow test files first, per `references/recording.md`: keep the test of each bug found and of a core flow that had no test. Delete the rest, and the temporary config. The result script records the files as they are now.
2. Write the draft. Read `references/results.md` for its fields. The draft holds every check of the plan. Draw each bug's red box and number: `python3 scripts/mark_bugs.py --run <run folder> --draft <draft>`. Then run `python3 references/shared/scripts/qa_result.py write --run <run folder> --draft <draft> --plan <qa-plan.md>`. The script decides the verdict. It writes the pull request text, sets each result in the plan, and writes the result file last. On exit 2, fix the draft and run it again.
3. Make the review recording when a check has a clip: `python3 scripts/review_recording.py <run folder>/review-manifest.json --out <run folder>/review.mp4`. Exit 4 means `ffmpeg` or Pillow is missing: say which, and go on.
4. Put the result where it belongs:
   - The user's own branch with no PR yet: nothing to post. `prepare-pr` reads the result.
   - The user's own open PR, attended only: save the current PR body in the run folder. Run `python3 references/shared/scripts/not_tested.py block --plan <qa-plan.md> --pr-body <saved body>` with the updated plan. This keeps earlier item numbers and removes checks that passed. On error, report it and leave the PR unchanged.
     1. Preview both `## QA` and `## Not tested yet`. Use `pr-text.md` for QA and the command's exact output, including both markers, for the list. Keep the block even when all checks passed.
     2. Ask once before updating both in one edit. Replace only the QA section and the marked block. Add missing sections or markers without removing other text. If the PR body or head changed since the preview, stop and refresh the preview against the current PR. Never label an untested head as tested.
   - A teammate's PR: post nothing. `pr-watch` writes the comment from the result file.
   - Unattended: post nothing. The caller reads the result file.
5. Add to `notes.md` only facts that would have saved time in this run: a sign-in step, a slow page, a label, the site that runs the base. Never rules of taste.

## Report

Give the result first, in the user's language and in plain words:

1. The verdict line, then the counts: passed, failed, not done.
2. Each bug under its number, with its steps and its marked picture. Say which ones block. Before you ask the user to decide about a bug, show it as the execution contract's "Asking About a Bug" says.
3. The path of the review recording, and how long it is. The path of the Playwright report. When the user asks to open the report, run the `show-report` command of `references/recording.md`.
4. What was not tested, and why.
5. Unattended: every `Assumed:` line, then the path of `qa-result.json` as the last line.

End with one terminal status from the execution contract. A finished run is `completed`, also when the verdict is not ready.
