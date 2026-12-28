# Flow tests and recording

Read before Step 3. It says how a flow test is written, run and recorded.

## Recording

Every check is recorded, pass or fail, from its first action to its result. A pass with no recording is not a pass.

1. Record at full size. Playwright shrinks a video to fit 800 by 800 unless told a size, and the reviewer checks small UI detail in it.
2. When the project has its own QA video mode that keeps every video at full size, use it. `regression_scan.py` reports it as a QA-mode suite.
3. Otherwise copy `examples/qa.playwright.config.ts` beside the project's Playwright config, fix its import line, and pass it with `--config`. It turns video on at the screen's size. Never edit the project's own config.
4. No title cards, no slow motion, no labels on actions. They made runs slow. The review recording adds the result cards later.
5. Every test command names its own reporters: `--reporter=list,json,blob`, with `PLAYWRIGHT_JSON_OUTPUT_NAME` and `PLAYWRIGHT_BLOB_OUTPUT_FILE` set to files in the run folder, for that command only. The JSON report is for the collector. The blob is one part of the run's Playwright report. Reporters named on the command switch off the project's own, so its report folder is never touched.
6. Every test command keeps a trace of every test, pass or fail: `--trace on`. The trace is what an engineer opens to see each step, the network and the console.
7. A test that opens its own browser context needs `recordVideo` on that context, with the same size. A config cannot add it.
8. Never record a password being typed. Sign in before the recording starts (`sign-in.md`).

## Flow tests

A flow test is a Playwright test for one check of the plan.

1. **File.** One file per check, in the project's own browser test folder: `qa-<ID>-<short-name>.spec.ts`, for example `qa-QA1-upgrade-new-card.spec.ts`. The collector reads the check ID from the file name. Add the file-name ending the project uses to pick an account.
2. **Imports.** Import `test` and `expect` the way the project's other tests do, so its sign-in, fixtures and lint rules apply. Never change the project's tests, fixtures or config.
3. **Learn the screen first.** Read the screen's code and one existing test of a nearby screen. Search, then read only the lines you need. Find elements the way a user sees them: role and visible text, then field labels, then test IDs the project already uses. Never use a label you did not read in the code or see on the screen. One exception: a step that measures time on a page with hundreds of rows. There a role or text lookup reads the whole page and can take seconds, so find the element by a test ID or a CSS selector.
4. **Steps.** One `test.step` per plan step, named with the step number and the plan's words. Write one assertion for each thing the check's `You should see:` names: a button, a label, a note, a count, the address, focus, a control on or off, what stays after a reload. A thing the plan says is not there gets an assertion too.
5. **Screenshots.** Take every screenshot with `qaShot`, from `examples/qa-shot.ts`, copied beside the flow tests. After each result, and in each state the UX checks name (loaded, empty, error, long text), call `qaShot(page, '<ID>-<step number>-<what>')`. It saves the full page as a `.png` and the place of each part of the page as a `.boxes.json`, in the folder the `QA_OUT_DIR` environment variable names. That is the folder of the test command that runs the test. Add a `test.afterEach` that calls `qaShot(page, '<ID>-failed')` when the test did not pass. The judge reads the pictures. A bug's red box is drawn from the boxes file.
6. **Numbers for layout.** Where the plan compares spacing with the standard page, read the real gaps with `getBoundingClientRect` on both pages and attach them as JSON named `layout`.
7. **Console.** Record console errors and page errors from the first action. When the test ends, pass or fail, attach them as a JSON list named `console-errors`, an empty list when there were none. Record only: the test fails on a console line only when the plan names the console.
8. **Data.** The test makes its own records per `test-data.md`.
9. **Never weaken a test.** A fix may change how the test finds and waits for things. It never changes what the plan expects. When the screen really lacks what the plan names, that is a finding, not a test problem.

## Running

1. Load every new test first, without running it: the run command with `--list`. A load error is fixed before any run.
2. Checks tagged `Parallel: yes` run together in one command, with `--workers=2`. The project's setup then signs in once per account, not once per check. The other checks run one by one, in plan order.
3. Every run command goes through the queue, then the collector, as Step 3 says. Each command has its own new folder in the run folder. A command named `batch1` looks like:
   `QA_OUT_DIR=<run folder>/batch1 PLAYWRIGHT_JSON_OUTPUT_NAME=<run folder>/batch1/results.json PLAYWRIGHT_BLOB_OUTPUT_FILE=<run folder>/blobs/batch1.zip python3 scripts/qa_queue.py run --key <key> -- yarn playwright test --config qa.playwright.config.ts e2e/tests/qa-QA1-*.spec.ts e2e/tests/qa-QA2-*.spec.ts --workers=2 --reporter=list,json,blob --trace on --output <run folder>/batch1/pw`
   Playwright empties its output folder when it starts. A folder that two commands share loses the first command's clips, screenshots and report.
4. The collector copies each clip and trace into that same folder and writes one manifest per check there, named with the ID in small letters (`batch1/qa1-manifest.json`): the result, the clip, the trace and the console lines. A manifest with `"console_errors": null` means the test did not record the console: fix the test.
5. A check fails once: run it once more, alone, under a new name (`batch1-again`). Two fails with the same result is a result. A pass after a fail is reported as flaky, with both clips.
6. Never delete or empty anything in the run folder, also not before a second run. Every command gets the next new name. A delete command makes the host stop and ask a person. An unattended run has nobody to answer, so it hangs.
7. Never show a browser window: no `--headed`, and no project script that adds it. A window takes over the user's screen. A script that waits for a person to click hangs an unattended run. When a saved login can only be renewed in a window, its checks are `Not done`, cause `environment`, and the reason names the script the user must run.

## The Playwright report

One report for the whole run, made by Playwright itself. It stays on this computer.

1. After the last test command, in the worktree, join the blobs: `PLAYWRIGHT_HTML_OUTPUT_DIR=<run folder>/report PLAYWRIGHT_HTML_OPEN=never yarn playwright merge-reports --reporter html <run folder>/blobs`. Use the project's own Playwright command.
2. To open it: `yarn playwright show-report <run folder>/report`. It shows each check's steps, trace, recording and errors. The trace does not open from a plain file, so always use this command.
3. A check that ran twice is in the report twice.

## No Playwright in the project

1. Playwright is installed but there is no config: put the flow tests and a small config in one new folder in the worktree, named `qa-flow-tests/`. Delete the folder at the end.
2. Playwright is not installed: never add it to the project. Run it from a temporary folder outside the repository, or use a browser tool that records video.
3. Nothing can record: the check is `Not done`, cause `environment`. What you saw still goes into the reason.

## Which test files stay

1. Kept: the test of each bug found, and the test of a flow listed in `core-flows.md` that had no test. With no `core-flows.md`, only bug tests are kept.
2. A kept test is cleaned up first: give it a name in the project's own pattern, and take out the `qaShot` calls and their import.
3. The user's own branch: leave kept tests in the project's test folder, not committed. `prepare-pr` asks the user whether each one ships. Name them in the draft's `kept_tests` and in the report.
4. A teammate's PR, or unattended: copy kept tests to `kept-tests/` in the run folder. Leave nothing in the worktree.
5. Delete every other file this run made in the worktree: the other flow tests, the temporary config, `qa-shot.ts`, `qa-flow-tests/`. Never delete a file this run did not make. Do this before Step 6 writes the result: the result records the files as they are then.

## The review recording

One video of the whole run: a summary card, then each check's result card and clip, in plan order. A person watches it once to decide. The clips stay the proof.

Step 6's result script writes `review-manifest.json` from the judged results. `review_recording.py` joins the video. It refuses a pass with no clip and a clip that is missing or empty.
