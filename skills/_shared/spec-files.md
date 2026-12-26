# Branch Spec Files

Branch-scoped requirement storage for the prd → epic → implement chain. The spec files are the canonical requirements source. Linear carries only the short human-readable summaries posted by the ticket skill.

## Resolution

Resolve once per run, inside the repository the user is working in (never the Vorbit plugin directory):

1. Root: `git rev-parse --show-toplevel` — the current worktree's root.
2. Branch: `git branch --show-current`.
3. Spec folder: `<root>/.vorbit/` — flat, no branch subfolder. The worktree already belongs to one branch; the branch link lives inside each file (see Branch linkage below).

Files, one owner each:

- `prd.md` — written by the **prd** skill. Canonical requirements: user stories, acceptance criteria, flows, constraints, success criteria.
- `epic.md` — written by the **epic** skill. Technical plan: one section per story, fully specified tasks, implementation order, task status. A plan made from a Linear ticket has no `prd.md`: its header names the ticket (`Ticket:` line) and its `Requirements from [ticket ID]` baseline is the requirements source. The ticket skill may change that baseline only with the user's approval in its preview.
- `qa-plan.md` — written by the **qa** skill. The test plan: one check per user flow, with its steps, expected result, and the data it needs. The qa skill's result script sets each check's box and `Result:` line after a real run, never by guessing. A person who tests by hand writes the same line. `prepare-pr` reads it for the PR's "Not tested yet" list.
- `explore/YYYY-MM-DD-<topic>.md` (+ `.html` for UI/UX asks) — written by the **explore** skill. Dated research: one approved exploration per file, never overwritten, with its visual solution page and its `-refs/` folder of reference pictures beside it. Unlike the files above, explore files are not tied to one branch: they carry a `Branch:` line for context but never trigger the mismatch stop, and the protected-branch confirm below does not apply to them.
- `pr<N>-monitor.md`: written by the **pr-watch** skill. Watch state for one teammate's PR: commits reviewed and commented, standing permissions, Slack thread ids, and a tick log. Its `## Notes` section is free text for the skill. Other skills never edit it.

QA evidence is not a spec file. Recordings, screenshots, Playwright reports and the QA result file live outside every worktree, in `~/.vorbit/qa/<repo>/runs/`. They never go to GitHub. An older worktree may still hold a `qa-report.md` file and a `qa-screenshots/` folder from an earlier Vorbit version: leave them alone.

## Guards (before any spec write)

- Empty branch output (detached HEAD): stop and ask the user to create or switch to a feature branch.
- Branch is `main`, `master`, `dev`, `develop`, or `demo`: warn that specs are branch-scoped working documents and confirm before writing.
- Ensure `<root>/.gitignore` contains a `.vorbit/` line; append it when missing and report the append in the session. Leave the `.gitignore` change uncommitted for the user.

## No repository

A chat in the Claude app has no repository. A folder without git has none either. Then:

1. Root: the folder the user opened for this session. No such folder: the session's own working folder. The paths below it stay the same (`.vorbit/prd.md`).
2. Skip the branch checks, the `.gitignore` line and every `git worktree` search. Write `Branch: none` in the header.
3. After each write, hand the user the file itself. They may not see that folder, and the next chat may not have it.
4. A spec file you need is not in this session: ask the user to attach it.

In a repository, a spec file that says `Branch: none` came from such a session. Ask once if it belongs to this branch. Then write the branch into that line.

## Branch linkage

- Every spec file records its branch in a `Branch:` line near the top (`prd.md` directly under the H1; the other files in their headers).
- Before reading or writing specs, compare each file's `Branch:` line with the current branch. A mismatch means the folder holds another branch's leftovers (possible in a shared checkout after a branch switch): stop and ask before touching them.
- Branch renamed? Update the `Branch:` lines and report it. No folders move — that is the point of keeping the path flat.

## Worktree scope (accepted trade-off)

Spec files live in the worktree where they were written, and they are gitignored:

- They never appear in commits, PRs, or clones on other machines.
- They do not follow the branch into another worktree. Run the whole chain (prd → epic → ticket → implement → review → qa → prepare-pr) inside one worktree.
- If an expected spec file is missing, run `git worktree list` and report which sibling worktree may hold it before doing anything else. Never silently regenerate a missing spec.
- Deleting the worktree deletes its specs. The Linear summaries are the only durable copy, and they are summaries — not the full spec.

## Story Scope and Prerequisites

The PRD's included stories define the implementation scope. Its `Later` section is deferred context, never an executable queue. Each story records `In scope`, `Out of scope`, and `Depends on`; the epic plan preserves these boundaries and lists a `Story Order` with prerequisites first. Older specs may omit these fields: use their explicit requirements and dependency evidence without inventing missing decisions.

Before starting or resuming a spec task or story loop, read the owning story's prerequisites in the epic plan and its source PRD (or the plan's technical baseline when there is no product PRD):

- A prerequisite story must exist in the plan, have all its tasks `done`, and have evidence that its needed outcome works. Check named existing capabilities against the current code or verification evidence as well; a label alone is not proof.
- If a prerequisite is missing, unfinished, cyclic, or unverified, report `needs_input` with the prerequisite and next action before changing code or task status. For an existing loop, preserve its queue and progress, set `active: false` and `status: needs_input`, and stop until the prerequisite is resolved.
- Execute only the selected story's tasks. Do not append tasks from prerequisite stories, excluded work, or Later to its queue. `Story Order` guides selection; each story's own Implementation Order drives execution.

## Identifiers and status

- Stories: `US-###`, defined in `prd.md`, document-unique.
- Tasks: `T1`, `T2`, ... globally unique across one `epic.md`. Never renumber an existing task; new tasks get fresh IDs.
- Every task carries exactly one `**Status:**` line: `pending` | `in-progress` | `done` | `blocked`. The implement and implement-loop skills update this line; nothing else tracks task state.
- `prd.md` may end with a `## Linear Sync` section, written by the ticket skill: one `US-### → <ticket ID> — <URL> (synced <date>)` line per story. It is the create-vs-update record for syncing; other skills preserve it verbatim and never edit it.
