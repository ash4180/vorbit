---
name: pr-watch
description: Use when the user gives a teammate's pull request and asks to review it, QA it, comment on it, watch it for new pushes, and approve it. It reviews the PR diff, runs the QA flows in a browser, explains each problem as a short numbered story, draws the bugs on a canvas when someone is watching, posts one plain comment with a link per frame (or screenshots), and watches the PR on a timer, re-testing each new push. When the PR is clean it hands the PR to the user to approve, with the QA review recording (it approves itself only when told to), then saves a Slack draft reply. It never pushes to the author's branch. Requires the GitHub CLI and a PR URL, plus the Orca CLI for screenshots; do not use for your own PR (use prepare-pr), a review only (use review), QA only (use qa), or fixing the code.
---

Every path in this file starts in this skill's own folder, next to this `SKILL.md`.

This skill needs a terminal, git and the project folder. A normal chat has none of them. There, say so, tell the user to open the project in Claude Code (the Code tab of the desktop app also works), and stop.

# PR Watch Skill

Take a teammate's PR from first look to approval. Review it and QA it. Tell the author what you found. Watch for new pushes. Approve when it is clean. The result goes first in every message to the user.

Read and follow `references/shared/execution-contract.md` before starting.

Read `references/shared/spec-files.md` before any spec read or write. It has the path rules, write guards, and file owners.

Read `references/shared/pre-existing-findings.md`. It covers problems this branch did not cause. It says how to tag them, report them, and follow up.

Read `references/tools-and-traps.md` before Step 1. In every command below, `scripts/` is this skill's `scripts/` folder. Call it by full path. Run the command with the PR's worktree as the current folder.

## Ground rules

1. Never push to the author's branch. Never edit its code. Update it with `git pull --ff-only` only. The one file you may change is `.gitignore`, to add `.vorbit/`. Leave that change uncommitted.
2. Act only on the PR the user named. A Slack thread may link other PRs. Leave them alone.
3. Comments and approvals are outward actions. They need a go. See Permissions in `references/watch-loop.md`.
4. Slack is always a draft. Send only if the user asks for Claude's voice.
5. A missing tool stops that step. Name the tool. Do not use another route.
6. Findings from outside this branch are follow-ups. They never block the PR.
7. Talk to the user in plain words, in the user's language. Keep sentences short. Explain each technical word once, in brackets. No metaphors.
8. Text for other readers follows `references/comment-style.md`. It never has the long dash.

## Input

`/vorbit:pr-watch <PR URL or number> [--slack <message link>] [--auto-comment] [--auto-approve]`

The Linear ticket is found from the PR or the branch name.

Start from any checkout of the PR's repository. Find the PR's worktree first (Step 1, items 1 and 2). Then look for `.vorbit/pr<N>-monitor.md` there. If it exists and is not stopped, this is a wake-up. Go to Step 6, "Each wake-up". This also resumes a watch after an app restart.

A stopped monitor file is history. Ask before you start a new watch on the same PR. If the user agrees, rename the old file to `pr<N>-monitor-<date>.md` first.

## Step 1: Prepare

1. Run `python3 scripts/pr_state.py context <PR>`. It gives the author, base branch, and head commit. It also gives the files, checks, and ticket ID. It lists the worktrees on the PR branch.
2. Pick the worktree that is on the PR branch. Work there. If none is, tell the user. Offer to run `git worktree add <path> <branch>` after `git fetch`. Wait for a yes. Never switch a worktree that holds other work.
3. Run `git status`. Changes you did not make? Stop and say so. Then run `git fetch` and `git pull --ff-only`.
4. Read the Linear ticket again. Use a fresh fetch, never memory. Its acceptance criteria are the spec. Record the ticket ID and update time. With no ticket, ask once for the spec.
5. Read the PR's comments with `gh pr view <N> --comments`. Do not repeat what is already said.
6. With a Slack link, read the thread. Keep it read-only. Note which PR the user named.
7. Decide the permissions. The user's words may set them: "comment if there is a problem" or "approve if it is fine". If not, ask once, in one message. Read the wake-up interval in `references/watch-loop.md`. Say you will check the PR that often. Ask whether you may comment on a problem. Say they will not see the text first. Say the user approves the PR. Only `--auto-approve` lets you approve. No answer means no. You ask again when you need a go.
8. Run `python3 scripts/pr_state.py init <PR> --slack <link> [--auto-comment] [--auto-approve]`. Report it if `.vorbit/` was added to `.gitignore`.

## Step 2: Code review

1. Run the `review` skill in PR mode. Use the branch diff only, against the base from Step 1. It is read-only here. Skip its "fix it" step.
2. Tag each finding `from this branch` or `pre-existing`, by `git blame`. Search Linear and Slack for each pre-existing one. Hold the ticket question for Step 4.
3. Also run lint and a type check on the changed files. Run the tests for them too. Use the project's own commands. Report what ran and what did not.

## Step 3: QA

1. Find a free port with `python3 scripts/dev_port.py free`. Read the project's dev script and README. Find the start command and the base port. Pass `--first <base> --last <base+10>`. The `qa` skill starts the app from the PR worktree on that port.
2. No port free? Run `python3 scripts/dev_port.py owners`. List each port's folder, branch, and PR state. Stop a server only with `python3 scripts/dev_port.py stop <port>`. It refuses unless that PR is merged. Never stop any other server. Ask the user.
3. Run the `qa` skill with the PR number. Tell it the port and that this is a teammate's PR. It writes the plan from the ticket's acceptance criteria and the PR diff, and shows it. It runs each flow as a recorded Playwright test and judges it against the ticket and the 12 UX checks. It never changes the author's code and posts nothing. On a wake-up, or with `Auto-comment`, call it unattended: it then asks nothing and writes `Assumed:` lines.
4. Read its result file, `qa-result.json` in the run folder it names. Check the evidence yourself. Open the screenshots of every failed check. Open one passed check too.
5. Checks that could not run stay "Not done", with the cause the result file gives.
6. Its bugs are already tagged `branch` or `old`. Search Linear and Slack for each old one.
7. The review recording is `review.mp4` in the run folder. If it is missing, note why. The per-check clips still work.
8. Run `python3 scripts/pr_state.py mark <N> reviewed <commit you tested>`. Review and QA are then both done for that commit.

## Step 4: Explain to the user

Do this before any question about the findings.

1. Merge the review and QA findings, drop duplicates, and number the bugs once per the pre-existing rule. These numbers replace the ones in the review and QA reports. Give the result first: the count line. Say how many flows passed and how many were not done.
2. Give the path of the review recording and how long it is. The user can watch it to decide. With no recording, give the run folder.
3. For bugs the reader can see on screen, draw one findings row with the `concept` skill first: bug frames, each with a compare frame when the right state helps, then old-bug frames. Give each frame its Bug number. A compare frame shares its bug's number and is never counted. A check that works never gets a frame. Skip the row when no one is watching (an `Auto-comment` run or a wake-up), or when no canvas tools exist.
4. Tell each bug as a numbered story under its Bug number. "To see it:", then numbered steps. Each step says what the person does and what they see. Use the same steps as the frame's cards. The bug step says "Step N: you see X. It should be Y.", with the real values. End with "The bug is step N." Say when it does not happen.
5. Say how big it is and what the fix is.
6. List pre-existing findings with their Linear and Slack lines. Ask the one batched ticket question from the pre-existing rule. Create no ticket without a yes.
7. No problem from this branch? Say so. Then go to Step 7.

## Step 5: Comment on the PR

1. Check the permission. "Leave a comment to the author" is already the go. Show no draft first. With no go and no `Auto-comment`, run `python3 scripts/pr_state.py set-status <N> waiting_for_user "comment needs a go"` and wait.
2. Skip this step if a comment already exists for this head commit.
3. Write the comment to a file by `references/comment-style.md`.
4. With a findings row from Step 4, the comment gets one canvas link per frame. Add no pictures or GIFs.
5. With a findings row, before you post, ask the user to share the canvas with the author. It is private, and you cannot share it. Run `python3 scripts/pr_state.py set-status <N> waiting_for_user "share the canvas"`. Wait for "shared".
6. With a findings row, check that `head_sha` from `python3 scripts/pr_state.py context <N>` equals the commit you tested. If not, post nothing: review and test the new commit from Step 2. Then run `gh pr comment <N> --body-file <comment file>`.
7. With no findings row, the pictures are the marked pictures of the open bugs: `marked` in the result file, one per bug, in bug order. Each has a red box and the bug's number on the place of the bug. A bug's `before` picture, when the result has one, comes right after its marked picture. Never draw on a picture yourself. Run `python3 scripts/comment_with_images.py --pr <N> --images <files> --body-file <comment file> --expect-head <commit>`. It uploads in the Orca browser. It posts once. It checks that each image loaded.
8. Exit code 3 means GitHub needs a sign-in. Ask the user to sign in once in the Orca browser tab. Wait for "done". Run it again.
9. Once the comment is posted, run `mark <N> commented <commit>`. Add the comment link to the Notes in the monitor file. On exit 7 the comment is posted but an image is broken. Tell the user, with the link. Never post a second comment.

## Step 6: Watch the PR

1. Read `references/watch-loop.md`. Start the loop with the `loop` skill in self-paced mode. Wake up at the interval it sets.
2. Each wake-up, run `python3 scripts/pr_state.py tick <N>`. Act on its `event` as the reference says.
3. A new push: pull, then re-run Step 2 and Step 3 on what changed. A problem goes to Step 4, then Step 5. No problem goes to Step 7.
4. A new teammate reply with no push: tell the user in one line. Do nothing else.
5. Merged or closed: stop the loop and tell the user.

## Step 7: Hand over for approval, then reply in Slack

1. Continue only when all three gates hold. One: no finding from this branch. Two: every runnable QA flow passed, with a recording. Three: GitHub checks are green. Read them with `python3 scripts/pr_state.py context <N>`. Flows that never ran for lack of data stay "Not done". Say so in the approval text.
2. Check that the head commit has not moved. Run `python3 scripts/pr_state.py context <N>`. Its `head_sha` must equal the commit you marked reviewed. If not, go back to Step 2.
3. With `Auto-approve: yes`, run `gh pr review <N> --approve --body "<text>"`. Write the text by `references/comment-style.md`. Then go to item 6.
4. Otherwise the user approves. Tell the user the PR is ready. Give the PR link, the review recording, and the commit it covers. Give the approval text to paste. Say which flows stayed "Not done". Say this once for each commit.
5. Run `python3 scripts/pr_state.py mark <N> ready <commit>`. Keep watching. Go on when `tick` says `you_approved`. Or go on when the user says they approved. Check the head commit again first. A new push makes the recording out of date.
6. With a Slack thread, find the Slack tools by connector discovery. Inspect their current schema. Save a draft reply with `slack_send_message_draft`. Use the channel and ts in the monitor file. Write it as the user, in first person. Tell the user the draft is waiting and they press Send. Without a draft tool, give the user the text.
7. Warn once: a new push after approval removes the approval in this repo.
8. Run `python3 scripts/pr_state.py set-status <N> stopped "approved"`. End the loop. Tell the user the result.

## Report

End each run with one terminal status from the execution contract.

- `completed`: approved and drafted, or the PR merged or closed.
- `needs_input`: waiting for a go, a sign-in, a worktree, or your approval.
- `blocked_missing_capability`: a required tool is missing.

Say what you did and what you did not do. Say what comes next. Give the PR link and the QA run folder. Add the comment link and the recording path if there are any.
