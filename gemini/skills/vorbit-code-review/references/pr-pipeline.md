# PR Review Pipeline — 3-Layer Architecture

Inspired by [CodeRabbit](https://coderabbit.ai). Each layer feeds into the next.

---

## Layer 1: Static Analysis

Run linters/type checkers **only for languages present in changed files**. Skip gracefully if a tool isn't installed.

### Detect package manager (JS/TS projects only)

Check for lock files in the project root to determine the runner:

| Lock file | Package manager | Runner |
|-----------|----------------|--------|
| `bun.lockb` or `bun.lock` | bun | `bunx` |
| `pnpm-lock.yaml` | pnpm | `pnpm exec` |
| `yarn.lock` | yarn | `yarn` |
| `package-lock.json` | npm | `npx` |
| none found | fallback | `npx` |

Use `$RUNNER` to refer to the detected runner in commands below.

### TypeScript/JavaScript (`.ts`, `.tsx`, `.js`, `.jsx`)

```bash
$RUNNER tsc --noEmit 2>&1                                              # type check
$RUNNER biome check --no-errors-on-unmatched <changed files> 2>&1      # lint (preferred)
$RUNNER eslint <changed files> 2>&1                                    # lint (fallback if no biome)
```

### Python (`.py`)

```bash
ruff check <changed files> 2>&1      # lint
mypy <changed files> 2>&1            # type check
```

### Go (`.go`)

```bash
go vet ./... 2>&1
```

### Rust (`.rs`)

```bash
cargo check 2>&1
```

### Result handling

| Exit code | Action |
|-----------|--------|
| 0 | "All clear" |
| Non-zero | Capture output as findings |
| Command not found | "Skipped (not installed)" |

---

## Layer 2: Blast Radius (Codebase Intelligence)

For each changed file, find files that **import** it (1 level deep). This reveals code that could break from the changes.

### Import search patterns by language

| Language | Pattern |
|----------|---------|
| TS/JS | `from ['"].*{module_name}['"]` and `require\(['"].*{module_name}['"]\)` |
| Python | `^(from\|import)\s+.*{module_name}` |
| Go | `".*{module_name}"` |

Where `{module_name}` is the changed file's name without extension. For `index` files, use the parent directory name instead.

### Building the blast radius

1. Start with all changed files
2. For each changed file, Grep for importers using patterns above
3. Add importers to the list
4. Deduplicate
5. **Cap at 30 files total** — all changed files + up to 20 importers
6. If capped, note which importers were excluded in the report

Read **all** blast radius files into context before dispatching agents.

---

## Layer 3: Independent Review Passes

Use the environment's native subagent mechanism when available. Run independent passes in parallel up to the environment's safe concurrency limit; otherwise run the same focuses locally and sequentially. Do not require `TeamCreate`, `SendMessage`, or any named agent package.

### What each agent receives

- The full diff (with `--since`: the new commits' patches, plus the full PR diff marked as background)
- The blast radius file list and contents
- The review rules (from `.claude/review-rules.md`)
- The CLAUDE.md project standards
- Their specific focus (in the prompt)
- Instruction to return findings with exact files/lines, severity, and evidence

### Review focus table

| Pass | Focus | Prompt guidance |
|------|-------|-----------------|
| `correctness` | Logic correctness, regressions, repository-policy compliance | Include diff, blast radius files, review rules, and repository instructions. Distinguish changed files from context. |
| `failure-handling` | Error handling gaps, silent failures, swallowed exceptions | Examine changed code and affected callers. |
| `tests` | Coverage gaps and missing realistic edge cases | Check whether tests exercise observable behavior and each changed branch. |
| `types-and-simplicity` | Invariants, unnecessary complexity, dead code, comments | Review modified types and abstractions; flag only comments that are stale, misleading, or restate obvious code. |

The orchestrator must deduplicate findings, verify each one against the source, and tag it `from this branch` or `pre-existing` (per the shared `pre-existing-findings.md` rule the skill loaded) before reporting it. Only branch findings feed the TL;DR merge risk. Then it numbers the bugs per the shared rule's Bug numbers section, most serious first.

### Failure handling

If any pass fails or times out, note the gap and continue. Never present an unverified subagent claim as a finding.

---

## Report Template

Every bug starts with its Bug number ("Bug 2:" or "Bug 3, old:") and keeps it in every section. Other findings keep a plain title.

```markdown
# PR Review Report

[With `--since` only: the scope line, such as "Changes since 3d84e3c: 3 files, +7/-6"]

## TL;DR
[The count line, such as "2 bugs: 1 from this branch, 1 old."]
[1-3 sentences with the most critical branch finding and merge risk; pre-existing findings do not raise merge risk]

## Static Analysis
[Results per tool, or "All clear — no issues found"]

## Blast Radius
[N changed + M affected = T total files in scope]
[List affected files if M > 0]

## Correctness
[Findings by severity: Critical > Important > Minor]
[Or "No issues found"]

## Failure Handling
[Silent failures, swallowed errors, missing error paths]
[Or "No issues found"]

## Tests
[Coverage gaps]
[Or "Coverage looks adequate"]

## Types and Simplicity
[Type design, stale comments, dead code, needless complexity]
[Or "No issues found"]

## Pre-existing (follow-up)
[Findings this branch did not cause: what, where, blame evidence, then one `Linear:` line and one `Slack:` line each]
[Or omit the section]

## Review Rules Applied
[Rules from .claude/review-rules.md that matched]
[Or "No review rules file yet"]

## Action Items
[Bugs from this branch first, in Bug number order: "Bug 1: what to change". Then other findings, by severity]
[Or "No action items — this PR looks good."]
```
