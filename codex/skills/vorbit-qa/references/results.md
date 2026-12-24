# The result of a run

Read in Step 6. It is also the file spec for any tool that reads a QA run, such as a bot.

## What a finished run leaves

All in the run folder, `~/.vorbit/qa/<repo>/runs/<pr-N or branch>/<YYYY-MM-DD-HHMMSS>/`. Use the `home` printed by `qa_result.py home`. It includes the remote host and full project path, for example `github.com/team/client`. Local projects use their shared Git directory to identify the project. The JSON field `repo` remains the short name. None of these files go to GitHub.

| File | What it is |
|---|---|
| `run.json` | Written at the start: repo, pr, branch, commit, mode, started_at, worktree. |
| `<name>/` | One folder per test command (`batch1`, `w2-batch1`, `batch1-again`). Nothing in it is overwritten by a later command. |
| `<name>/results.json` | Playwright's own JSON report: each test, passed or failed, time, errors, attachments. |
| `<name>/<id>-manifest.json` | From the collector, one per check, the ID in small letters: result, clip, trace, console lines. |
| `<name>/<ID>-*.png`, `<name>/<ID>-*.boxes.json` | Screenshots the flow tests saved, each with the place of every part of the page. |
| `<name>/*.webm` | The recordings the collector copied. |
| `blobs/<name>.zip`, `report/` | Playwright's own report: one part per test command, joined into one HTML report. Open it with the `show-report` command of `recording.md`. |
| `bug-<number>.png` | From `mark_bugs.py`: a bug's screenshot with a red box and its number on the place of the bug. The picture a reader of the pull request sees. |
| `pr-text.md` | The `## QA` section for the pull request text. |
| `review-manifest.json`, `review.mp4` | The review recording and its input. Only when a check has a clip. |
| `qa-result.json` | The small extra file: what Playwright cannot know. Fields below. Written last. |

A run with no `qa-result.json` did not finish. To find the newest finished run, call Step 6's result script with `latest [--pr <N>]` in place of `write`, inside the repository. It also prints `changed_files`, the files that differ between the tested files and the current commit, and `fresh`, true when none do.

## The draft you write

One JSON file in the run folder. Paths are relative to the run folder.

| Field | Rule |
|---|---|
| `summary` | 1 to 3 short sentences in plain words. What works, what does not. |
| `title` | Optional. For the review recording's first card. |
| `ticket` | Optional ticket ID. |
| `assumed` | Unattended: the plan's `Assumed:` lines. |
| `playwright_reports` | The Playwright JSON reports of this run. |
| `kept_tests` | Flow test files that stay, per `recording.md`. |
| `checks[]` | One per check of the plan, in plan order. The script refuses a draft that leaves one out. |
| `bugs[]` | One per bug, numbered by the pre-existing rule. |

A check:

| Field | Rule |
|---|---|
| `id`, `name` | As in the plan. |
| `result` | `Passed`, `Failed` or `Not done`. |
| `reason` | Needed for Failed and Not done. For Failed: the step and what appeared, in 12 words or fewer. |
| `cause` | Not done only. `test`: the flow test could not run. `data`: a record or account is missing. `person`: only a person can do it. `environment`: the app, sign-in or recording did not work. `skipped`: left out on purpose. |
| `clip` | The check's recording. A Passed browser check must have one. |
| `kind` | Optional. `command` for a `QP` test command, `person` for a result a person gave. Both have no clip. |
| `commit` | Only for a check this run did not test again: the commit of the earlier result it keeps. Copy the rest of the entry, and its bugs, from that result file. A clip or screenshot of an earlier run keeps its full path, and `mark_bugs.py` draws the bug's picture again in this run folder. |

A bug:

| Field | Rule |
|---|---|
| `number`, `title` | The Bug number, and what is wrong in plain words. |
| `check` | The ID of the check that shows it. |
| `origin` | `branch` or `old`, by the pre-existing rule. Unsure means `branch`. |
| `kind` | `function` (the app does the wrong thing) or `ux`. |
| `ux_check` | For `ux`: the name from `ux-checks.md`, such as `words` or `long-text`. |
| `steps` | Short sentences a person can follow. Each says what they do and see, with real values. |
| `bug_step` | The number of the step that shows the bug. |
| `screenshot`, `box` | Needed for an open bug on a screen. A fixed bug and a bug of a `command` or `person` check need none. `screenshot` is the picture that shows the bug. `box` is the `n` of one part in that picture's `.boxes.json`: the place of the bug. |
| `before` | Optional. A picture of the same screen before the change, for a thing that should have stayed the same (Step 4, item 3). |
| `fixed` | `true` when Step 5 fixed it and the check passed after. |

## What the script decides

You never write these. `qa_result.py write` works them out, and refuses a draft that does not add up.

1. `blocks`, per bug: true when the bug is from this branch, is not fixed, and is a function bug or one of the 6 main UX checks.
2. `verdict`: `not_ready` when a bug blocks. `not_tested` when no check passed or failed. Else `ready`. A `ready` run with checks that are Not done says so in the first words of the pull request text: "No blocking bug, but 2 of 9 checks were not tested."
3. `counts`: passed, failed, not done.
4. A Failed check must have an open bug that names it. A bug that blocks cannot sit on a Passed check.
5. Bugs from this branch are numbered before old bugs.
6. `marked`, per bug: its `bug-<number>.png`. An open bug on a screen with no marked picture is refused, and so is a picture drawn before the draft last changed: run `mark_bugs.py` again.
7. `report`: `report` when the run made the Playwright report, else null.

`qa-result.json` holds the draft, these values, and the run's own facts: `schema_version` (1), `repo`, `pr`, `branch`, `mode`, `started_at`, `finished_at`, `plan`, and the code that was tested, read when the result is written: `commit` (full), `tree` (git's id for the files as they were, committed or not) and `uncommitted` (true when some of those files were not committed).

## The queue

`qa_queue.py` keeps one queue for the whole computer, in `~/.vorbit/qa/queue/`. A person's run and a bot's run both go through it.

1. One pull request's browser tests run at a time. Two when nobody has touched the keyboard or mouse for 10 minutes.
2. The command runs at low priority, with the browsers and the recording it starts.
3. A pull request keeps its turn for 2 minutes after a command ends, for its next command. `done --key <key>` gives it back at once. When the person comes back to the computer, two pull requests that both hold a turn run one after the other.
4. `status` shows who runs and who waits. Exit 75 means the wait was longer than 60 minutes: the checks that did not run are `Not done`, cause `environment`.
