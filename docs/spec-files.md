# Spec files


Skills write their documents into `<repo>/.vorbit/`, inside the worktree you work in. The folder is gitignored. Vorbit adds the `.vorbit/` line to your `.gitignore` when it is missing and leaves that change uncommitted.

| Path | Written by | Holds |
|------|------------|-------|
| `prd.md` | prd | user stories, acceptance criteria, flows, constraints, success criteria |
| `epic.md` | epic | one section per story, ordered tasks with IDs and status |
| `qa-plan.md` | qa | test plan: one check per user flow. The qa skill sets each check's result after a real run |
| `pr<N>-monitor.md` | pr-watch | watch state for one teammate's PR: what was reviewed, the permissions given, the Slack thread, a tick log |
| `explore/<date>-<topic>.md` and `.html` | explore | dated research, its visual solution page, and a `-refs/` folder of reference pictures |

Rules:
- The spec files are the source of truth. Linear holds only the short summaries posted by the ticket skill.
- Every file records its branch in a `Branch:` line. A mismatch stops the skill instead of mixing branches.
- Files stay in the worktree where they were written. Run the whole chain in one worktree.
- Deleting the worktree deletes its specs. The Linear summaries are the only durable copy.
- QA recordings, screenshots and result files are not spec files. They live in `~/.vorbit/qa/<repo>/runs/`, outside every worktree, and never go to GitHub.
